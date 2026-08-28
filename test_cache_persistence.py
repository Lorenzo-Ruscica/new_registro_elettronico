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


if __name__ == '__main__':
    unittest.main()
