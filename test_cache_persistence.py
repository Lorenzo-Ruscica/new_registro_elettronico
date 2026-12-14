import os
import sys
import time
import json
import hashlib
import unittest

from app import (
    app,
    get_db,
    init_db,
    save_user_data,
    get_cached_user_data,
    get_user_cached_or_db_data,
    GLOBAL_CACHE,
    CACHE_DURATION
)

class TestDatabasePersistence(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        init_db()
        self.test_user = "test_student_123"
        self.test_user_hash = hashlib.sha256(self.test_user.encode()).hexdigest()[:20]
        GLOBAL_CACHE.clear()
        
        self.sample_payload = {
            "utente": {"name": "Mario Rossi", "foto": None},
            "voti": [{"materia": "Matematica", "voto": "8", "data": "2026-05-10", "tipo": "Scritto", "peso": 1.0, "descrizione": "Verifica"}],
            "agenda": [{"data": "2026-05-15", "testo": "Compiti"}],
            "argomenti": [],
            "assenze": [],
            "note": [],
            "notizie": [],
            "orario": [],
            "corsi": []
        }

    def tearDown(self):
        with get_db() as conn:
            conn.execute("DELETE FROM user_data WHERE user_hash = ?", (self.test_user_hash,))
            conn.commit()
        GLOBAL_CACHE.clear()

    def test_database_table_and_helpers(self):
        # 1. Test missing user
        data, ts = get_cached_user_data("non_existing_hash")
        self.assertIsNone(data)
        self.assertEqual(ts, 0)

        # 2. Test saving user data
        saved = save_user_data(self.test_user_hash, self.sample_payload)
        self.assertTrue(saved)

        # 3. Test retrieving user data
        data, ts = get_cached_user_data(self.test_user_hash)
        self.assertIsNotNone(data)
        self.assertEqual(data["utente"]["name"], "Mario Rossi")
        self.assertEqual(len(data["voti"]), 1)
        self.assertGreater(ts, 0)

        # 4. Test update on conflict
        updated_payload = dict(self.sample_payload)
        updated_payload["utente"] = {"name": "Mario Rossi Updated"}
        save_user_data(self.test_user_hash, updated_payload)

        data_updated, ts_updated = get_cached_user_data(self.test_user_hash)
        self.assertEqual(data_updated["utente"]["name"], "Mario Rossi Updated")
        self.assertGreaterEqual(ts_updated, ts)

    def test_get_user_cached_or_db_data(self):
        # Save directly to DB
        save_user_data(self.test_user_hash, self.sample_payload)
        self.assertNotIn(self.test_user, GLOBAL_CACHE)

        # Retrieve should fetch from DB and populate GLOBAL_CACHE
        cached, ts = get_user_cached_or_db_data(self.test_user)
        self.assertIsNotNone(cached)
        self.assertEqual(cached["utente"]["name"], "Mario Rossi")
        self.assertIn(self.test_user, GLOBAL_CACHE)

    def test_api_data_cache_first(self):
        # Save to DB
        save_user_data(self.test_user_hash, self.sample_payload)

        # Perform request with active session
        with self.client.session_transaction() as sess:
            sess['user'] = self.test_user
            sess['password'] = 'dummy_pass'

        resp = self.client.get('/api/data')
        self.assertEqual(resp.status_code, 200)
        res_json = resp.get_json()
        self.assertEqual(res_json.get("source"), "database")
        self.assertEqual(res_json["utente"]["name"], "Mario Rossi")
        self.assertEqual(len(res_json["voti"]), 1)

    def test_api_data_offline_fallback(self):
        # Save old data to DB
        save_user_data(self.test_user_hash, self.sample_payload)

        with self.client.session_transaction() as sess:
            sess['user'] = self.test_user
            sess['password'] = 'invalid_password_to_fail_login'

        # Force sync with invalid credentials should fallback to DB data
        resp = self.client.get('/api/data?force=true')
        self.assertEqual(resp.status_code, 200)
        res_json = resp.get_json()
        self.assertEqual(res_json.get("source"), "offline_fallback")
        self.assertIn("Sessione scaduta", res_json.get("warning", ""))
        self.assertEqual(res_json["utente"]["name"], "Mario Rossi")

    def test_logout_preserves_db_cache(self):
        save_user_data(self.test_user_hash, self.sample_payload)
        GLOBAL_CACHE[self.test_user] = self.sample_payload

        with self.client.session_transaction() as sess:
            sess['user'] = self.test_user
            sess['password'] = 'dummy_pass'

        resp = self.client.post('/api/logout')
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(self.test_user, GLOBAL_CACHE)

        # Database record must still exist
        data, ts = get_cached_user_data(self.test_user_hash)
        self.assertIsNotNone(data)

    def test_share_generate_uses_db_cache(self):
        save_user_data(self.test_user_hash, self.sample_payload)
        self.assertNotIn(self.test_user, GLOBAL_CACHE)

        with self.client.session_transaction() as sess:
            sess['user'] = self.test_user

        resp = self.client.post('/api/share/generate')
        self.assertEqual(resp.status_code, 200)
        res_json = resp.get_json()
        self.assertTrue(res_json.get("success"))
        self.assertIn("code", res_json)

    def test_cron_quiet_hours_and_prefilters(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from app import is_cron_quiet_hours, _needed_mastercom_sections_for_prefs
        from firebase_store import is_push_enabled_for_prefs, compute_student_content_hash, _FOTO_REF_SENTINEL

        rome = ZoneInfo("Europe/Rome")
        # 03:15 di lunedì -> quiet hours attiva
        quiet_night, reason_n = is_cron_quiet_hours(datetime(2026, 12, 14, 3, 15, tzinfo=rome))
        self.assertTrue(quiet_night)
        self.assertIn("night_quiet_hours", reason_n)

        # 11:00 di domenica -> quiet hours attiva
        quiet_sun, reason_s = is_cron_quiet_hours(datetime(2026, 12, 13, 11, 0, tzinfo=rome))
        self.assertTrue(quiet_sun)
        self.assertEqual(reason_s, "sunday_quiet_hours")

        # 10:30 di lunedì -> fascia scolastica attiva
        quiet_day, _ = is_cron_quiet_hours(datetime(2026, 12, 14, 10, 30, tzinfo=rome))
        self.assertFalse(quiet_day)

        # Filtro preferenze push prima dello scraping Mastercom
        self.assertFalse(is_push_enabled_for_prefs({"all": False, "voti": True}))
        self.assertFalse(is_push_enabled_for_prefs({"all": True, "prompt_dismissed": True, "prompt_accepted": False}))
        self.assertTrue(is_push_enabled_for_prefs({"all": True, "prompt_dismissed": True, "prompt_accepted": True}))
        self.assertFalse(is_push_enabled_for_prefs({
            "all": True,
            "voti": False, "compiti": False, "argomenti": False,
            "agenda": False, "notizie": False, "assenze": False, "note": False,
        }))

        # Sezioni Mastercom selettive (mai orario/corsi/badge nel cron)
        secs = _needed_mastercom_sections_for_prefs({
            "all": True, "voti": True, "compiti": False, "argomenti": False,
            "agenda": False, "notizie": True, "assenze": False, "note": False,
        })
        self.assertEqual(secs, {"voti", "notizie"})

        # Hash deterministico invariante alla deduplicazione sentinel della foto Base64
        fake_b64 = "data:image/jpeg;base64," + ("A" * 2048)
        d_full = {"utente": {"name": "Test", "foto": fake_b64}, "badge": {"codice": "123", "foto": fake_b64}}
        d_dedup = {"utente": {"name": "Test", "foto": fake_b64}, "badge": {"codice": "123", "foto": _FOTO_REF_SENTINEL}}
        self.assertEqual(compute_student_content_hash(d_full), compute_student_content_hash(d_dedup))

    def test_version_endpoint_cdn_cache_headers_and_lxml_parser(self):
        from MastercomAPI import _parse_html

        resp = self.client.get('/api/version')
        self.assertEqual(resp.status_code, 200)
        cc = resp.headers.get("Cache-Control", "")
        self.assertIn("s-maxage=300", cc)

        bare_rows = '<tr data-tipo="voto"><td><strong>8</strong></td><td><div class="bold">INFO</div><div>10/12/2026</div></td></tr>'
        soup = _parse_html(bare_rows)
        self.assertEqual(len(soup.find_all("tr", attrs={"data-tipo": "voto"})), 1)


if __name__ == '__main__':
    unittest.main()

