from flask import Flask, request, jsonify, render_template, session, make_response
from MastercomAPI import MastercomAPI
import os
import requests
import time
import json
import re
import math
import random
import secrets
import string
import sqlite3
import hashlib
import smtplib
import urllib.parse
import subprocess
import tempfile
import shutil
import uuid
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date, time as dtime, timedelta
from zoneinfo import ZoneInfo

try:
    # pyrefly: ignore [missing-import]
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from firebase_store import (
    CACHE_SCHEMA_VERSION,
    compute_student_content_hash,
    has_firebase_credentials_configured,
    is_firebase_enabled,
    fs_get_student_cache,
    fs_save_student_cache,
    fs_get_student_sync_timestamps,
    fs_list_student_summaries,
    fs_get_subscriber,
    fs_upsert_subscriber,
    fs_list_subscribers,
    fs_get_notify_prefs,
    fs_save_notify_prefs,
    fs_get_all_notify_prefs_map,
    is_push_enabled_for_prefs,
    fs_get_user_share_profile,
    fs_save_share_code,
    fs_get_share_code,
    fs_get_share_code_doc,
    fs_revoke_share_code,
    fs_update_share_privacy,
    fs_record_battle_history,
    fs_clear_battle_history,
    fs_upsert_leaderboard,
    fs_get_leaderboard,
    fs_delete_leaderboard,
    fs_get_lb_consent,
    fs_set_lb_consent,
    fs_get_calendar_token,
    fs_save_calendar_token,
    fs_find_user_by_calendar_token,
    fs_list_popups,
    fs_save_popup,
    fs_toggle_popup,
    fs_delete_popup,
    fs_get_pending_popup_for_user,
    fs_mark_popup_seen,
    fs_submit_popup_response,
    fs_get_popup_results,
    fs_list_bans,
    fs_get_active_ban,
    fs_ban_user,
    fs_unban_user,
    fs_get_wrapped_snapshot,
    fs_save_wrapped_snapshot,
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=365)
app.config['SESSION_COOKIE_SECURE'] = (os.environ.get("VERCEL") == "1")
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Versione app: traccia il commit SHA o versione (calcolata una sola volta all'avvio del worker)
APP_VERSION = "v1.11.0"
_CACHED_BUILD_INFO = None


def get_app_build_info():
    global _CACHED_BUILD_INFO
    if _CACHED_BUILD_INFO is not None:
        return _CACHED_BUILD_INFO
    commit = os.environ.get("VERCEL_GIT_COMMIT_SHA")
    if commit:
        _CACHED_BUILD_INFO = {"version": APP_VERSION, "build_id": commit[:7]}
        return _CACHED_BUILD_INFO
    try:
        commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode("ascii").strip()
        if commit:
            _CACHED_BUILD_INFO = {"version": APP_VERSION, "build_id": commit}
            return _CACHED_BUILD_INFO
    except Exception:
        pass
    _CACHED_BUILD_INFO = {"version": APP_VERSION, "build_id": APP_VERSION}
    return _CACHED_BUILD_INFO


GLOBAL_CACHE = {}
GLOBAL_API = {}
CACHE_DURATION = int(os.environ.get("CACHE_DURATION", 7200)) # 2 ore (7200 secondi)


# Database temporaneo in RAM per i codici amico
SHARE_DB = {}

# ── Database di fallback su SQLite (inizializzato LAZY solo se Firebase non è attivo) ──
DB_PATH = None
_SQLITE_SCHEMA_READY = False


def get_db_path():
    env_path = os.environ.get("SQLITE_DB_PATH")
    if env_path:
        return env_path

    local_dir = os.path.dirname(__file__) or "."
    local_path = os.path.join(local_dir, 'leaderboard.db')

    # Se l'ambiente è Vercel / serverless oppure la directory dell'applicazione non è scrivibile
    is_serverless = bool(
        os.environ.get("VERCEL") == "1" or
        os.environ.get("AWS_LAMBDA_FUNCTION_NAME") or
        not os.access(local_dir, os.W_OK)
    )

    if is_serverless:
        tmp_dir = "/tmp" if os.path.exists("/tmp") and os.path.isdir("/tmp") else tempfile.gettempdir()
        tmp_path = os.path.join(tmp_dir, "leaderboard.db")
        if not os.path.exists(tmp_path) and os.path.exists(local_path) and not has_firebase_credentials_configured():
            try:
                shutil.copy2(local_path, tmp_path)
            except Exception:
                pass
        return tmp_path

    return local_path


def _open_raw_sqlite():
    global DB_PATH
    if not DB_PATH:
        DB_PATH = get_db_path()
    dir_name = os.path.dirname(DB_PATH) or "."
    if not os.access(dir_name, os.W_OK):
        DB_PATH = get_db_path()
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    global _SQLITE_SCHEMA_READY
    try:
        with _open_raw_sqlite() as conn:
            # Cache persistente dati studente
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_data (
                    user_hash TEXT PRIMARY KEY,
                    data      TEXT NOT NULL,
                    last_sync REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS leaderboard (
                    user_hash    TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    media        REAL NOT NULL,
                    submitted_at TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            # Preferenze utente (consenso classifica) — salvate lato server
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_prefs (
                    user_hash  TEXT PRIMARY KEY,
                    lb_consent TEXT NOT NULL,
                    updated_at TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            # Conteggio messaggi AI giornalieri per utente
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ai_usage (
                    user_hash  TEXT,
                    usage_date TEXT,
                    count      INTEGER DEFAULT 0,
                    PRIMARY KEY (user_hash, usage_date)
                )
            """)
            # Sottoscrittori notifiche push per polling background
            conn.execute("""
                CREATE TABLE IF NOT EXISTS push_subscribers (
                    user_hash  TEXT PRIMARY KEY,
                    username   TEXT NOT NULL,
                    password   TEXT NOT NULL,
                    updated_at TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            # Preferenze notifiche utente (categoria per categoria)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_notify_prefs (
                    user_hash  TEXT PRIMARY KEY,
                    prefs_json TEXT NOT NULL,
                    updated_at TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            # Codici di condivisione e confronto persistenti
            conn.execute("""
                CREATE TABLE IF NOT EXISTS share_codes (
                    code       TEXT PRIMARY KEY,
                    user_hash  TEXT NOT NULL,
                    data_json  TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
            """)
            # Token privati per feed iCalendar / Google Calendar
            conn.execute("""
                CREATE TABLE IF NOT EXISTS calendar_tokens (
                    user_hash  TEXT PRIMARY KEY,
                    feed_token TEXT UNIQUE NOT NULL,
                    created_at TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            # Registro storico notifiche push inviate (deduplicazione assoluta persistente)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sent_notifications (
                    notification_id TEXT PRIMARY KEY,
                    user_hash       TEXT NOT NULL,
                    category        TEXT NOT NULL,
                    item_key        TEXT NOT NULL,
                    title           TEXT,
                    sent_at         TEXT DEFAULT (datetime('now','localtime'))
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sent_notif_user ON sent_notifications(user_hash)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sent_notif_item ON sent_notifications(item_key)")
            # Snapshot verificati dell'Anno Wrapped per anno scolastico
            conn.execute("""
                CREATE TABLE IF NOT EXISTS wrapped_snapshots (
                    user_hash    TEXT NOT NULL,
                    school_year  TEXT NOT NULL,
                    data_hash    TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at   REAL NOT NULL,
                    PRIMARY KEY (user_hash, school_year)
                )
            """)
            conn.commit()
            _SQLITE_SCHEMA_READY = True
    except Exception as e:
        app.logger.warning(f"Inizializzazione DB protetta: {e}")


def get_db():
    if not _SQLITE_SCHEMA_READY:
        init_db()
    return _open_raw_sqlite()


init_leaderboard_db = init_db
# Su Vercel con Firebase configurato evitiamo di copiare/inizializzare SQLite a ogni cold start
if not has_firebase_credentials_configured():
    init_db()


DEFAULT_NOTIFY_PREFS = {
    "all": True,
    "voti": True,
    "compiti": True,
    "argomenti": True,
    "agenda": True,
    "notizie": True,
    "assenze": True,
    "note": True,
    "prompt_dismissed": False,
    "prompt_accepted": False,
}

NOTIFY_PREF_BOOL_KEYS = (
    "all",
    "voti",
    "compiti",
    "argomenti",
    "agenda",
    "notizie",
    "assenze",
    "note",
    "prompt_dismissed",
    "prompt_accepted",
)

def get_user_notify_prefs(user_hash: str) -> dict:
    if not user_hash:
        return dict(DEFAULT_NOTIFY_PREFS)
    if is_firebase_enabled():
        fb_prefs = fs_get_notify_prefs(user_hash)
        res = dict(DEFAULT_NOTIFY_PREFS)
        if isinstance(fb_prefs, dict):
            res.update(fb_prefs)
        return res
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT prefs_json FROM user_notify_prefs WHERE user_hash = ?",
                (user_hash,)
            ).fetchone()
            if row and row["prefs_json"]:
                saved = json.loads(row["prefs_json"])
                res = dict(DEFAULT_NOTIFY_PREFS)
                res.update(saved)
                return res
    except Exception as e:
        app.logger.warning(f"Errore lettura user_notify_prefs per {user_hash}: {e}")
    return dict(DEFAULT_NOTIFY_PREFS)

def save_user_notify_prefs(user_hash: str, prefs: dict) -> bool:
    if not user_hash or not isinstance(prefs, dict):
        return False
    if is_firebase_enabled():
        return fs_save_notify_prefs(user_hash, prefs)
    try:
        with get_db() as conn:
            conn.execute("""
                INSERT INTO user_notify_prefs (user_hash, prefs_json, updated_at)
                VALUES (?, ?, datetime('now','localtime'))
                ON CONFLICT(user_hash) DO UPDATE SET
                    prefs_json = excluded.prefs_json,
                    updated_at = excluded.updated_at
            """, (user_hash, json.dumps(prefs, ensure_ascii=False)))
            conn.commit()
            return True
    except Exception as e:
        app.logger.error(f"Errore salvataggio user_notify_prefs per {user_hash}: {e}")
        return False


def hash_user(user: str) -> str:
    if not user:
        return ""
    return hashlib.sha256(str(user).encode('utf-8')).hexdigest()[:20]


def get_cached_user_data(user_hash):
    """
    Recupera lo snapshot dello studente da Cloud Firestore (primario) o SQLite (fallback).
    Se schema_version < CACHE_SCHEMA_VERSION, invalida la vecchia cache restituendo (None, 0)
    così da forzare una risincronizzazione pulita per tutti gli account.
    """
    if not user_hash:
        return None, 0

    if is_firebase_enabled():
        return fs_get_student_cache(user_hash)

    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT data, last_sync FROM user_data WHERE user_hash = ?",
                (user_hash,)
            ).fetchone()
            if row:
                data_dict = json.loads(row["data"])
                if not isinstance(data_dict, dict):
                    return None, 0
                if int(data_dict.get("schema_version") or 0) < CACHE_SCHEMA_VERSION:
                    return None, 0
                last_sync = float(row["last_sync"])
                return data_dict, last_sync
    except Exception as e:
        app.logger.error(f"Errore recupero user_data per {user_hash}: {e}")
    return None, 0


def save_user_data(user_hash, data_dict, prev_data=None):
    """
    Salva lo snapshot aggiornato su Cloud Firestore (primario, scrivendo SOLO se
    il content_hash dei dati è cambiato) o su SQLite locale (solo fallback offline).
    """
    if not user_hash or not data_dict or not isinstance(data_dict, dict):
        return False
    now = float(data_dict.get("last_sync") or time.time())
    data_dict["schema_version"] = CACHE_SCHEMA_VERSION
    data_dict["last_sync"] = now
    data_dict["timestamp"] = now

    new_hash = compute_student_content_hash(data_dict)

    if is_firebase_enabled():
        fb_ok = fs_save_student_cache(user_hash, data_dict, prev_data=prev_data, content_hash=new_hash)
        data_dict["_content_hash"] = new_hash
        return fb_ok

    data_dict["_content_hash"] = new_hash
    try:
        serializable = {k: v for k, v in data_dict.items() if k != "_content_hash"}
        json_data = json.dumps(serializable, ensure_ascii=False)
        with get_db() as conn:
            conn.execute("""
                INSERT INTO user_data (user_hash, data, last_sync)
                VALUES (?, ?, ?)
                ON CONFLICT(user_hash) DO UPDATE SET
                    data = excluded.data,
                    last_sync = excluded.last_sync
            """, (user_hash, json_data, now))
            conn.commit()
        return True
    except Exception as e:
        app.logger.error(f"Errore salvataggio SQLite user_data per {user_hash}: {e}")
        return False


def safe_str(val, default="") -> str:
    if val is None:
        return default
    return str(val).strip()


def merge_student_data(old_data, new_data):
    """
    Riconciliazione AUTOREVOLE dei dati studente da Mastercom:
    - Ogni sezione restituita con successo da Mastercom (lista valida, anche vuota [])
      SOSTITUISCE integralmente la vecchia lista salvata, così:
        * un voto cancellato o modificato sparisce/si aggiorna subito;
        * un'assenza giustificata sostituisce quella non giustificata senza mai sdoppiarsi.
    - Solo se una singola chiamata a Mastercom fallisce per errore di rete (valore None),
      viene mantenuta come fallback la precedente lista in cache.
    """
    if not new_data or not isinstance(new_data, dict):
        return old_data if isinstance(old_data, dict) else {}
    old_dict = old_data if isinstance(old_data, dict) else {}

    merged = {}
    if old_dict.get("_sent_keys"):
        merged["_sent_keys"] = list(old_dict["_sent_keys"])

    # 1. Utente (preserva la foto Data URI in cache solo se il nuovo fetch non l'ha estratta)
    utente_old = old_dict.get("utente") if isinstance(old_dict.get("utente"), dict) else {}
    utente_new = new_data.get("utente") if isinstance(new_data.get("utente"), dict) else {}
    utente_merged = dict(utente_old)
    for k, v in utente_new.items():
        if v:
            utente_merged[k] = v
    merged["utente"] = utente_merged

    def _date_sort_key(item):
        if not isinstance(item, dict):
            return 0
        raw_d = safe_str(item.get("data"))
        parts = re.split(r'[/.-]', raw_d)
        if len(parts) == 3:
            try:
                if len(parts[0]) == 4:
                    return int(parts[0]) * 10000 + int(parts[1]) * 100 + int(parts[2])
                return int(parts[2]) * 10000 + int(parts[1]) * 100 + int(parts[0])
            except (ValueError, TypeError):
                pass
        return 0

    def _dedup_section(items, key_fn, sort_by_date=False):
        seen = set()
        out = []
        for itm in items:
            if isinstance(itm, dict):
                k = key_fn(itm)
                if k not in seen:
                    seen.add(k)
                    out.append(itm)
        if sort_by_date:
            out.sort(key=_date_sort_key, reverse=True)
        return out

    # 2. Voti (autorevole da Mastercom)
    raw_voti = new_data.get("voti")
    if isinstance(raw_voti, list):
        merged["voti"] = _dedup_section(
            raw_voti,
            lambda v: (
                safe_str(v.get("data")),
                safe_str(v.get("materia")).lower(),
                safe_str(v.get("voto")),
                safe_str(v.get("descrizione")),
                safe_str(v.get("tipo")),
            ),
            sort_by_date=True,
        )
    else:
        merged["voti"] = list(old_dict.get("voti") or [])

    # 3. Agenda (autorevole da Mastercom)
    raw_agenda = new_data.get("agenda")
    if isinstance(raw_agenda, list):
        merged["agenda"] = _dedup_section(
            raw_agenda,
            lambda a: (
                safe_str(a.get("data")),
                safe_str(a.get("titolo") or a.get("nota")).lower(),
                safe_str(a.get("orario")),
                safe_str(a.get("tipo")).lower(),
                safe_str(a.get("docente")).lower(),
            ),
            sort_by_date=True,
        )
    else:
        merged["agenda"] = list(old_dict.get("agenda") or [])

    # 4. Argomenti & Compiti (autorevole da Mastercom)
    raw_arg = new_data.get("argomenti")
    if isinstance(raw_arg, list):
        merged["argomenti"] = _dedup_section(
            raw_arg,
            lambda c: (
                safe_str(c.get("data")),
                safe_str(c.get("materia")).lower(),
                safe_str(c.get("compiti") or c.get("contenuto")).lower(),
                safe_str(c.get("argomento")).lower(),
                safe_str(c.get("tipo")).lower(),
            ),
            sort_by_date=True,
        )
    else:
        merged["argomenti"] = list(old_dict.get("argomenti") or [])

    # 5. Assenze (autorevole da Mastercom — elimina lo sdoppiamento quando viene giustificata)
    raw_ass = new_data.get("assenze")
    if isinstance(raw_ass, list):
        merged["assenze"] = _dedup_section(
            raw_ass,
            lambda a: (
                safe_str(a.get("data")),
                safe_str(a.get("tipo")).lower(),
                safe_str(a.get("ore")),
                safe_str(a.get("dettaglio") or a.get("descrizione")).lower(),
                bool(a.get("giustificata")),
            ),
            sort_by_date=True,
        )
    else:
        merged["assenze"] = list(old_dict.get("assenze") or [])

    # 6. Note disciplinari (autorevole da Mastercom)
    raw_note = new_data.get("note")
    if isinstance(raw_note, list):
        merged["note"] = _dedup_section(
            raw_note,
            lambda n: (
                safe_str(n.get("data")),
                safe_str(n.get("docente")).lower(),
                safe_str(n.get("testo") or n.get("contenuto")),
            ),
            sort_by_date=False,
        )
    else:
        merged["note"] = list(old_dict.get("note") or [])

    # 7. Notizie / Bacheca (autorevole da Mastercom)
    raw_noz = new_data.get("notizie")
    if isinstance(raw_noz, list):
        def _notiz_key(noz):
            nid = safe_str(noz.get("id_tread") or noz.get("id"))
            if nid:
                return "id:" + nid
            return (
                safe_str(noz.get("data")),
                safe_str(noz.get("oggetto")).lower(),
                safe_str(noz.get("mittente")).lower(),
            )
        merged["notizie"] = _dedup_section(raw_noz, _notiz_key, sort_by_date=False)
    else:
        merged["notizie"] = list(old_dict.get("notizie") or [])

    # 8. Orario, corsi, badge
    for list_key in ("orario", "corsi"):
        if isinstance(new_data.get(list_key), list):
            merged[list_key] = new_data[list_key]
        else:
            merged[list_key] = list(old_dict.get(list_key) or [])

    new_badge = new_data.get("badge")
    old_badge = old_dict.get("badge") if isinstance(old_dict.get("badge"), dict) else {}
    if isinstance(new_badge, dict) and new_badge.get("codice"):
        badge_merged = dict(new_badge)
        if not badge_merged.get("foto") and old_badge.get("foto"):
            badge_merged["foto"] = old_badge["foto"]
        merged["badge"] = badge_merged
    elif old_badge:
        merged["badge"] = dict(old_badge)
    else:
        merged["badge"] = {}

    now = time.time()
    merged["schema_version"] = CACHE_SCHEMA_VERSION
    merged["timestamp"] = now
    merged["last_sync"] = now
    return merged


reconcile_student_data = merge_student_data


def get_user_cached_or_db_data(user):
    """
    Recupera i dati dello studente cercando prima in GLOBAL_CACHE (RAM, solo se schema v3+),
    poi su Cloud Firestore / SQLite tramite get_cached_user_data.
    """
    if not user:
        return None, 0
    if user in GLOBAL_CACHE:
        cached = GLOBAL_CACHE[user]
        if isinstance(cached, dict) and int(cached.get("schema_version") or 0) >= CACHE_SCHEMA_VERSION:
            last_sync = cached.get("last_sync", cached.get("timestamp", 0))
            return cached, last_sync
        GLOBAL_CACHE.pop(user, None)

    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    cached_db, last_sync = get_cached_user_data(user_hash)
    if cached_db:
        GLOBAL_CACHE[user] = cached_db
        return cached_db, last_sync
    return None, 0


def fetch_data_sequential(api, categories: set[str] | None = None):
    # Esegue in modo rigorosamente sequenziale per non invalidare la current_key.
    # Se categories è specificato (es. nel cron), scarica SOLO le sezioni richieste
    # lasciando None le altre così reconcile_student_data preserva orario/corsi/badge in cache.
    now = time.time()
    data = {"utente": (api.data_session.get("user_info", {}) if getattr(api, "data_session", None) and isinstance(api.data_session, dict) else {})}
    for key, fetch_fn in [
        ("voti", api.prendi_voti),
        ("agenda", api.get_agenda),
        ("argomenti", api.get_argomenti_compiti),
        ("assenze", api.get_assenze),
        ("note", api.get_note),
        ("notizie", api.get_notizie),
        ("orario", api.get_orario),
        ("corsi", api.get_corsi),
        ("badge", api.get_badge),
    ]:
        if categories is not None and key not in categories:
            data[key] = None
            continue
        try:
            data[key] = fetch_fn()
        except Exception as ex:
            app.logger.error(f"[FETCH] Errore recupero {key}: {ex}")
            data[key] = None

    if getattr(api, "data_session", None) and isinstance(api.data_session, dict):
        user_info = api.data_session.get("user_info")
        if isinstance(user_info, dict) and user_info:
            merged_utente = dict(data.get("utente") or {})
            for k, v in user_info.items():
                if v:
                    merged_utente[k] = v
            data["utente"] = merged_utente

    if isinstance(data.get("badge"), dict) and data["badge"].get("foto"):
        if not isinstance(data.get("utente"), dict):
            data["utente"] = {}
        if not data["utente"].get("foto") or str(data["badge"]["foto"]).startswith("data:"):
            data["utente"]["foto"] = data["badge"]["foto"]

    data["timestamp"] = now
    data["last_sync"] = now
    return data

def _clean_onesignal_val(val: str) -> str:
    if not val:
        return ""
    v = val.strip().strip("'").strip('"')
    if v.lower().startswith("authorization:"):
        v = v.split(":", 1)[1].strip()
    for prefix in ("key ", "bearer ", "basic "):
        if v.lower().startswith(prefix):
            v = v[len(prefix):].strip()
    return v

def _execute_onesignal_request(url: str, payload: dict, rest_key: str):
    """
    Invia la richiesta a OneSignal provando i vari schemi di autorizzazione supportati (Key, Basic, Bearer)
    e provando sia il nuovo endpoint api.onesignal.com che onesignal.com.
    """
    clean_k = _clean_onesignal_val(rest_key)
    if not clean_k:
        return None

    # Ordine di preferenza in base al prefisso della chiave
    if clean_k.startswith("os_v2_"):
        auth_variants = [f"Key {clean_k}", f"Bearer {clean_k}", f"Basic {clean_k}"]
    else:
        auth_variants = [f"Basic {clean_k}", f"Key {clean_k}", f"Bearer {clean_k}"]

    endpoints = [url]
    if "api.onesignal.com" not in url:
        endpoints.append("https://api.onesignal.com/notifications")
    else:
        endpoints.append("https://onesignal.com/api/v1/notifications")

    last_res = None
    for ep in endpoints:
        for auth_h in auth_variants:
            try:
                headers = {
                    "Authorization": auth_h,
                    "Content-Type": "application/json; charset=utf-8"
                }
                res = requests.post(ep, headers=headers, json=payload, timeout=10)
                if res.status_code in (200, 201):
                    return res
                last_res = res
            except Exception as ex:
                app.logger.warning(f"[PUSH TRY] Errore connessione a {ep} con {auth_h[:8]}...: {ex}")

    return last_res

NAMESPACE_EDUTRACK_NOTIF = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')

def get_item_category(cat: str, itm: dict = None) -> str:
    if cat == "argomenti":
        return "compito" if (itm and itm.get("tipo") == "assegnazione") else "argomento"
    mapping = {
        "voti": "voto",
        "agenda": "agenda",
        "notizie": "notizia",
        "assenze": "assenza",
        "note": "nota"
    }
    return mapping.get(cat, cat)

def build_item_key(user_hash: str, category: str, itm: dict) -> str:
    if not isinstance(itm, dict):
        return ""
    if category == "voto":
        return f"{user_hash}:voto:{safe_str(itm.get('materia'))}:{safe_str(itm.get('data'))}:{safe_str(itm.get('voto'))}:{safe_str(itm.get('descrizione'))}"
    elif category == "compito":
        return f"{user_hash}:compito:{safe_str(itm.get('materia'))}:{safe_str(itm.get('data'))}:{safe_str(itm.get('contenuto') or itm.get('compiti') or itm.get('argomento'))}"
    elif category == "argomento":
        return f"{user_hash}:argomento:{safe_str(itm.get('materia'))}:{safe_str(itm.get('data'))}:{safe_str(itm.get('contenuto') or itm.get('argomento'))}:{safe_str(itm.get('docente'))}"
    elif category == "agenda":
        return f"{user_hash}:agenda:{safe_str(itm.get('data'))}:{safe_str(itm.get('titolo') or itm.get('nota'))}:{safe_str(itm.get('orario'))}:{safe_str(itm.get('docente'))}"
    elif category == "notizia":
        nid = safe_str(itm.get('id_tread') or itm.get('id') or itm.get('oggetto'))
        return f"{user_hash}:notizia:{nid}:{safe_str(itm.get('data'))}"
    elif category == "assenza":
        return f"{user_hash}:assenza:{safe_str(itm.get('data'))}:{safe_str(itm.get('tipo'))}:{safe_str(itm.get('descrizione') or itm.get('dettaglio'))}"
    elif category == "nota":
        return f"{user_hash}:nota:{safe_str(itm.get('contenuto') or itm.get('testo'))}"
    return ""

def build_item_uuid(item_key: str) -> str:
    return str(uuid.uuid5(NAMESPACE_EDUTRACK_NOTIF, item_key))

ITALIAN_MONTHS_MAP = {
    'gen': 1, 'gennaio': 1,
    'feb': 2, 'febbraio': 2,
    'mar': 3, 'marzo': 3,
    'apr': 4, 'aprile': 4,
    'mag': 5, 'maggio': 5,
    'giu': 6, 'giugno': 6,
    'lug': 7, 'luglio': 7,
    'ago': 8, 'agosto': 8,
    'set': 9, 'settembre': 9,
    'ott': 10, 'ottobre': 10,
    'nov': 11, 'novembre': 11,
    'dic': 12, 'dicembre': 12
}

def parse_item_date(data_str: str):
    if not data_str:
        return None
    s = str(data_str).strip().lower()
    for fmt in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%y'):
        try:
            m = re.search(r'\d{1,4}[/-]\d{1,2}[/-]\d{2,4}', s)
            if m:
                return datetime.strptime(m.group(0), fmt).date()
        except ValueError:
            pass
    m = re.search(r'(\d{1,2})\s+([a-z]{3,9})', s)
    if m:
        try:
            day = int(m.group(1))
            mon_str = m.group(2)
            month = ITALIAN_MONTHS_MAP.get(mon_str)
            if month:
                today = datetime.now().date()
                year = today.year
                d = datetime(year, month, day).date()
                if (d - today).days > 180:
                    d = datetime(year - 1, month, day).date()
                return d
        except Exception:
            pass
    return None

def is_item_too_old(data_str: str, max_days: int = 14) -> bool:
    if not data_str:
        return False
    d = parse_item_date(data_str)
    if not d:
        return False
    today = datetime.now().date()
    return d < (today - timedelta(days=max_days))

def is_notification_already_sent(user_hash: str, item_key: str, in_memory_keys: set = None) -> bool:
    if in_memory_keys is not None and item_key in in_memory_keys:
        return True
    if is_firebase_enabled():
        # Su Firebase le chiavi notificate sono tutte incluse in _sent_keys dentro student_cache/{user_hash}
        return False
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT 1 FROM sent_notifications WHERE item_key = ? OR notification_id = ?",
                (item_key, item_key)
            ).fetchone()
            if row:
                return True
    except Exception as e:
        app.logger.warning(f"Errore verifica sent_notifications: {e}")
    return False

def mark_notification_sent(user_hash: str, notification_id: str, category: str, item_key: str, title: str):
    if is_firebase_enabled():
        # Su Firebase viene salvata atomicamente in _sent_keys dentro student_cache/{user_hash} (0 scritture extra)
        return
    try:
        with get_db() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO sent_notifications (notification_id, user_hash, category, item_key, title, sent_at)
                VALUES (?, ?, ?, ?, ?, datetime('now','localtime'))
            """, (notification_id, user_hash, category, item_key, title))
            conn.commit()
    except Exception as e:
        app.logger.warning(f"Errore registrazione sent_notification: {e}")

def send_push_notification(user_hash: str, title: str, message: str, data_payload: dict = None, idempotency_key: str = None, collapse_id: str = None):
    """
    Invia una notifica push tramite le REST API di OneSignal a un singolo utente con supporto a idempotency_key.
    """
    onesignal_app_id = _clean_onesignal_val(os.environ.get("ONESIGNAL_APP_ID", ""))
    onesignal_rest_key = _clean_onesignal_val(os.environ.get("ONESIGNAL_REST_KEY", ""))
    if not onesignal_app_id or not onesignal_rest_key:
        app.logger.warning(f"[PUSH] OneSignal non configurato (ONESIGNAL_APP_ID o ONESIGNAL_REST_KEY assenti). Notifica per {user_hash}: '{title}' - '{message}'")
        return False

    url = "https://onesignal.com/api/v1/notifications"
    payload = {
        "app_id": onesignal_app_id,
        "include_aliases": {"external_id": [user_hash]},
        "target_channel": "push",
        "headings": {"en": title, "it": title},
        "contents": {"en": message, "it": message},
        "priority": 10,
        "ttl": 259200,
        "chrome_web_badge": "/static/icons/badge-96.png"
    }
    if data_payload:
        payload["data"] = data_payload
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    if collapse_id:
        payload["collapse_id"] = collapse_id

    try:
        res = _execute_onesignal_request(url, payload, onesignal_rest_key)
        if res and res.status_code in (200, 201):
            app.logger.info(f"[PUSH] Notifica inviata con successo a {user_hash}: {title}")
            return True
        else:
            err_text = res.text if res else "Nessuna risposta"
            app.logger.error(f"[PUSH] Errore risposta OneSignal: {err_text}")
            return False
    except Exception as e:
        app.logger.error(f"[PUSH] Errore rete invio notifica OneSignal: {e}")
        return False

def send_broadcast_push_notification(title: str, message: str, url: str = None, data_payload: dict = None):
    """
    Invia una notifica push a TUTTI gli utenti registrati su OneSignal.
    """
    onesignal_app_id = _clean_onesignal_val(os.environ.get("ONESIGNAL_APP_ID", ""))
    onesignal_rest_key = _clean_onesignal_val(os.environ.get("ONESIGNAL_REST_KEY", ""))
    if not onesignal_app_id or not onesignal_rest_key:
        app.logger.warning(f"[PUSH BROADCAST] OneSignal non configurato. Notifica: '{title}' - '{message}'")
        return False, "OneSignal non configurato sul server (ONESIGNAL_APP_ID o ONESIGNAL_REST_KEY mancanti nelle Environment Variables)"

    endpoint = "https://onesignal.com/api/v1/notifications"
    payload = {
        "app_id": onesignal_app_id,
        "included_segments": ["Total Subscriptions"],
        "target_channel": "push",
        "headings": {"en": title, "it": title},
        "contents": {"en": message, "it": message},
        "priority": 10,
        "ttl": 259200,
        "chrome_web_badge": "/static/icons/badge-96.png"
    }
    if url:
        payload["url"] = url
    if data_payload:
        payload["data"] = data_payload

    try:
        res = _execute_onesignal_request(endpoint, payload, onesignal_rest_key)
        resp_data = res.json() if (res and res.content) else {}
        if res and res.status_code in (200, 201):
            recipients = resp_data.get("recipients", 0)
            app.logger.info(f"[PUSH BROADCAST] Inviata a {recipients} dispositivi: {title}")
            return True, f"Notifica inviata con successo! ({recipients} destinatari)"
        else:
            err_msg = resp_data.get("errors", [res.text if res else "Errore connessione"])
            if isinstance(err_msg, list):
                err_msg = err_msg[0]
            masked_key = f"{onesignal_rest_key[:6]}...{onesignal_rest_key[-4:] if len(onesignal_rest_key)>6 else ''} (len={len(onesignal_rest_key)})"
            app.logger.error(f"[PUSH BROADCAST] Errore OneSignal ({res.status_code if res else 'N/A'}): {err_msg}")
            return False, f"Errore OneSignal: {err_msg} [Chiave configurata: {masked_key}]"
    except Exception as e:
        app.logger.error(f"[PUSH BROADCAST] Eccezione: {e}")
        return False, f"Errore di rete: {str(e)}"


# Accesso esclusivo Admin DB: SOLO l'account Mastercom verificato di Lorenzo Ruscica
ADMIN_OWNER_HASHES = {"07686489b82f50c063ab"} | {
    h.strip() for h in os.environ.get("ADMIN_USER_HASHES", "").split(",") if h.strip()
}


def is_admin_owner_hash(user_hash: str) -> bool:
    return bool(user_hash and user_hash in ADMIN_OWNER_HASHES)


def _is_authenticated_admin_owner() -> bool:
    """
    Verifica lato server (tramite cookie di sessione Flask firmato crittograficamente
    dopo login Mastercom verificato) che l'utente sia esclusivamente Lorenzo Ruscica.
    """
    user = session.get("user")
    pwd = session.get("password")
    if not user or not pwd:
        return False
    u_hash = hashlib.sha256(str(user).encode("utf-8")).hexdigest()[:20]
    return is_admin_owner_hash(u_hash)


def _is_valid_admin_secret(secret: str) -> bool:
    if not secret:
        return False
    admin_pass = os.environ.get("ADMIN_PASSWORD", "").strip()
    cron_key = os.environ.get("CRON_SECRET_KEY", "").strip()
    admin_key = os.environ.get("ADMIN_KEY", "").strip()
    valid_keys = {k for k in (admin_pass, cron_key, admin_key) if k}
    return bool(valid_keys and secret in valid_keys)


def _format_ban_error_message(ban_rec: dict) -> str:
    base = "Accesso a EduTrack sospeso."
    reason = str((ban_rec or {}).get("reason") or "").strip()
    until = (ban_rec or {}).get("until")
    parts = [base]
    if reason:
        parts.append(f"Motivo: {reason}")
    if until:
        try:
            dt_str = datetime.fromtimestamp(float(until)).strftime("%d/%m/%Y alle %H:%M")
            parts.append(f"Sospensione attiva fino al {dt_str}.")
        except Exception:
            pass
    return " ".join(parts)


@app.before_request
def _enforce_student_ban_guard():
    """
    Blocca tutte le API scolastiche mentre il ban è attivo mantenendo la sessione loggata,
    così il client mostra la schermata dedicata del ban e riparte da solo appena scade.
    """
    path = request.path or ""
    if not path.startswith("/api/"):
        return None
    if path in ("/api/login", "/api/logout", "/api/version", "/api/ban/status", "/api/cron/check-updates") or path.startswith("/api/admin/"):
        return None
    user = session.get("user")
    if not user:
        return None
    u_hash = hashlib.sha256(str(user).encode("utf-8")).hexdigest()[:20]
    if is_admin_owner_hash(u_hash):
        return None
    ban_rec = fs_get_active_ban(u_hash)
    if not ban_rec:
        return None

    msg = _format_ban_error_message(ban_rec)
    return jsonify({
        "success": False,
        "error": msg,
        "message": msg,
        "banned": True,
        "ban": ban_rec,
    }), 403


@app.route("/api/ban/status", methods=["GET"])
def student_ban_status():
    if "user" not in session:
        return jsonify({"success": False, "error": "Non autorizzato"}), 401
    user = session["user"]
    u_hash = hashlib.sha256(str(user).encode("utf-8")).hexdigest()[:20]
    if is_admin_owner_hash(u_hash):
        return jsonify({"success": True, "banned": False, "ban": None})
    if request.args.get("refresh") == "1":
        fs_list_bans(force_refresh=True)
    ban_rec = fs_get_active_ban(u_hash)
    return jsonify({
        "success": True,
        "banned": bool(ban_rec),
        "ban": ban_rec,
    })


@app.route("/api/ext/console.js", methods=["GET"])
def serve_admin_console_js():
    """
    Consegna dinamicamente il codice JS/HTML/CSS della Console Admin (DB + Push)
    SOLO se la sessione firmata appartiene a Lorenzo Ruscica.
    Per chiunque altro restituisce 404 Not Found (zero tracce rivelate).
    """
    if not _is_authenticated_admin_owner():
        return "", 404
    from admin_console import ADMIN_CONSOLE_JS
    resp = make_response(ADMIN_CONSOLE_JS)
    resp.headers["Content-Type"] = "application/javascript; charset=utf-8"
    resp.headers["Cache-Control"] = "private, no-store, no-cache, must-revalidate, max-age=0"
    return resp


@app.route("/api/admin/broadcast", methods=["POST"])
def admin_broadcast():
    """
    Endpoint per inviare notifiche push broadcast a tutti gli utenti.
    Autorizzato SOLO per la sessione di Lorenzo Ruscica (o chiave env server-side).
    """
    data = request.get_json(silent=True) or {}
    secret = str(data.get("secret") or "").strip()

    if not (_is_authenticated_admin_owner() or _is_valid_admin_secret(secret)):
        return "", 404

    title = str(data.get("title") or "").strip()
    message = str(data.get("message") or "").strip()
    url = str(data.get("url") or "").strip()
    view = str(data.get("view") or "").strip()

    if not title or not message:
        return jsonify({"success": False, "error": "Titolo e Messaggio sono obbligatori."}), 400

    data_payload = {"view": view} if view else None
    success, msg = send_broadcast_push_notification(title, message, url=url or None, data_payload=data_payload)

    if success:
        return jsonify({"success": True, "message": msg})
    else:
        return jsonify({"success": False, "error": msg}), 500


@app.route("/admin-push", strict_slashes=False)
@app.route("/admin-push/", strict_slashes=False)
def admin_push_page():
    if not _is_authenticated_admin_owner():
        return "", 404
    resp = make_response("", 302)
    resp.headers["Location"] = "/#admin-push"
    return resp


@app.route("/admin-db", strict_slashes=False)
@app.route("/admin-db/", strict_slashes=False)
def admin_db_page():
    if not _is_authenticated_admin_owner():
        return "", 404
    resp = make_response("", 302)
    resp.headers["Location"] = "/#admin-db"
    return resp


@app.route("/api/admin/db/list", methods=["GET", "POST"])
def admin_db_list():
    """
    Restituisce l'elenco leggero degli studenti salvati su Cloud Firestore (o SQLite in fallback).
    Per qualsiasi utente diverso da Lorenzo Ruscica restituisce 404 Not Found.
    """
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    force_refresh = bool(data.get("refresh") or request.args.get("refresh") in ("1", "true"))
    fb_active = is_firebase_enabled()

    if fb_active:
        real_students = fs_list_student_summaries(force_refresh=force_refresh)
    else:
        real_students = []
        try:
            with get_db() as conn:
                rows = conn.execute("SELECT user_hash, data, last_sync FROM user_data ORDER BY last_sync DESC").fetchall()
                for r in rows:
                    raw = r["data"] or "{}"
                    try:
                        parsed = json.loads(raw)
                    except Exception:
                        parsed = {}
                    u_name = (parsed.get("utente") or {}).get("name") if isinstance(parsed.get("utente"), dict) else "Studente"
                    real_students.append({
                        "user_hash": r["user_hash"],
                        "student_name": u_name or "Studente",
                        "schema_version": int(parsed.get("schema_version") or 0),
                        "last_sync": float(r["last_sync"] or 0),
                        "updated_at": "",
                        "compressed_bytes": len(raw.encode("utf-8")),
                        "encoding": "sqlite_json",
                        "content_hash": "",
                        "is_fake": False,
                    })
        except Exception as exc:
            app.logger.error(f"[AdminDB] Errore lettura fallback SQLite: {exc}")

    active_bans = fs_list_bans(force_refresh=force_refresh)
    seen_hashes = set()
    for s in real_students:
        uh = s.get("user_hash", "")
        seen_hashes.add(uh)
        s["ban"] = active_bans.get(uh)
        s["is_owner"] = is_admin_owner_hash(uh)

    for b_hash, b_rec in active_bans.items():
        if b_hash not in seen_hashes:
            real_students.append({
                "user_hash": b_hash,
                "student_name": b_rec.get("student_name") or "Studente Bannato",
                "schema_version": CACHE_SCHEMA_VERSION,
                "last_sync": float(b_rec.get("banned_at") or 0),
                "updated_at": "",
                "compressed_bytes": 0,
                "encoding": "ban_only",
                "content_hash": "",
                "is_fake": False,
                "ban": b_rec,
                "is_owner": False,
            })

    real_students.sort(key=lambda x: (1 if x.get("ban") else 0, float(x.get("last_sync") or 0)), reverse=True)
    total_bytes = sum(int(s.get("compressed_bytes") or 0) for s in real_students)

    return jsonify({
        "success": True,
        "firebase_enabled": fb_active,
        "total_students": len(real_students),
        "banned_count": len(active_bans),
        "total_compressed_bytes": total_bytes,
        "students": real_students,
    })


@app.route("/api/admin/db/student", methods=["GET", "POST"])
def admin_db_student():
    """
    Decomprime e restituisce i dati completi di UN singolo studente solo per la sessione
    autenticata di Lorenzo Ruscica (1 lettura Firestore, 0 scritture).
    """
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    user_hash = str(data.get("user_hash") or request.args.get("user_hash") or "").strip()
    if not user_hash:
        return jsonify({"success": False, "error": "user_hash mancante."}), 400

    ban_info = fs_get_active_ban(user_hash)
    cached_data, last_sync = get_cached_user_data(user_hash)
    if not cached_data:
        if ban_info:
            return jsonify({
                "success": True,
                "user_hash": user_hash,
                "last_sync": ban_info.get("banned_at", 0),
                "ban": ban_info,
                "is_owner": is_admin_owner_hash(user_hash),
                "data": {"utente": {"name": ban_info.get("student_name") or "Studente"}},
            })
        return jsonify({"success": False, "error": "Dati studente non trovati o cache obsoleta."}), 404

    clean_data = {
        k: v for k, v in cached_data.items()
        if k not in ("_content_hash", "_sent_keys")
    }
    clean_data["sent_notifications_count"] = len(cached_data.get("_sent_keys") or [])
    return jsonify({
        "success": True,
        "user_hash": user_hash,
        "last_sync": last_sync,
        "ban": ban_info,
        "is_owner": is_admin_owner_hash(user_hash),
        "data": clean_data,
    })


@app.route("/api/admin/db/ban", methods=["POST"])
def admin_db_ban():
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    user_hash = str(data.get("user_hash") or "").strip()
    if not user_hash or not re.fullmatch(r"[0-9a-f]{16,40}", user_hash):
        return jsonify({"success": False, "error": "user_hash non valido."}), 400
    if is_admin_owner_hash(user_hash):
        return jsonify({"success": False, "error": "Non puoi bannare il tuo account proprietario."}), 400

    student_name = str(data.get("student_name") or "").strip()[:80]
    if not student_name:
        cached_d, _ = get_cached_user_data(user_hash)
        if isinstance(cached_d, dict) and isinstance(cached_d.get("utente"), dict):
            student_name = str(cached_d["utente"].get("name") or "").strip()[:80]
    reason = str(data.get("reason") or "").strip()[:300]
    duration = str(data.get("duration") or "forever").strip().lower()

    duration_seconds = {
        "1h": 3600,
        "24h": 86400,
        "7d": 7 * 86400,
        "30d": 30 * 86400,
        "forever": None,
    }
    if duration not in duration_seconds:
        duration = "forever"

    sec = duration_seconds[duration]
    until_ts = int(time.time() + sec) if sec else None

    rec = fs_ban_user(user_hash, student_name=student_name or "Studente", reason=reason, until=until_ts)
    if not rec:
        return jsonify({"success": False, "error": "Errore salvataggio ban sul database."}), 500

    # Espelli subito eventuali sessioni/cache in memoria per quello studente
    for u_key in list(GLOBAL_CACHE.keys()):
        if hashlib.sha256(str(u_key).encode()).hexdigest()[:20] == user_hash:
            GLOBAL_CACHE.pop(u_key, None)
            GLOBAL_API.pop(u_key, None)

    return jsonify({"success": True, "ban": rec})


@app.route("/api/admin/db/unban", methods=["POST"])
def admin_db_unban():
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    user_hash = str(data.get("user_hash") or "").strip()
    if not user_hash:
        return jsonify({"success": False, "error": "user_hash mancante."}), 400

    if not fs_unban_user(user_hash):
        return jsonify({"success": False, "error": "Errore rimozione ban dal database."}), 500
    return jsonify({"success": True, "user_hash": user_hash})


def _get_session_student_name(user: str, user_hash: str) -> str:
    """Ricava il nome reale dello studente dalla cache RAM o DB senza chiedere input manuale."""
    cached = GLOBAL_CACHE.get(user)
    if not isinstance(cached, dict):
        cached, _ = get_cached_user_data(user_hash)
    if isinstance(cached, dict):
        u_obj = cached.get("utente")
        if isinstance(u_obj, dict) and u_obj.get("name"):
            return str(u_obj["name"]).strip()
    return str(user or "Studente").strip()


@app.route("/admin-popup", strict_slashes=False)
@app.route("/admin-popup/", strict_slashes=False)
def admin_popup_page():
    if not _is_authenticated_admin_owner():
        return "", 404
    resp = make_response("", 302)
    resp.headers["Location"] = "/#admin-popup"
    return resp


@app.route("/api/admin/popups", methods=["GET", "POST"])
def admin_popups_list():
    """Elenco pop-up/sondaggi e statistiche sintetiche — riservato esclusivamente all'owner."""
    if not _is_authenticated_admin_owner():
        return "", 404

    items = fs_list_popups(force_refresh=True)
    enriched = []
    for p in items:
        pid = str(p.get("id") or "")
        stats = fs_get_popup_results(pid) if pid else {"shown_count": 0, "answers_count": 0, "skipped_count": 0}
        row = dict(p)
        row["shown_count"] = stats["shown_count"]
        row["answers_count"] = stats["answers_count"]
        row["skipped_count"] = stats["skipped_count"]
        enriched.append(row)

    return jsonify({
        "success": True,
        "popups": enriched,
    })


@app.route("/api/admin/popups/create", methods=["POST"])
def admin_popups_create():
    """Crea un nuovo pop-up one-time (avviso, scelta singola/multipla, testo libero, valutazione)."""
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    kind = str(data.get("kind") or "notice").strip().lower()
    if kind not in ("notice", "single", "multi", "text", "rating"):
        return jsonify({"success": False, "error": "Tipologia pop-up non valida."}), 400

    style = str(data.get("style") or "info").strip().lower()
    if style not in ("info", "feature", "warn", "danger"):
        style = "info"

    title = str(data.get("title") or "").strip()[:140]
    message = str(data.get("message") or "").strip()[:1200]
    if not title:
        return jsonify({"success": False, "error": "Il titolo del pop-up è obbligatorio."}), 400
    if kind == "notice" and not message:
        return jsonify({"success": False, "error": "Inserisci il testo dell'avviso."}), 400

    raw_options = data.get("options") if isinstance(data.get("options"), list) else []
    options = []
    seen_opt = set()
    for opt in raw_options:
        clean_opt = str(opt or "").strip()[:120]
        if clean_opt and clean_opt.lower() not in seen_opt:
            seen_opt.add(clean_opt.lower())
            options.append(clean_opt)
        if len(options) >= 12:
            break

    if kind in ("single", "multi") and len(options) < 2:
        return jsonify({"success": False, "error": "Inserisci almeno 2 opzioni per il sondaggio."}), 400

    allow_comment = bool(data.get("allow_comment")) if kind in ("single", "multi", "rating") else False
    placeholder = str(data.get("placeholder") or "").strip()[:140]
    default_btn = "Ho capito" if kind == "notice" else "Invia risposta"
    btn_label = (str(data.get("btn_label") or "").strip()[:40]) or default_btn

    allowed_views = {"", "dashboard", "voti", "confronta", "assenze", "agenda", "compiti", "argomenti", "notizie", "changelog"}
    link_view = str(data.get("link_view") or "").strip().lower()
    if link_view not in allowed_views:
        link_view = ""

    target = str(data.get("target") or "all").strip()
    if target != "all" and not re.fullmatch(r"[0-9a-f]{16,40}", target):
        return jsonify({"success": False, "error": "Destinatario non valido."}), 400
    target_name = str(data.get("target_name") or ("Tutti gli studenti" if target == "all" else target)).strip()[:80]

    popup_obj = {
        "id": "pop_" + secrets.token_hex(5),
        "kind": kind,
        "style": style,
        "title": title,
        "message": message,
        "options": options if kind in ("single", "multi") else [],
        "allow_comment": allow_comment,
        "placeholder": placeholder,
        "btn_label": btn_label,
        "link_view": link_view if kind == "notice" else "",
        "target": target,
        "target_name": target_name,
        "active": True,
        "created_at": round(time.time(), 2),
    }

    if not fs_save_popup(popup_obj):
        return jsonify({"success": False, "error": "Errore salvataggio pop-up sul database."}), 500

    return jsonify({"success": True, "popup": popup_obj})


@app.route("/api/admin/popups/toggle", methods=["POST"])
def admin_popups_toggle():
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    popup_id = str(data.get("popup_id") or "").strip()
    active = bool(data.get("active"))
    if not popup_id:
        return jsonify({"success": False, "error": "popup_id mancante."}), 400

    if not fs_toggle_popup(popup_id, active):
        return jsonify({"success": False, "error": "Pop-up non trovato o non aggiornabile."}), 404
    return jsonify({"success": True, "popup_id": popup_id, "active": active})


@app.route("/api/admin/popups/delete", methods=["POST"])
def admin_popups_delete():
    if not _is_authenticated_admin_owner():
        return "", 404

    data = request.get_json(silent=True) or {}
    popup_id = str(data.get("popup_id") or "").strip()
    if not popup_id:
        return jsonify({"success": False, "error": "popup_id mancante."}), 400

    fs_delete_popup(popup_id)
    return jsonify({"success": True, "popup_id": popup_id})


@app.route("/api/admin/popups/<popup_id>/results", methods=["GET"])
def admin_popups_results(popup_id):
    if not _is_authenticated_admin_owner():
        return "", 404

    pid = str(popup_id or "").strip()
    popups = fs_list_popups(force_refresh=False)
    popup_meta = next((p for p in popups if p.get("id") == pid), None)
    if not popup_meta:
        return jsonify({"success": False, "error": "Pop-up non trovato."}), 404

    res = fs_get_popup_results(pid)
    option_counts = {opt: 0 for opt in (popup_meta.get("options") or [])}
    rating_counts = {str(k): 0 for k in range(1, 6)}
    rating_vals = []

    for ans in res["answers"]:
        ch = ans.get("choice")
        if isinstance(ch, str) and ch:
            option_counts[ch] = option_counts.get(ch, 0) + 1
        chs = ans.get("choices")
        if isinstance(chs, list):
            for c in chs:
                if isinstance(c, str) and c:
                    option_counts[c] = option_counts.get(c, 0) + 1
        rt = ans.get("rating")
        if isinstance(rt, int) and 1 <= rt <= 5:
            rating_counts[str(rt)] = rating_counts.get(str(rt), 0) + 1
            rating_vals.append(rt)

    rating_avg = round(sum(rating_vals) / len(rating_vals), 2) if rating_vals else None

    return jsonify({
        "success": True,
        "popup": popup_meta,
        "shown_count": res["shown_count"],
        "answers_count": res["answers_count"],
        "skipped_count": res["skipped_count"],
        "option_counts": option_counts,
        "rating_counts": rating_counts,
        "rating_avg": rating_avg,
        "answers": res["answers"],
        "shown_only": res["shown_only"],
    })


@app.route("/api/popup/pending", methods=["GET"])
def student_popup_pending():
    if "user" not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user = session["user"]
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    pending = fs_get_pending_popup_for_user(user_hash)
    return jsonify({"success": True, "popup": pending})


@app.route("/api/popup/seen", methods=["POST"])
def student_popup_seen():
    """
    Segna il pop-up come visto appena si apre o viene chiuso/saltato,
    garantendo che compaia UNA SOLA VOLTA per account.
    """
    if "user" not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user = session["user"]
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    data = request.get_json(silent=True) or {}
    popup_id = str(data.get("popup_id") or "").strip()[:40]
    if not popup_id:
        return jsonify({"success": False, "error": "popup_id mancante."}), 400

    student_name = _get_session_student_name(user, user_hash)
    fs_mark_popup_seen(user_hash, popup_id, student_name=student_name)
    return jsonify({"success": True, "popup_id": popup_id})


@app.route("/api/popup/respond", methods=["POST"])
def student_popup_respond():
    if "user" not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user = session["user"]
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    data = request.get_json(silent=True) or {}
    popup_id = str(data.get("popup_id") or "").strip()[:40]
    if not popup_id:
        return jsonify({"success": False, "error": "popup_id mancante."}), 400

    popups = fs_list_popups(force_refresh=False)
    popup_meta = next((p for p in popups if p.get("id") == popup_id), None)
    if not popup_meta:
        return jsonify({"success": False, "error": "Sondaggio non più disponibile."}), 404

    kind = popup_meta.get("kind", "notice")
    valid_opts = set(popup_meta.get("options") or [])
    choice = None
    choices = None
    text_val = str(data.get("text") or "").strip()[:1000] or None
    rating_val = None

    if kind == "single":
        raw_c = str(data.get("choice") or "").strip()
        if not raw_c or (valid_opts and raw_c not in valid_opts):
            return jsonify({"success": False, "error": "Seleziona un'opzione valida."}), 400
        choice = raw_c
    elif kind == "multi":
        raw_list = data.get("choices") if isinstance(data.get("choices"), list) else []
        cleaned = [str(x).strip() for x in raw_list if str(x).strip() in valid_opts]
        if not cleaned:
            return jsonify({"success": False, "error": "Seleziona almeno un'opzione."}), 400
        choices = list(dict.fromkeys(cleaned))
    elif kind == "text":
        if not text_val:
            return jsonify({"success": False, "error": "Scrivi una risposta prima di inviare."}), 400
    elif kind == "rating":
        try:
            r_int = int(data.get("rating") or 0)
        except (TypeError, ValueError):
            r_int = 0
        if not (1 <= r_int <= 5):
            return jsonify({"success": False, "error": "Seleziona una valutazione da 1 a 5 stelle."}), 400
        rating_val = r_int

    student_name = _get_session_student_name(user, user_hash)
    answer_payload = {
        "choice": choice,
        "choices": choices,
        "text": text_val,
        "rating": rating_val,
    }
    if not fs_submit_popup_response(user_hash, popup_id, answer_payload, student_name=student_name):
        return jsonify({"success": False, "error": "Impossibile salvare la risposta."}), 500

    return jsonify({"success": True, "popup_id": popup_id})


@app.route("/")
def index():
    onesignal_app_id = os.environ.get("ONESIGNAL_APP_ID", "")
    info = get_app_build_info()
    return render_template("index.html", app_version=info["version"], build_id=info["build_id"], onesignal_app_id=onesignal_app_id)

@app.route('/sw.js')
def service_worker():
    """Serve il Service Worker con header no-cache e permessi globali per il browser."""
    response = make_response(app.send_static_file('sw.js'))
    response.headers['Content-Type'] = 'application/javascript'
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/OneSignalSDKWorker.js')
def onesignal_worker():
    """Serve il Service Worker di OneSignal alla root del dominio."""
    response = make_response(app.send_static_file('OneSignalSDKWorker.js'))
    response.headers['Content-Type'] = 'application/javascript'
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/api/version')
def api_version():
    """Endpoint usato dal client e Service Worker per controllare se c'è una nuova versione.
    Cachato sulla CDN di Vercel (che invalida automaticamente la cache a ogni nuovo deploy)."""
    info = get_app_build_info()
    res = jsonify(info)
    res.headers["Cache-Control"] = "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
    return res

@app.route('/favicon.ico')
def favicon():
    return app.send_static_file('favicon.ico')

@app.route('/robots.txt')
def robots():
    return app.send_static_file('robots.txt')

@app.route('/sitemap.xml')
def sitemap():
    return app.send_static_file('sitemap.xml')

@app.route("/api/user/notify-preferences", methods=["GET", "POST"])
def user_notify_preferences():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user = session['user']
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        prefs = get_user_notify_prefs(user_hash)
        for k in NOTIFY_PREF_BOOL_KEYS:
            if k in data:
                prefs[k] = bool(data[k])
        save_user_notify_prefs(user_hash, prefs)
        if user in GLOBAL_CACHE and isinstance(GLOBAL_CACHE[user], dict):
            GLOBAL_CACHE[user]["notify_prefs"] = dict(prefs)
        return jsonify({"success": True, "preferences": prefs})

    prefs = get_user_notify_prefs(user_hash)
    return jsonify({"success": True, "preferences": prefs})

@app.route("/api/user/test-push", methods=["POST"])
def user_test_push():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user = session['user']
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    success = send_push_notification(
        user_hash,
        "Notifica di Prova — EduTrack",
        "Le tue notifiche push su EduTrack funzionano alla perfezione! 🎉",
        data_payload={"view": "dashboard"}
    )
    if success:
        return jsonify({"success": True, "message": "Notifica di prova inviata con successo!"})
    else:
        return jsonify({"success": False, "error": "Invio notifica fallito. Verifica i permessi o la configurazione OneSignal."}), 500

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json or {}
    user = data.get("username", "").strip()
    password = data.get("password", "")
    
    if not user or not password:
        return jsonify({"success": False, "message": "Credenziali mancanti"}), 400

    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    active_ban = None if is_admin_owner_hash(user_hash) else fs_get_active_ban(user_hash)

    client_has_v3_cache = bool(
        data.get("has_local_cache")
        and int(data.get("client_schema_version") or 0) >= CACHE_SCHEMA_VERSION
    )

    # 1. Verifica credenziali salvate su Cloud Firestore (primario) o SQLite (fallback)
    is_saved = False
    fb_sub = fs_get_subscriber(user_hash)
    if fb_sub and fb_sub.get("password") == password:
        is_saved = True
    elif not is_firebase_enabled():
        try:
            with get_db() as conn:
                row = conn.execute("SELECT password FROM push_subscribers WHERE user_hash = ?", (user_hash,)).fetchone()
                if row and row["password"] == password:
                    is_saved = True
        except Exception:
            pass

    if is_saved and active_ban:
        session.permanent = True
        session['user'] = user
        session['password'] = password
        return jsonify({
            "success": True,
            "banned": True,
            "ban": active_ban,
            "user_hash": user_hash,
            "message": _format_ban_error_message(active_ban),
        })

    # Se il dispositivo ha già la cache locale v3 valida, evitiamo di leggere student_cache da Firestore!
    if is_saved and client_has_v3_cache:
        session.permanent = True
        session['user'] = user
        session['password'] = password
        resp_obj = {
            "success": True,
            "message": "Login istantaneo!",
            "user_hash": user_hash,
            "notify_prefs": get_user_notify_prefs(user_hash),
            "pending_popup": fs_get_pending_popup_for_user(user_hash),
            "cached": True,
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": None,
        }
        if is_admin_owner_hash(user_hash):
            resp_obj["_adm"] = 1
        return jsonify(resp_obj)

    cached_data, last_sync = get_cached_user_data(user_hash)

    if is_saved and cached_data:
        session.permanent = True
        session['user'] = user
        session['password'] = password
        user_np = get_user_notify_prefs(user_hash)
        pending_pop = fs_get_pending_popup_for_user(user_hash)
        cached_copy = {k: v for k, v in cached_data.items() if k != "_content_hash"}
        cached_copy["notify_prefs"] = user_np
        cached_copy["pending_popup"] = pending_pop
        GLOBAL_CACHE[user] = cached_data
        resp_obj = {
            "success": True,
            "message": "Login istantaneo!",
            "user_hash": user_hash,
            "notify_prefs": user_np,
            "pending_popup": pending_pop,
            "cached": True,
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": cached_copy,
        }
        if is_admin_owner_hash(user_hash):
            resp_obj["_adm"] = 1
        return jsonify(resp_obj)

    # 2. Login live su Mastercom (se nuovo utente, password modificata, o risincronizzazione forzata v3)
    has_cached_photo = bool(
        isinstance(cached_data, dict)
        and str((cached_data.get("utente") or {}).get("foto") or "").startswith("data:")
    )
    api = MastercomAPI(user, password)
    if api.login(fetch_photo=not has_cached_photo):
        session.permanent = True
        session['user'] = user
        session['password'] = password
        GLOBAL_API[user] = api

        fb_sub_saved = fs_upsert_subscriber(user_hash, user, password)
        if not fb_sub_saved and not is_firebase_enabled():
            try:
                with get_db() as conn:
                    conn.execute("""
                        INSERT INTO push_subscribers (user_hash, username, password, updated_at)
                        VALUES (?, ?, ?, datetime('now','localtime'))
                        ON CONFLICT(user_hash) DO UPDATE SET
                            username = excluded.username,
                            password = excluded.password,
                            updated_at = excluded.updated_at
                    """, (user_hash, user, password))
                    conn.commit()
            except Exception as e:
                app.logger.error(f"Errore registrazione push_subscriber per {user_hash}: {e}")

        if active_ban:
            return jsonify({
                "success": True,
                "banned": True,
                "ban": active_ban,
                "user_hash": user_hash,
                "message": _format_ban_error_message(active_ban),
            })

        response_cached = cached_data
        fresh_foto = (api.data_session.get("user_info") or {}).get("foto") if isinstance(getattr(api, "data_session", None), dict) else None
        if isinstance(cached_data, dict) and fresh_foto:
            response_cached = dict(cached_data)
            utente_copy = dict(cached_data.get("utente") or {})
            utente_copy["foto"] = fresh_foto
            response_cached["utente"] = utente_copy
            if isinstance(cached_data.get("badge"), dict):
                badge_copy = dict(cached_data["badge"])
                badge_copy["foto"] = fresh_foto
                response_cached["badge"] = badge_copy
            GLOBAL_CACHE[user] = response_cached

        user_np = get_user_notify_prefs(user_hash)
        pending_pop = fs_get_pending_popup_for_user(user_hash)
        if isinstance(response_cached, dict):
            response_cached = {k: v for k, v in response_cached.items() if k != "_content_hash"}
            response_cached["notify_prefs"] = user_np
            response_cached["pending_popup"] = pending_pop
        resp_obj = {
            "success": True,
            "message": "Login effettuato!",
            "user_hash": user_hash,
            "notify_prefs": user_np,
            "pending_popup": pending_pop,
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": response_cached if response_cached else None,
        }
        if is_admin_owner_hash(user_hash):
            resp_obj["_adm"] = 1
        return jsonify(resp_obj)
    else:
        return jsonify({"success": False, "message": "Credenziali non valide o login fallito."}), 401

@app.route("/api/data", methods=["GET"])
def get_all_data():
    if 'user' not in session or 'password' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user = session['user']
    password = session['password']
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]

    force_param = request.args.get('force', 'false').strip().lower()
    force = force_param in ('true', '1', 'yes')

    # 1. Verifica cache (RAM prima — solo se schema_version aggiornata — poi Cloud Firestore / SQLite)
    cached_data = None
    last_sync = 0

    if user in GLOBAL_CACHE and isinstance(GLOBAL_CACHE[user], dict) and int(GLOBAL_CACHE[user].get("schema_version") or 0) >= CACHE_SCHEMA_VERSION:
        cached_data = GLOBAL_CACHE[user]
        last_sync = cached_data.get("last_sync", cached_data.get("timestamp", 0))
    else:
        GLOBAL_CACHE.pop(user, None)
        cached_data, last_sync = get_cached_user_data(user_hash)
        if cached_data:
            GLOBAL_CACHE[user] = cached_data

    # 2. Se non è un refresh forzato (?force=true), restituisci SUBITO la cache se presente nel DB/RAM.
    # Questo rende il caricamento dell'app SEMPRE ISTANTANEO (~5ms) ed evita blocchi prolungati.
    now = time.time()
    CACHE_MAX_AGE_SECONDS = 900  # 15 minuti di validità cache
    is_fresh = (now - float(last_sync or 0)) < CACHE_MAX_AGE_SECONDS

    if cached_data and not force:
        response_data = {k: v for k, v in cached_data.items() if k != "_content_hash"}
        response_data["source"] = "database"
        response_data["last_sync"] = last_sync
        response_data["user_hash"] = user_hash
        response_data["notify_prefs"] = get_user_notify_prefs(user_hash)
        response_data["pending_popup"] = fs_get_pending_popup_for_user(user_hash)
        if is_admin_owner_hash(user_hash):
            response_data["_adm"] = 1
        response_data["is_stale"] = not is_fresh
        return jsonify(response_data)

    # 3. Sincronizzazione Live (Scraping) con riutilizzo istanza MastercomAPI se già connessa
    has_cached_photo = bool(
        isinstance(cached_data, dict)
        and str((cached_data.get("utente") or {}).get("foto") or "").startswith("data:")
    )
    has_cached_badge = bool(
        isinstance(cached_data, dict)
        and isinstance(cached_data.get("badge"), dict)
        and cached_data["badge"].get("codice")
    )

    api = GLOBAL_API.get(user)
    if api is None or not getattr(api, "data_session", None):
        api = MastercomAPI(user, password)
        if not api.login(fetch_photo=not has_cached_photo):
            GLOBAL_API.pop(user, None)
            if cached_data:
                fallback_data = dict(cached_data)
                fallback_data["source"] = "offline_fallback"
                fallback_data["warning"] = "Sessione scaduta, mostro dati salvati"
                fallback_data["last_sync"] = last_sync
                fallback_data["user_hash"] = user_hash
                return jsonify(fallback_data)
            return jsonify({"error": "Sessione scaduta"}), 401
        GLOBAL_API[user] = api

    live_categories = None
    if has_cached_badge and has_cached_photo:
        live_categories = {"voti", "agenda", "argomenti", "assenze", "note", "notizie", "orario", "corsi"}

    fresh_data = fetch_data_sequential(api, categories=live_categories)
    merged_data = merge_student_data(cached_data, fresh_data)

    now = time.time()
    merged_data["timestamp"] = now
    merged_data["last_sync"] = now

    # Preserva e arricchisci _sent_keys per evitare che elementi già sincronizzati vengano notificati dal cron
    sent_keys = set(cached_data.get("_sent_keys", [])) if (cached_data and isinstance(cached_data, dict)) else set()
    for cat in ("voti", "argomenti", "agenda", "notizie", "assenze", "note"):
        for itm in merged_data.get(cat, []):
            if isinstance(itm, dict):
                c_type = get_item_category(cat, itm)
                k = build_item_key(user_hash, c_type, itm)
                if k:
                    sent_keys.add(k)
    merged_data["_sent_keys"] = sorted(sent_keys)

    save_user_data(user_hash, merged_data, prev_data=cached_data)
    GLOBAL_CACHE[user] = merged_data

    response_data = {k: v for k, v in merged_data.items() if k != "_content_hash"}
    response_data["source"] = "live_sync"
    response_data["last_sync"] = now
    response_data["user_hash"] = user_hash
    response_data["notify_prefs"] = get_user_notify_prefs(user_hash)
    response_data["pending_popup"] = fs_get_pending_popup_for_user(user_hash)
    if is_admin_owner_hash(user_hash):
        response_data["_adm"] = 1
    return jsonify(response_data)


_ROME_TZ = ZoneInfo("Europe/Rome")


def is_cron_quiet_hours(now_dt: datetime | None = None) -> tuple[bool, str]:
    """
    Evita di sprecare Fluid Active CPU (e di importare gRPC/firebase_admin a freddo!)
    nelle ore notturne (22:00 - 06:45 ora italiana) e la domenica, quando la scuola
    non pubblica voti, assenze o circolari. Disattivabile con CRON_QUIET_HOURS_DISABLED=1.
    """
    if os.environ.get("CRON_QUIET_HOURS_DISABLED", "").strip() in ("1", "true", "yes"):
        return False, ""
    dt = now_dt.astimezone(_ROME_TZ) if now_dt else datetime.now(_ROME_TZ)
    if dt.weekday() == 6:
        return True, "sunday_quiet_hours"
    minutes_of_day = dt.hour * 60 + dt.minute
    # Finestra attiva: 06:45 (405) -> 22:00 (1320) Europe/Rome
    if minutes_of_day < 405 or minutes_of_day >= 1320:
        return True, f"night_quiet_hours ({dt.strftime('%H:%M')} Europe/Rome)"
    return False, ""


def _needed_mastercom_sections_for_prefs(prefs: dict) -> set[str]:
    """Restituisce SOLO le sezioni Mastercom necessarie alle categorie push attive dell'utente."""
    sections: set[str] = set()
    if not prefs.get("all", True):
        return sections
    if prefs.get("voti", True):
        sections.add("voti")
    if prefs.get("compiti", True) or prefs.get("argomenti", True):
        sections.add("argomenti")
    if prefs.get("agenda", True):
        sections.add("agenda")
    if prefs.get("notizie", True):
        sections.add("notizie")
    if prefs.get("assenze", True):
        sections.add("assenze")
    if prefs.get("note", True):
        sections.add("note")
    return sections


def run_push_updates_check(
    users_override: list[tuple[str, str]] | None = None,
    force: bool = False,
    respect_quiet_hours: bool = True,
    min_sync_interval: int | None = None,
) -> dict:
    """
    Motore condiviso di controllo aggiornamenti e invio notifiche push OneSignal.
    Usato sia da /api/cron/check-updates sia dallo script CLI cron_worker.py (GitHub Actions).
    """
    if respect_quiet_hours and not force and not users_override:
        quiet, reason = is_cron_quiet_hours()
        if quiet:
            return {
                "success": True,
                "skipped": "quiet_hours",
                "reason": reason,
                "checked": 0,
                "skipped_users": 0,
                "notifications_sent": 0,
                "notified_items": [],
                "errors": [],
            }

    now_ts = time.time()
    effective_min_interval = (
        int(os.environ.get("CRON_MIN_INTERVAL_SECONDS", "1500"))
        if min_sync_interval is None
        else int(min_sync_interval)
    )

    prefs_map: dict[str, dict] = {}
    bans_map: dict[str, dict] = {}
    sync_ts_map: dict[str, float] = {}
    skipped_users = 0

    if users_override:
        users_to_check = list(users_override)
        if is_firebase_enabled():
            prefs_map = fs_get_all_notify_prefs_map()
            bans_map = fs_list_bans()
    else:
        users_to_check = []
        seen_u = set()
        raw_subscribers = fs_list_subscribers()
        if is_firebase_enabled():
            prefs_map = fs_get_all_notify_prefs_map()
            bans_map = fs_list_bans()
            if not force and effective_min_interval > 0:
                sync_ts_map = fs_get_student_sync_timestamps()
        else:
            try:
                with get_db() as conn:
                    rows = conn.execute("SELECT username, password FROM push_subscribers").fetchall()
                    for r in rows:
                        if r["username"] and r["password"]:
                            raw_subscribers.append((r["username"], r["password"]))
            except Exception as e:
                app.logger.error(f"[CRON] Errore recupero push_subscribers: {e}")

        for u_sub, p_sub in raw_subscribers:
            if not u_sub or not p_sub or u_sub in seen_u:
                continue
            seen_u.add(u_sub)
            u_hash = hashlib.sha256(u_sub.encode()).hexdigest()[:20]

            if not is_admin_owner_hash(u_hash) and u_hash in bans_map:
                skipped_users += 1
                continue

            raw_p = prefs_map.get(u_hash)
            if raw_p is None and not is_firebase_enabled():
                raw_p = get_user_notify_prefs(u_hash)
            if not is_push_enabled_for_prefs(raw_p):
                skipped_users += 1
                continue

            if not force and effective_min_interval > 0:
                last_u_sync = sync_ts_map.get(u_hash, 0.0)
                if last_u_sync > 0 and (now_ts - last_u_sync) < effective_min_interval:
                    skipped_users += 1
                    continue

            users_to_check.append((u_sub, p_sub))

    if not users_to_check:
        return {
            "success": True,
            "message": "Nessun utente attivo da verificare",
            "checked": 0,
            "skipped_users": skipped_users,
            "notifications_sent": 0,
            "notified_items": [],
            "errors": [],
        }

    checked_count = 0
    notifications_count = 0
    notified_items = []
    errors = []

    for username, password in users_to_check:
        user_hash = hashlib.sha256(username.encode()).hexdigest()[:20]
        if not is_admin_owner_hash(user_hash) and (user_hash in bans_map or fs_get_active_ban(user_hash)):
            skipped_users += 1
            continue

        user_prefs = dict(DEFAULT_NOTIFY_PREFS)
        if user_hash in prefs_map and isinstance(prefs_map[user_hash], dict):
            user_prefs.update(prefs_map[user_hash])
        else:
            user_prefs = get_user_notify_prefs(user_hash)

        needed_sections = _needed_mastercom_sections_for_prefs(user_prefs)
        if not needed_sections and not users_override:
            skipped_users += 1
            continue

        try:
            api = MastercomAPI(username, password)
            # Evita di scaricare 300 KB di foto da S3 a ogni giro del cron
            if not api.login(fetch_photo=False):
                app.logger.warning(f"[CRON] Login fallito su Mastercom per {username} ({user_hash})")
                errors.append(f"Login fallito per {username}")
                continue

            old_data, _ = get_cached_user_data(user_hash)

            # Se è il primissimo snapshot assoluto dell'utente, eseguiamo un fetch completo di seed
            # altrimenti scarichiamo SOLO le sezioni attive per le notifiche (saltando orario, corsi, badge)
            sections_to_fetch = None if not old_data else (needed_sections or {"voti", "argomenti", "agenda", "notizie", "assenze", "note"})
            fresh_data = fetch_data_sequential(api, categories=sections_to_fetch)
            now = time.time()
            fresh_data["timestamp"] = now
            fresh_data["last_sync"] = now
            checked_count += 1

            # Set di chiavi già notificate o viste in precedenza (incluse in _sent_keys nello snapshot)
            old_sent_keys = set(old_data.get("_sent_keys", [])) if (old_data and isinstance(old_data, dict)) else set()
            if not is_firebase_enabled():
                try:
                    with get_db() as conn:
                        rows = conn.execute("SELECT item_key FROM sent_notifications WHERE user_hash = ?", (user_hash,)).fetchall()
                        for r in rows:
                            old_sent_keys.add(r[0])
                except Exception:
                    pass

            current_sent_keys = set(old_sent_keys)

            # Se old_data non esiste (primo snapshot dello studente), memorizziamo senza spammare
            if not old_data:
                for cat in ("voti", "argomenti", "agenda", "notizie", "assenze", "note"):
                    for itm in (fresh_data.get(cat) or []):
                        if isinstance(itm, dict):
                            c_type = get_item_category(cat, itm)
                            k = build_item_key(user_hash, c_type, itm)
                            if k:
                                current_sent_keys.add(k)
                                mark_notification_sent(user_hash, build_item_uuid(k), c_type, k, "Historical seed")
                reconciled_seed = merge_student_data(None, fresh_data)
                reconciled_seed["_sent_keys"] = sorted(current_sent_keys)
                save_user_data(user_hash, reconciled_seed, prev_data=None)
                GLOBAL_CACHE[username] = reconciled_seed
                continue

            def _allow_cat(pref_key: str) -> bool:
                return bool(user_prefs.get("all", True) and user_prefs.get(pref_key, True))

            # 1. Diffing Voti
            old_voti = old_data.get("voti") or []
            old_voti_set = {
                (
                    v.get("materia", ""),
                    v.get("data", ""),
                    str(v.get("voto", "")),
                    v.get("descrizione", "")
                )
                for v in old_voti if isinstance(v, dict)
            }

            for v in (fresh_data.get("voti") or []):
                if not isinstance(v, dict):
                    continue
                v_key = (
                    v.get("materia", ""),
                    v.get("data", ""),
                    str(v.get("voto", "")),
                    v.get("descrizione", "")
                )
                item_key = build_item_key(user_hash, "voto", v)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if is_item_too_old(v.get("data", "")):
                    mark_notification_sent(user_hash, item_uuid, "voto", item_key, "Archived old vote")
                    current_sent_keys.add(item_key)
                    continue
                if v_key in old_voti_set:
                    mark_notification_sent(user_hash, item_uuid, "voto", item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                materia = safe_str(v.get("materia"), "Materia")
                voto_val = safe_str(v.get("voto"))
                desc = safe_str(v.get("descrizione"))
                title = f"Nuovo Voto - {materia}"
                message = f"Hai ricevuto {voto_val} in {materia}" + (f" ({desc})" if desc else "")

                allow_voti = _allow_cat("voti")
                if allow_voti:
                    send_push_notification(
                        user_hash,
                        title,
                        message,
                        data_payload={"view": "voti", "materia": materia},
                        idempotency_key=item_uuid,
                        collapse_id=f"{user_hash}_voto"
                    )
                    notifications_count += 1

                mark_notification_sent(user_hash, item_uuid, "voto", item_key, title)
                current_sent_keys.add(item_key)
                notified_items.append({
                    "type": "voto",
                    "user_hash": user_hash,
                    "materia": materia,
                    "voto": voto_val,
                    "sent": allow_voti
                })

            # 2. Diffing Compiti & Argomenti
            old_argomenti = old_data.get("argomenti") or []
            old_argomenti_set = {
                (
                    a.get("materia", ""),
                    a.get("data", ""),
                    a.get("contenuto", ""),
                    a.get("tipo", "")
                )
                for a in old_argomenti if isinstance(a, dict)
            }

            for a in (fresh_data.get("argomenti") or []):
                if not isinstance(a, dict):
                    continue
                tipo_arg = a.get("tipo", "argomento")
                a_key = (
                    a.get("materia", ""),
                    a.get("data", ""),
                    a.get("contenuto", ""),
                    tipo_arg
                )
                category_name = "compito" if tipo_arg == "assegnazione" else "argomento"
                item_key = build_item_key(user_hash, category_name, a)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if is_item_too_old(a.get("data", "")):
                    mark_notification_sent(user_hash, item_uuid, category_name, item_key, "Archived old assignment")
                    current_sent_keys.add(item_key)
                    continue
                if a_key in old_argomenti_set:
                    mark_notification_sent(user_hash, item_uuid, category_name, item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                materia = safe_str(a.get("materia"), "Materia")
                data_str = safe_str(a.get("data"))
                contenuto = safe_str(a.get("contenuto"))
                docente = safe_str(a.get("docente"))

                if tipo_arg == "assegnazione":
                    title = f"Nuovo Compito: {materia}"
                    message = f"Per il {data_str}: {contenuto}" if data_str else f"Compito: {contenuto}"
                    item_type = "compito"
                    should_send = _allow_cat("compiti")
                else:
                    title = f"Nuovo Argomento: {materia}"
                    doc_txt = f" - Prof. {docente}" if docente else ""
                    message = f"({data_str}): {contenuto}{doc_txt}" if data_str else f"{contenuto}{doc_txt}"
                    item_type = "argomento"
                    should_send = _allow_cat("argomenti")

                if should_send:
                    send_push_notification(
                        user_hash,
                        title,
                        message,
                        data_payload={"view": "compiti", "materia": materia},
                        idempotency_key=item_uuid,
                        collapse_id=f"{user_hash}_{item_type}"
                    )
                    notifications_count += 1

                mark_notification_sent(user_hash, item_uuid, item_type, item_key, title)
                current_sent_keys.add(item_key)
                notified_items.append({
                    "type": item_type,
                    "user_hash": user_hash,
                    "materia": materia,
                    "data": data_str,
                    "sent": should_send
                })

            # 3. Diffing Agenda
            old_agenda = old_data.get("agenda") or []
            old_agenda_set = {
                (
                    ag.get("data", ""),
                    ag.get("titolo", ""),
                    ag.get("tipo", ""),
                    ag.get("docente", "")
                )
                for ag in old_agenda if isinstance(ag, dict)
            }

            for ag in (fresh_data.get("agenda") or []):
                if not isinstance(ag, dict):
                    continue
                ag_key = (
                    ag.get("data", ""),
                    ag.get("titolo", ""),
                    ag.get("tipo", ""),
                    ag.get("docente", "")
                )
                item_key = build_item_key(user_hash, "agenda", ag)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if is_item_too_old(ag.get("data", "")):
                    mark_notification_sent(user_hash, item_uuid, "agenda", item_key, "Archived old agenda")
                    current_sent_keys.add(item_key)
                    continue
                if ag_key in old_agenda_set:
                    mark_notification_sent(user_hash, item_uuid, "agenda", item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                data_ag = safe_str(ag.get("data"))
                titolo_ag = safe_str(ag.get("titolo"), "Nuovo Evento")
                orario_ag = safe_str(ag.get("orario"))
                docente_ag = safe_str(ag.get("docente"))

                title = f"Agenda: {titolo_ag}"
                dettagli = []
                if data_ag:
                    dettagli.append(f"Data: {data_ag}")
                if orario_ag:
                    dettagli.append(f"Ore {orario_ag}")
                if docente_ag:
                    dettagli.append(f"Prof. {docente_ag}")
                message = " | ".join(dettagli) if dettagli else titolo_ag

                allow_agenda = _allow_cat("agenda")
                if allow_agenda:
                    send_push_notification(
                        user_hash,
                        title,
                        message,
                        data_payload={"view": "agenda", "data": data_ag},
                        idempotency_key=item_uuid,
                        collapse_id=f"{user_hash}_agenda"
                    )
                    notifications_count += 1

                mark_notification_sent(user_hash, item_uuid, "agenda", item_key, title)
                current_sent_keys.add(item_key)
                notified_items.append({
                    "type": "agenda",
                    "user_hash": user_hash,
                    "titolo": titolo_ag,
                    "data": data_ag,
                    "sent": allow_agenda
                })

            # 4. Diffing Notizie & Comunicazioni
            old_notizie = old_data.get("notizie") or []
            old_notizie_set = {
                (
                    n.get("id_tread") or n.get("oggetto", ""),
                    n.get("mittente", ""),
                    n.get("data", "")
                )
                for n in old_notizie if isinstance(n, dict)
            }

            for n in (fresh_data.get("notizie") or []):
                if not isinstance(n, dict):
                    continue
                n_key = (
                    n.get("id_tread") or n.get("oggetto", ""),
                    n.get("mittente", ""),
                    n.get("data", "")
                )
                item_key = build_item_key(user_hash, "notizia", n)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if is_item_too_old(n.get("data", "")):
                    mark_notification_sent(user_hash, item_uuid, "notizia", item_key, "Archived old notice")
                    current_sent_keys.add(item_key)
                    continue
                if n_key in old_notizie_set:
                    mark_notification_sent(user_hash, item_uuid, "notizia", item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                mittente = safe_str(n.get("mittente"), "Scuola")
                oggetto = safe_str(n.get("oggetto"), "Nuova Comunicazione")
                data_notizia = safe_str(n.get("data"))

                title = f"Comunicazione: {mittente}"
                message = f"{oggetto}" + (f" ({data_notizia})" if data_notizia else "")

                allow_notizie = _allow_cat("notizie")
                if allow_notizie:
                    send_push_notification(
                        user_hash,
                        title,
                        message,
                        data_payload={"view": "notizie", "id_tread": n.get("id_tread", "")},
                        idempotency_key=item_uuid,
                        collapse_id=f"{user_hash}_notizia"
                    )
                    notifications_count += 1

                mark_notification_sent(user_hash, item_uuid, "notizia", item_key, title)
                current_sent_keys.add(item_key)
                notified_items.append({
                    "type": "notizia",
                    "user_hash": user_hash,
                    "mittente": mittente,
                    "oggetto": oggetto,
                    "sent": allow_notizie
                })

            # 5. Diffing Assenze & Ritardi
            old_assenze = old_data.get("assenze") or []
            old_assenze_set = {
                (
                    ass.get("data", ""),
                    ass.get("tipo", ""),
                    ass.get("descrizione", "")
                )
                for ass in old_assenze if isinstance(ass, dict)
            }

            for ass in (fresh_data.get("assenze") or []):
                if not isinstance(ass, dict):
                    continue
                ass_key = (
                    ass.get("data", ""),
                    ass.get("tipo", ""),
                    ass.get("descrizione", "")
                )
                item_key = build_item_key(user_hash, "assenza", ass)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if is_item_too_old(ass.get("data", "")):
                    mark_notification_sent(user_hash, item_uuid, "assenza", item_key, "Archived old absence")
                    current_sent_keys.add(item_key)
                    continue
                if ass_key in old_assenze_set:
                    mark_notification_sent(user_hash, item_uuid, "assenza", item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                tipo_ass = safe_str(ass.get("tipo"), "Assenza")
                data_ass = safe_str(ass.get("data"))
                desc_ass = safe_str(ass.get("descrizione"))
                giustificata = ass.get("giustificata", False)

                title = f"Registro: {tipo_ass}"
                giust_txt = " • Giustificata" if giustificata else " • Da giustificare"
                dett_txt = f" ({desc_ass})" if desc_ass else ""
                message = f"Registrata {tipo_ass} il {data_ass}{dett_txt}{giust_txt}"

                allow_assenze = _allow_cat("assenze")
                if allow_assenze:
                    send_push_notification(
                        user_hash,
                        title,
                        message,
                        data_payload={"view": "assenze"},
                        idempotency_key=item_uuid,
                        collapse_id=f"{user_hash}_assenza"
                    )
                    notifications_count += 1

                mark_notification_sent(user_hash, item_uuid, "assenza", item_key, title)
                current_sent_keys.add(item_key)
                notified_items.append({
                    "type": "assenza",
                    "user_hash": user_hash,
                    "tipo": tipo_ass,
                    "data": data_ass,
                    "sent": allow_assenze
                })

            # 6. Diffing Note Disciplinari
            old_note = old_data.get("note") or []
            old_note_set = {
                safe_str(nt.get("contenuto"))
                for nt in old_note if isinstance(nt, dict)
            }

            for nt in (fresh_data.get("note") or []):
                if not isinstance(nt, dict):
                    continue
                testo_nota = safe_str(nt.get("contenuto"))
                item_key = build_item_key(user_hash, "nota", nt)
                item_uuid = build_item_uuid(item_key)

                if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                    continue
                if testo_nota in old_note_set:
                    mark_notification_sent(user_hash, item_uuid, "nota", item_key, "Already in old snapshot")
                    current_sent_keys.add(item_key)
                    continue

                if testo_nota:
                    title = "Nuova Nota Disciplinare"
                    message = testo_nota[:120] + ("..." if len(testo_nota) > 120 else "")

                    allow_note = _allow_cat("note")
                    if allow_note:
                        send_push_notification(
                            user_hash,
                            title,
                            message,
                            data_payload={"view": "note"},
                            idempotency_key=item_uuid,
                            collapse_id=f"{user_hash}_nota"
                        )
                        notifications_count += 1

                    mark_notification_sent(user_hash, item_uuid, "nota", item_key, title)
                    current_sent_keys.add(item_key)
                    notified_items.append({
                        "type": "nota",
                        "user_hash": user_hash,
                        "testo": testo_nota,
                        "sent": allow_note
                    })

            # Aggiornamento cache e database con il nuovo snapshot autorevole e la lista _sent_keys
            # (scrive su Firestore SOLO se i contenuti reali o _sent_keys sono effettivamente cambiati)
            reconciled_cron = merge_student_data(old_data, fresh_data)
            reconciled_cron["_sent_keys"] = sorted(current_sent_keys)
            save_user_data(user_hash, reconciled_cron, prev_data=old_data)
            GLOBAL_CACHE[username] = reconciled_cron

        except Exception as ex:
            app.logger.error(f"[CRON] Eccezione controllo aggiornamenti per {username}: {ex}")
            errors.append(f"Errore per {username}: {str(ex)}")

    return {
        "success": True,
        "checked": checked_count,
        "skipped_users": skipped_users,
        "notifications_sent": notifications_count,
        "notified_items": notified_items,
        "errors": errors,
    }


@app.route("/api/cron/check-updates", methods=["GET", "POST"])
def cron_check_updates():
    """
    Endpoint di Diffing e Polling per notifiche push automatiche in background.
    Compatibile con webhook esterni (cron-job.org, GitHub Actions, Vercel).
    """
    try:
        cron_secret = os.environ.get("CRON_SECRET_KEY", os.environ.get("CRON_SECRET", ""))
        if cron_secret:
            auth_header = request.headers.get("Authorization", "")
            x_cron_key = request.headers.get("X-Cron-Key", "")
            query_key = request.args.get("key", "")
            bearer_match = (auth_header == f"Bearer {cron_secret}" or auth_header == cron_secret)
            if x_cron_key != cron_secret and not bearer_match and query_key != cron_secret:
                return jsonify({"error": "Unauthorized"}), 401

        req_json = request.get_json(silent=True) or {}
        force_flag = (
            str(request.args.get("force", "")).strip().lower() in ("1", "true", "yes")
            or bool(isinstance(req_json, dict) and req_json.get("force"))
        )

        users_override: list[tuple[str, str]] = []
        if isinstance(req_json, dict):
            if req_json.get("username") and req_json.get("password"):
                users_override.append((req_json["username"].strip(), req_json["password"]))
            elif req_json.get("users"):
                for u in req_json.get("users", []):
                    if isinstance(u, dict) and u.get("username") and u.get("password"):
                        users_override.append((u["username"].strip(), u["password"]))

        if not users_override:
            q_user = request.args.get("username", "").strip()
            q_pass = request.args.get("password", "")
            if q_user and q_pass:
                users_override.append((q_user, q_pass))

        result = run_push_updates_check(
            users_override=users_override or None,
            force=force_flag,
            respect_quiet_hours=not bool(users_override),
        )
        return jsonify(result)

    except Exception as global_ex:
        app.logger.error(f"[CRON GLOBAL ERROR] {global_ex}")
        return jsonify({"success": False, "error": str(global_ex)}), 500



@app.route("/api/corsi/toggle", methods=["POST"])
def toggle_corso():
    if 'user' not in session or 'password' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
        
    data = request.json
    id_corso = data.get("id_corso")
    action = data.get("action")
    
    api = MastercomAPI(session['user'], session['password'])
    if not api.login():
        return jsonify({"error": "Sessione scaduta"}), 401
        
    success = api.toggle_corso(id_corso, action)
    return jsonify({"success": success})

@app.route("/api/badge", methods=["GET"])
def get_badge_route():
    if 'user' not in session or 'password' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user = session['user']
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]

    cached_data, _ = get_cached_user_data(user_hash)
    if cached_data and cached_data.get("badge") and cached_data["badge"].get("codice"):
        return jsonify({
            "success": True,
            "badge": cached_data["badge"]
        })

    api = GLOBAL_API.get(user)
    if not api or not getattr(api, "data_session", None):
        api = MastercomAPI(user, session['password'])
        if not api.login():
            return jsonify({"error": "Sessione scaduta"}), 401
        GLOBAL_API[user] = api

    badge_data = api.get_badge()
    if cached_data:
        prev_snap = dict(cached_data)
        cached_data["badge"] = badge_data
        save_user_data(user_hash, cached_data, prev_data=prev_snap)
        GLOBAL_CACHE[user] = cached_data

    return jsonify({
        "success": True,
        "badge": badge_data
    })

@app.route("/api/logout", methods=["POST"])
def logout():
    user = session.get('user')
    if user:
        GLOBAL_CACHE.pop(user, None)
        GLOBAL_API.pop(user, None)
    session.clear()
    return jsonify({"success": True})

# Rate limit in-memory per prevenire brute-force sui codici sfida a 6 caratteri
_SHARE_RATE_LIMIT: dict[str, list[float]] = {}


def _check_share_rate_limit(bucket_key: str, max_hits: int = 18, window_sec: float = 60.0) -> bool:
    now = time.time()
    hits = [t for t in _SHARE_RATE_LIMIT.get(bucket_key, []) if (now - t) < window_sec]
    if len(hits) >= max_hits:
        _SHARE_RATE_LIMIT[bucket_key] = hits
        return False
    hits.append(now)
    _SHARE_RATE_LIMIT[bucket_key] = hits
    return True


def _parse_voto_server(raw_val) -> float | None:
    if raw_val is None:
        return None
    if isinstance(raw_val, (int, float)):
        v = float(raw_val)
        return v if 1.0 <= v <= 10.5 else None
    s = str(raw_val).strip().replace(",", ".")
    if not s:
        return None
    low = s.lower()
    named = {
        "ottimo": 9.5, "distinto": 8.5, "buono": 7.5,
        "discreto": 6.5, "sufficiente": 6.0, "insufficiente": 5.0, "gravemente insufficiente": 4.0,
    }
    if low in named:
        return named[low]
    if "½" in s:
        base = re.sub(r"[^0-9.]", "", s.replace("½", ""))
        return (float(base) + 0.5) if base else None
    if s.endswith("+"):
        base = re.sub(r"[^0-9.]", "", s[:-1])
        return (float(base) + 0.25) if base else None
    if s.endswith("-"):
        base = re.sub(r"[^0-9.]", "", s[:-1])
        return (float(base) - 0.25) if base else None
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return None
    v = float(m.group(0))
    return v if 1.0 <= v <= 10.5 else None


def _parse_date_it_server(raw_date) -> datetime | None:
    if not raw_date:
        return None
    s = str(raw_date).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10], fmt)
        except Exception:
            continue
    return None


def _in_school_period(dt: datetime | None, period: str) -> bool:
    if period not in ("q1", "q2") or dt is None:
        return True
    m = dt.month
    if period == "q1":
        return m >= 9 or m <= 1
    return 2 <= m <= 8


def compute_student_stats(cached: dict, period: str = "all", hide_assenze: bool = False) -> dict | None:
    if not cached or not isinstance(cached, dict):
        return None
    user_info = cached.get("utente") or {}
    name = str(user_info.get("name") or "Studente").strip() or "Studente"
    foto = user_info.get("foto") or (cached.get("badge") or {}).get("foto") or ""

    voti = cached.get("voti") or []
    assenze = cached.get("assenze") or []

    ritardi_count = 0
    assenze_count = 0
    for a in assenze:
        if not isinstance(a, dict):
            continue
        dt_a = _parse_date_it_server(a.get("data"))
        if not _in_school_period(dt_a, period):
            continue
        tipo = str(a.get("tipo", "")).upper()
        motivo = str(a.get("motivo", "") or a.get("descrizione", "")).lower()
        if "R" in tipo or "RITARD" in tipo or "INGRESSO" in tipo or "ritardo" in motivo:
            ritardi_count += 1
        elif "USCIT" in tipo:
            ritardi_count += 1
        else:
            assenze_count += 1

    materie_weighted: dict[str, list[tuple[float, float]]] = {}
    all_weighted: list[tuple[float, float]] = []
    raw_nums: list[float] = []
    recent_weighted: list[tuple[float, float]] = []
    distribuzione_voti = {"insufficienti": 0, "discreti": 0, "ottimi": 0}
    top_voto = {"valore": 0.0, "display": "—", "materia": "N/D"}

    now_dt = datetime.now()
    cutoff_30d = now_dt - timedelta(days=35)

    for v in voti:
        if not isinstance(v, dict) or v.get("peso_zero"):
            continue
        dt_v = _parse_date_it_server(v.get("data"))
        if not _in_school_period(dt_v, period):
            continue
        n = _parse_voto_server(v.get("voto"))
        if n is None:
            continue
        try:
            peso = float(v.get("peso")) if v.get("peso") is not None else 1.0
        except Exception:
            peso = 1.0
        if peso <= 0:
            continue

        mat = str(v.get("materia") or "Sconosciuta").strip() or "Sconosciuta"
        materie_weighted.setdefault(mat, []).append((n, peso))
        all_weighted.append((n, peso))
        raw_nums.append(n)

        if dt_v and dt_v >= cutoff_30d:
            recent_weighted.append((n, peso))

        if n > top_voto["valore"]:
            top_voto = {"valore": round(n, 2), "display": str(v.get("voto") or n), "materia": mat}

        if n < 6.0:
            distribuzione_voti["insufficienti"] += 1
        elif n < 8.0:
            distribuzione_voti["discreti"] += 1
        else:
            distribuzione_voti["ottimi"] += 1

    medie_materie = {}
    voti_per_materia = {}
    for mat, pairs in materie_weighted.items():
        sw = sum(val * w for val, w in pairs)
        tw = sum(w for _, w in pairs)
        if tw > 0:
            medie_materie[mat] = round(sw / tw, 2)
            voti_per_materia[mat] = len(pairs)

    sum_weighted = sum(val * w for val, w in all_weighted)
    sum_weights = sum(w for _, w in all_weighted)
    media_globale = round(sum_weighted / sum_weights, 2) if sum_weights > 0 else 0.0

    rec_sw = sum(val * w for val, w in recent_weighted)
    rec_tw = sum(w for _, w in recent_weighted)
    media_recente = round(rec_sw / rec_tw, 2) if rec_tw > 0 else media_globale

    # Indice di costanza (0-100%): basato sulla deviazione standard dei voti
    costanza_pct = 100
    if len(raw_nums) >= 2:
        mean_raw = sum(raw_nums) / len(raw_nums)
        variance = sum((x - mean_raw) ** 2 for x in raw_nums) / len(raw_nums)
        std_dev = math.sqrt(variance)
        costanza_pct = int(max(35, min(99, round(100 - std_dev * 22))))

    materie_sufficienti = sum(1 for m_val in medie_materie.values() if m_val >= 6.0)
    totale_materie = len(medie_materie)

    miglior_materia = {"materia": "N/D", "media": 0.0}
    peggior_materia = {"materia": "N/D", "media": 0.0}
    if medie_materie:
        best_mat = max(medie_materie.items(), key=lambda x: x[1])
        worst_mat = min(medie_materie.items(), key=lambda x: x[1])
        miglior_materia = {"materia": best_mat[0], "media": best_mat[1]}
        peggior_materia = {"materia": worst_mat[0], "media": worst_mat[1]}

    return {
        "name": name,
        "foto": foto,
        "media_globale": media_globale,
        "media_recente": media_recente,
        "medie_materie": medie_materie,
        "voti_per_materia": voti_per_materia,
        "voti_count": len(raw_nums),
        "assenze_hidden": bool(hide_assenze),
        "assenze_count": None if hide_assenze else assenze_count,
        "ritardi_count": None if hide_assenze else ritardi_count,
        "distribuzione_voti": distribuzione_voti,
        "miglior_materia": miglior_materia,
        "peggior_materia": peggior_materia,
        "top_voto": top_voto,
        "costanza_pct": costanza_pct,
        "materie_sufficienti": materie_sufficienti,
        "totale_materie": totale_materie,
        "_sum_weighted": round(sum_weighted, 4),
        "_sum_weights": round(sum_weights, 4),
    }


def _strip_internal_stats(stats_obj: dict) -> dict:
    if not isinstance(stats_obj, dict):
        return {}
    return {
        k: v for k, v in stats_obj.items()
        if not k.startswith("_") and k not in ("username", "user_hash")
    }


def _ensure_authenticated_student_snapshot() -> tuple[str | None, str | None, dict | None]:
    """Recupera in modo sicuro lo snapshot reale dello studente autenticato dalla sessione/Firebase."""
    user = session.get("user")
    if not user:
        return None, None, None
    u_hash = hash_user(user)
    cached, _ = get_user_cached_or_db_data(user)
    if not cached and session.get("password"):
        try:
            api = MastercomAPI(user, session["password"])
            if api.login():
                fresh = fetch_data_sequential(api)
                merged = merge_student_data(None, fresh)
                now = time.time()
                merged["timestamp"] = now
                merged["last_sync"] = now
                save_user_data(u_hash, merged, prev_data=None)
                GLOBAL_CACHE[user] = merged
                cached = merged
        except Exception as exc:
            app.logger.warning(f"Sync fallback in share module fallito: {exc}")
    return user, u_hash, cached


@app.route('/api/share/me', methods=['GET'])
def get_my_share_status():
    user = session.get('user')
    if not user:
        return jsonify({"success": False, "error": "Autenticazione richiesta"}), 401
    u_hash = hash_user(user)

    profile = fs_get_user_share_profile(u_hash)
    if profile is not None:
        return jsonify({
            "success": True,
            "active_code": profile.get("active_code"),
            "expires_at": profile.get("expires_at"),
            "hide_assenze": bool(profile.get("hide_assenze", False)),
            "battle_history": profile.get("battle_history") or [],
            "firebase_backed": True,
        })

    # Fallback SQLite locale per sviluppo offline senza credenziali Firebase
    active_code = None
    try:
        with get_db() as conn:
            row = conn.execute("SELECT code FROM share_codes WHERE user_hash = ?", (u_hash,)).fetchone()
            if row:
                active_code = row[0]
    except Exception:
        pass
    return jsonify({
        "success": True,
        "active_code": active_code,
        "expires_at": None,
        "hide_assenze": False,
        "battle_history": [],
        "firebase_backed": is_firebase_enabled(),
    })


@app.route('/api/share/generate', methods=['POST'])
def generate_share_code():
    user, u_hash, cached = _ensure_authenticated_student_snapshot()
    if not user or not u_hash:
        return jsonify({"success": False, "error": "Devi aver effettuato l'accesso per generare un codice sfida."}), 401

    if not _check_share_rate_limit(f"gen:{u_hash}", max_hits=10, window_sec=60.0):
        return jsonify({"success": False, "error": "Troppi codici generati di recente. Attendi qualche secondo."}), 429

    if not cached:
        return jsonify({"success": False, "error": "Dati del registro non ancora sincronizzati. Aggiorna prima la pagina."}), 400

    req_data = request.get_json(silent=True) or {}
    hide_assenze = bool(req_data.get("hide_assenze", False))
    try:
        ttl_hours = int(req_data.get("ttl_hours", 168))
    except Exception:
        ttl_hours = 168
    if ttl_hours not in (0, 24, 168, 720):
        ttl_hours = 168
    expires_at = (time.time() + ttl_hours * 3600) if ttl_hours > 0 else None

    stats_all = compute_student_stats(cached, period="all", hide_assenze=hide_assenze)
    if not stats_all:
        return jsonify({"success": False, "error": "Errore nel calcolo delle statistiche dal registro."}), 400

    # Pre-calcola anche Q1 e Q2 come snapshot di emergenza (senza PII!)
    stored_bundle = _strip_internal_stats(stats_all)
    stored_bundle["by_period"] = {
        "all": _strip_internal_stats(stats_all),
        "q1": _strip_internal_stats(compute_student_stats(cached, period="q1", hide_assenze=hide_assenze) or {}),
        "q2": _strip_internal_stats(compute_student_stats(cached, period="q2", hide_assenze=hide_assenze) or {}),
    }

    # CSPRNG crittografico con verifica collisione su Firestore
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    new_code = ''.join(secrets.choice(alphabet) for _ in range(6))
    for _ in range(5):
        existing = fs_get_share_code_doc(new_code)
        if not existing or existing.get("user_hash") == u_hash:
            break
        new_code = ''.join(secrets.choice(alphabet) for _ in range(6))

    saved_fb = fs_save_share_code(
        new_code,
        u_hash,
        stored_bundle,
        expires_at=expires_at,
        hide_assenze=hide_assenze,
    )

    if not saved_fb and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("DELETE FROM share_codes WHERE user_hash = ?", (u_hash,))
                conn.execute(
                    "INSERT INTO share_codes (code, user_hash, data_json, created_at) VALUES (?, ?, ?, ?)",
                    (new_code, u_hash, json.dumps({
                        "user_hash": u_hash,
                        "hide_assenze": hide_assenze,
                        "expires_at": expires_at,
                        "stats": stored_bundle,
                    }, ensure_ascii=False), time.time())
                )
                conn.commit()
        except Exception as e:
            app.logger.error(f"Errore salvataggio fallback share_code: {e}")

    SHARE_DB[new_code] = {
        "user_hash": u_hash,
        "hide_assenze": hide_assenze,
        "expires_at": expires_at,
        "stats": stored_bundle,
    }

    return jsonify({
        "success": True,
        "code": new_code,
        "expires_at": expires_at,
        "hide_assenze": hide_assenze,
    })


@app.route('/api/share/revoke', methods=['POST'])
def revoke_share_code():
    user = session.get('user')
    if not user:
        return jsonify({"success": False, "error": "Non autorizzato"}), 401
    u_hash = hash_user(user)
    old_code = fs_revoke_share_code(u_hash)
    if old_code:
        SHARE_DB.pop(old_code, None)
    if not is_firebase_enabled():
        try:
            with get_db() as conn:
                rows = conn.execute("SELECT code FROM share_codes WHERE user_hash = ?", (u_hash,)).fetchall()
                for r in rows:
                    SHARE_DB.pop(r[0], None)
                conn.execute("DELETE FROM share_codes WHERE user_hash = ?", (u_hash,))
                conn.commit()
        except Exception:
            pass
    return jsonify({"success": True})


@app.route('/api/share/settings', methods=['POST'])
def update_share_settings():
    user = session.get('user')
    if not user:
        return jsonify({"success": False, "error": "Non autorizzato"}), 401
    u_hash = hash_user(user)
    req_data = request.get_json(silent=True) or {}
    hide_assenze = bool(req_data.get("hide_assenze", False))
    fs_update_share_privacy(u_hash, hide_assenze)
    for doc in SHARE_DB.values():
        if isinstance(doc, dict) and doc.get("user_hash") == u_hash:
            doc["hide_assenze"] = hide_assenze
    return jsonify({"success": True, "hide_assenze": hide_assenze})


@app.route('/api/share/history', methods=['DELETE'])
def clear_share_history():
    user = session.get('user')
    if not user:
        return jsonify({"success": False, "error": "Non autorizzato"}), 401
    u_hash = hash_user(user)
    fs_clear_battle_history(u_hash)
    return jsonify({"success": True, "battle_history": []})


def _resolve_share_doc(code: str) -> dict | None:
    doc = fs_get_share_code_doc(code)
    if doc:
        return doc

    mem = SHARE_DB.get(code)
    if isinstance(mem, dict):
        exp = mem.get("expires_at")
        if exp and time.time() > float(exp):
            SHARE_DB.pop(code, None)
            return None
        if "stats" in mem:
            return mem
        return {"code": code, "user_hash": "", "hide_assenze": False, "stats": mem}

    try:
        with get_db() as conn:
            row = conn.execute("SELECT user_hash, data_json FROM share_codes WHERE code = ?", (code,)).fetchone()
            if row:
                parsed = json.loads(row[1])
                if isinstance(parsed, dict) and "stats" in parsed:
                    exp = parsed.get("expires_at")
                    if exp and time.time() > float(exp):
                        return None
                    return {
                        "code": code,
                        "user_hash": parsed.get("user_hash") or row[0],
                        "hide_assenze": bool(parsed.get("hide_assenze", False)),
                        "expires_at": exp,
                        "stats": parsed["stats"],
                    }
                return {"code": code, "user_hash": row[0], "hide_assenze": False, "stats": parsed}
    except Exception as exc:
        app.logger.warning(f"Errore fallback SQLite share_code: {exc}")
    return None


def _compute_sorpasso_info(my_stats: dict, friend_stats: dict, friend_name: str) -> dict:
    sw = float(my_stats.get("_sum_weighted") or 0.0)
    tw = float(my_stats.get("_sum_weights") or 0.0)
    my_avg = float(my_stats.get("media_globale") or 0.0)
    fr_avg = float(friend_stats.get("media_globale") or 0.0)

    if tw <= 0 or friend_stats.get("voti_count", 0) == 0:
        return {"stato": "neutro", "messaggio": "Servono voti registrati in entrambi i profili per calcolare il sorpasso."}

    if my_avg < fr_avg:
        target = fr_avg + 0.01
        for k in range(1, 6):
            needed_each = (target * (tw + k) - sw) / k
            if needed_each <= 10.0:
                voto_cons = max(6.0, round(math.ceil(needed_each * 4) / 4, 2))
                if k == 1:
                    msg = f"Ti basta un {voto_cons:.2f} al prossimo voto per superare {friend_name}!"
                else:
                    msg = f"Ti servono {k} voti da almeno {voto_cons:.2f} per sorpassare {friend_name}."
                return {"stato": "inseguimento", "voti_necessari": k, "voto_target": voto_cons, "messaggio": msg}
        return {
            "stato": "inseguimento_lungo",
            "messaggio": f"Distacco ampio: punta a una serie di voti ≥ 8.50 per riavvicinarti a {friend_name}.",
        }

    if my_avg > fr_avg:
        min_safe = fr_avg * (tw + 1) - sw
        if min_safe < 2.0:
            return {
                "stato": "difesa_solida",
                "messaggio": f"Vantaggio blindato: resteresti davanti a {friend_name} anche con un voto basso alla prossima verifica!",
            }
        safe_floor = min(10.0, round(math.ceil(min_safe * 4) / 4, 2))
        return {
            "stato": "difesa",
            "voto_minimo_difesa": safe_floor,
            "messaggio": f"Margine di vantaggio: mantieni il 1° posto prendendo almeno {safe_floor:.2f} al prossimo voto.",
        }

    return {"stato": "pareggio", "messaggio": f"Siete al centesimo! Qualsiasi voto sopra {my_avg:.2f} ti porta in testa."}


@app.route('/api/share/compare/<code>', methods=['GET', 'POST'])
def compare_share_code(code):
    user, my_hash, my_cached = _ensure_authenticated_student_snapshot()
    if not user or not my_hash:
        return jsonify({"success": False, "error": "Effettua l'accesso per avviare una sfida."}), 401

    if not _check_share_rate_limit(f"cmp:{my_hash}", max_hits=20, window_sec=60.0):
        return jsonify({"success": False, "error": "Troppi tentativi ravvicinati. Attendi qualche secondo."}), 429

    clean_code = re.sub(r"[^A-Z0-9]", "", (code or "").strip().upper())
    if len(clean_code) < 4 or len(clean_code) > 8:
        return jsonify({"success": False, "error": "Formato codice non valido (inserisci il codice a 6 caratteri)."}), 400

    req_data = request.get_json(silent=True) or {}
    period = str(req_data.get("period") or request.args.get("period") or "all").lower()
    if period not in ("all", "q1", "q2"):
        period = "all"

    share_doc = _resolve_share_doc(clean_code)
    if not share_doc:
        return jsonify({"success": False, "error": "Codice sfida inesistente, revocato o scaduto."}), 404

    if not my_cached:
        return jsonify({"success": False, "error": "Dati personali non disponibili. Sincronizza prima il registro."}), 400

    owner_hash = str(share_doc.get("user_hash") or "")
    friend_hide_assenze = bool(share_doc.get("hide_assenze", False))
    is_self = bool(owner_hash and owner_hash == my_hash)

    # Carica sempre i dati più aggiornati dell'avversario direttamente da Firebase student_cache!
    friend_stats = None
    live_synced = False
    if owner_hash:
        friend_cached, _ = get_cached_user_data(owner_hash)
        if friend_cached:
            friend_stats = compute_student_stats(friend_cached, period=period, hide_assenze=friend_hide_assenze)
            live_synced = True

    if not friend_stats:
        bundle = share_doc.get("stats") or {}
        by_p = bundle.get("by_period") if isinstance(bundle, dict) else None
        if isinstance(by_p, dict) and isinstance(by_p.get(period), dict) and by_p[period].get("name"):
            friend_stats = dict(by_p[period])
        elif isinstance(bundle, dict):
            friend_stats = dict(bundle)
        if friend_stats and friend_hide_assenze:
            friend_stats["assenze_hidden"] = True
            friend_stats["assenze_count"] = None
            friend_stats["ritardi_count"] = None

    my_stats_raw = compute_student_stats(my_cached, period=period, hide_assenze=False)
    if not my_stats_raw or not friend_stats:
        return jsonify({"success": False, "error": "Impossibile elaborare le statistiche del confronto."}), 400

    my_m = my_stats_raw.get("medie_materie") or {}
    fr_m = friend_stats.get("medie_materie") or {}
    my_cnt_map = my_stats_raw.get("voti_per_materia") or {}
    fr_cnt_map = friend_stats.get("voti_per_materia") or {}
    all_subjects = sorted(set(list(my_m.keys()) + list(fr_m.keys())))

    materie_confronto = []
    max_pos_delta = -999.0
    min_neg_delta = 999.0
    materia_dominante = None
    materia_critica = None
    vinte = 0
    perse = 0
    pareggiate = 0

    for sub in all_subjects:
        val_io = my_m.get(sub)
        val_amico = fr_m.get(sub)
        delta = None
        vincitore = "solo_uno"

        if val_io is not None and val_amico is not None:
            delta = round(val_io - val_amico, 2)
            if delta > 0:
                vincitore = "io"
                vinte += 1
                if delta > max_pos_delta:
                    max_pos_delta = delta
                    materia_dominante = {
                        "materia": sub,
                        "delta": delta,
                        "mia_media": val_io,
                        "amico_media": val_amico,
                    }
            elif delta < 0:
                vincitore = "amico"
                perse += 1
                if delta < min_neg_delta:
                    min_neg_delta = delta
                    materia_critica = {
                        "materia": sub,
                        "delta": delta,
                        "mia_media": val_io,
                        "amico_media": val_amico,
                    }
            else:
                vincitore = "pari"
                pareggiate += 1

        materie_confronto.append({
            "materia": sub,
            "mia_media": val_io,
            "amico_media": val_amico,
            "mio_voti": my_cnt_map.get(sub, 0),
            "amico_voti": fr_cnt_map.get(sub, 0),
            "delta": delta,
            "vincitore": vincitore,
        })

    delta_globale = round(float(my_stats_raw["media_globale"]) - float(friend_stats.get("media_globale") or 0.0), 2)
    friend_name = friend_stats.get("name", "Amico")
    if delta_globale > 0:
        verdetto = {
            "tipo": "vantaggio",
            "delta": delta_globale,
            "testo": f"In Vantaggio di +{delta_globale:.2f}",
            "descrizione": f"La tua media ({my_stats_raw['media_globale']:.2f}) supera quella di {friend_name} ({friend_stats.get('media_globale', 0.0):.2f})!",
        }
    elif delta_globale < 0:
        verdetto = {
            "tipo": "svantaggio",
            "delta": delta_globale,
            "testo": f"In Svantaggio di {delta_globale:.2f}",
            "descrizione": f"{friend_name} conduce ({friend_stats.get('media_globale', 0.0):.2f} vs {my_stats_raw['media_globale']:.2f}). Guarda sotto cosa ti serve per il sorpasso!",
        }
    else:
        verdetto = {
            "tipo": "pareggio",
            "delta": 0.0,
            "testo": "Pareggio Perfetto",
            "descrizione": f"Media identica ({my_stats_raw['media_globale']:.2f})! Siete allineati al centesimo.",
        }

    my_top = my_stats_raw.get("top_voto") or {"valore": 0.0, "display": "—", "materia": "—"}
    fr_top = friend_stats.get("top_voto") or {"valore": 0.0, "display": "—", "materia": "—"}

    highlights = [
        {
            "id": "picco",
            "titolo": "Picco Massimo",
            "icona": "fa-bullseye",
            "mio_val": f"{my_top.get('display', '—')}",
            "mio_sub": my_top.get("materia", "—"),
            "amico_val": f"{fr_top.get('display', '—')}",
            "amico_sub": fr_top.get("materia", "—"),
            "vincitore": "io" if float(my_top.get("valore", 0)) > float(fr_top.get("valore", 0)) else ("amico" if float(fr_top.get("valore", 0)) > float(my_top.get("valore", 0)) else "pari"),
        },
        {
            "id": "forma",
            "titolo": "Forma Ultimi 30g",
            "icona": "fa-fire-flame-curved",
            "mio_val": f"{float(my_stats_raw.get('media_recente', 0)):.2f}",
            "mio_sub": "Media recente",
            "amico_val": f"{float(friend_stats.get('media_recente', friend_stats.get('media_globale', 0))):.2f}",
            "amico_sub": "Media recente",
            "vincitore": "io" if float(my_stats_raw.get("media_recente", 0)) > float(friend_stats.get("media_recente", 0)) else ("amico" if float(friend_stats.get("media_recente", 0)) > float(my_stats_raw.get("media_recente", 0)) else "pari"),
        },
        {
            "id": "difesa",
            "titolo": "Materie ≥ 6.00",
            "icona": "fa-shield-halved",
            "mio_val": f"{my_stats_raw.get('materie_sufficienti', 0)}/{my_stats_raw.get('totale_materie', 0)}",
            "mio_sub": "Sufficienti",
            "amico_val": f"{friend_stats.get('materie_sufficienti', 0)}/{friend_stats.get('totale_materie', len(fr_m))}",
            "amico_sub": "Sufficienti",
            "vincitore": "io" if my_stats_raw.get("materie_sufficienti", 0) > friend_stats.get("materie_sufficienti", 0) else ("amico" if friend_stats.get("materie_sufficienti", 0) > my_stats_raw.get("materie_sufficienti", 0) else "pari"),
        },
        {
            "id": "costanza",
            "titolo": "Indice Costanza",
            "icona": "fa-scale-balanced",
            "mio_val": f"{my_stats_raw.get('costanza_pct', 100)}%",
            "mio_sub": "Regolarità voti",
            "amico_val": f"{friend_stats.get('costanza_pct', 100)}%",
            "amico_sub": "Regolarità voti",
            "vincitore": "io" if my_stats_raw.get("costanza_pct", 0) > friend_stats.get("costanza_pct", 0) else ("amico" if friend_stats.get("costanza_pct", 0) > my_stats_raw.get("costanza_pct", 0) else "pari"),
        },
    ]

    sorpasso = _compute_sorpasso_info(my_stats_raw, friend_stats, friend_name)

    history = None
    if not is_self and period == "all" and req_data.get("record_history", True) is not False:
        history = fs_record_battle_history(my_hash, {
            "code": clean_code,
            "friend_name": friend_name,
            "friend_foto": friend_stats.get("foto") or "",
            "my_media": my_stats_raw["media_globale"],
            "friend_media": float(friend_stats.get("media_globale") or 0.0),
            "esito": verdetto["tipo"],
            "delta": delta_globale,
            "ts": int(time.time()),
        })

    return jsonify({
        "success": True,
        "code": clean_code,
        "period": period,
        "live_synced": live_synced,
        "is_self": is_self,
        "me": _strip_internal_stats(my_stats_raw),
        "friend": _strip_internal_stats(friend_stats),
        "tabellino": {
            "vinte": vinte,
            "pareggiate": pareggiate,
            "perse": perse,
            "totale_comuni": vinte + pareggiate + perse,
        },
        "materie_confronto": materie_confronto,
        "materia_dominante": materia_dominante,
        "materia_critica": materia_critica,
        "highlights": highlights,
        "sorpasso": sorpasso,
        "verdetto": verdetto,
        "battle_history": history,
    })

@app.route('/api/notizia/<notizia_id>')
def api_notizia(notizia_id):
    if 'user' not in session: return jsonify({"error":"Non autorizzato"}),401
    
    # Crea api on the fly ma non farci un full fetch, login() serve solo ad avere la session o si appoggia alla cache
    api = MastercomAPI(session['user'], session['password'])
    if not api.login(): return jsonify({"error":"Sessione scolastica scaduta"}),401
    
    id_tread = request.args.get('id_tread', '')
    dati = api.leggi_notizia(notizia_id, id_tread=id_tread)
    return jsonify(dati)

@app.route('/api/notizia/download')
def api_notizia_download():
    from flask import Response, request
    
    if 'user' not in session or 'password' not in session:
        return "Non autorizzato", 401
    
    notizia_id = request.args.get('notizia_id')
    id_tread = request.args.get('id_tread', '')
    idx = request.args.get('idx', type=int)
    id_file = request.args.get('id_file')
    app_name = request.args.get('app', 'messenger')
    direct_url = request.args.get('url')
    target_filename = request.args.get('nome', 'allegato')

    api = MastercomAPI(session['user'], session['password'])
    if not api.login():
        return "Sessione scolastica scaduta", 401

    # Se abbiamo notizia_id e idx ma non id_file / direct_url, proviamo a risolverli
    if (not id_file and not direct_url) and notizia_id is not None:
        try:
            dati = api.leggi_notizia(notizia_id, id_tread=id_tread)
            allegati = dati.get('allegati', [])
            if idx is not None and 0 <= idx < len(allegati):
                att = allegati[idx]
                id_file = att.get('id_file')
                direct_url = att.get('raw_url') or att.get('next_api_url')
                if att.get('nome'):
                    target_filename = att['nome']
            elif allegati:
                att = allegati[0]
                id_file = att.get('id_file')
                direct_url = att.get('raw_url') or att.get('next_api_url')
                if att.get('nome'):
                    target_filename = att['nome']
        except Exception as e:
            app.logger.error(f"Errore recupero metadati notizia {notizia_id}: {e}")

    # Helper per creare la Response Flask con streaming e corretti Content-Disposition
    def _make_stream_response(resp, default_name):
        content_type = resp.headers.get('Content-Type', 'application/pdf')
        
        cd_header = resp.headers.get('Content-Disposition', '')
        filename = None
        if cd_header:
            m_fn = re.search(r'filename\*=UTF-8\'\'([^;]+)', cd_header, re.I)
            if m_fn:
                filename = urllib.parse.unquote(m_fn.group(1))
            else:
                m_fn2 = re.search(r'filename=["\']?([^"\';]+)["\']?', cd_header, re.I)
                if m_fn2:
                    filename = m_fn2.group(1)

        if not filename or filename == 'allegato':
            filename = default_name

        filename = urllib.parse.unquote(filename)
        filename = filename.replace('"', '').replace('\n', '').replace('\r', '').strip()
        if not filename.lower().endswith(('.pdf', '.docx', '.xlsx', '.png', '.jpg', '.jpeg', '.zip', '.txt')):
            if 'pdf' in content_type.lower():
                filename += '.pdf'

        encoded_fn = urllib.parse.quote(filename)
        headers = {
            'Content-Type': content_type,
            'Content-Disposition': f'attachment; filename="{filename}"; filename*=UTF-8\'\'{encoded_fn}'
        }
        if 'Content-Length' in resp.headers:
            headers['Content-Length'] = resp.headers['Content-Length']

        return Response(resp.iter_content(chunk_size=8192), content_type=content_type, headers=headers)

    # 1° Tentativo Prioritario: next-api (Endpoint moderno Mastercom: agnelli-to.registroelettronico.com/next-api/v1/download/{id}?direct=true)
    if id_file:
        next_url = f"https://agnelli-to.registroelettronico.com/next-api/v1/download/{id_file}?direct=true"
        try:
            res = api.session.get(next_url, stream=True, allow_redirects=True, timeout=30)
            if res.ok and not res.headers.get('Content-Type', '').startswith('text/html'):
                return _make_stream_response(res, target_filename)
        except Exception as e:
            app.logger.warning(f"Errore download next-api per {id_file}: {e}")

    # 2° Tentativo: direct_url (S3 o URL remoto)
    if direct_url and (direct_url.startswith('http://') or direct_url.startswith('https://')):
        try:
            clean_direct_url = direct_url.replace('&amp;', '&')
            if 's3.' in clean_direct_url or 'io.cloud.ovh.net' in clean_direct_url:
                clean_direct_url = re.sub(r'[&?]visualizza_app=[^&]*', '', clean_direct_url)

            res = requests.get(clean_direct_url, stream=True, timeout=30)
            if not res.ok:
                res = api.session.get(clean_direct_url, stream=True, allow_redirects=True, timeout=30)
            if res.ok and not res.headers.get('Content-Type', '').startswith('text/html'):
                return _make_stream_response(res, target_filename)
        except Exception as e:
            app.logger.warning(f"Errore download direct_url: {e}")

    # 3° Tentativo: funzioni_comuni/download_documento.php
    if id_file:
        url_old = f"https://agnelli-to.registroelettronico.com/mastercom/funzioni_comuni/download_documento.php?id_documento={id_file}&applicazione={app_name}"
        try:
            res = api.session.get(url_old, stream=True, allow_redirects=True, timeout=30)
            if res.ok and not res.headers.get('Content-Type', '').startswith('text/html'):
                return _make_stream_response(res, target_filename)
        except Exception as e:
            app.logger.warning(f"Errore download funzioni_comuni per {id_file}: {e}")

    # 4° Tentativo: POST messenger scarica_allegato
    if id_file:
        try:
            payload = {
                'stato_principale': 'messenger',
                'operazione': 'scarica_allegato',
                'id_allegato': id_file
            }
            url_post = "https://agnelli-to.registroelettronico.com/mastercom/index.php"
            res = api.session.post(url_post, data=payload, stream=True, allow_redirects=True, timeout=30)
            if res.ok and not res.headers.get('Content-Type', '').startswith('text/html'):
                return _make_stream_response(res, target_filename)
        except Exception as e:
            app.logger.warning(f"Errore download POST messenger per {id_file}: {e}")

    return "Allegato non trovato o non disponibile.", 404


@app.route('/api/leaderboard/submit', methods=['POST'])
def leaderboard_submit():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    body = request.json or {}
    media = body.get('media')
    display_name = body.get('display_name', 'Studente')

    # Hash anonimizzato del codice studente come chiave univoca
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]

    # Se lo snapshot nel database esiste, usa la media autorevole calcolata lato server
    cached_db, _ = get_user_cached_or_db_data(session['user'])
    if isinstance(cached_db, dict):
        srv_stats = compute_student_stats(cached_db, period="all", hide_assenze=False)
        if srv_stats and srv_stats.get("voti_count", 0) > 0:
            media = srv_stats["media_globale"]
            if srv_stats.get("name"):
                display_name = srv_stats["name"]

    if media is None:
        return jsonify({"error": "Media mancante"}), 400

    try:
        media = round(float(media), 2)
    except (ValueError, TypeError):
        return jsonify({"error": "Media non valida"}), 400

    if not fs_upsert_leaderboard(user_hash, display_name, media) and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO leaderboard (user_hash, display_name, media)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_hash) DO UPDATE SET
                        display_name = excluded.display_name,
                        media = excluded.media,
                        submitted_at = datetime('now','localtime')
                """, (user_hash, display_name, media))
                conn.commit()
        except Exception as e:
            app.logger.warning(f"Errore salvataggio SQLite leaderboard: {e}")

    return jsonify({"success": True})


# ── EduTrack Wrapped (Autorevole dal Database + Archivio Snapshot) ───────────

_WRAPPED_MONTE_ORE_TOTALE = 1056
_WRAPPED_EXCLUDED_SUBJECTS = (
    "educazione fisica",
    "ed. fisica",
    "ed.fisica",
    "scienze motorie",
    "civica",
    "ed. civica",
    "educazione civica",
    "cittadinanza",
)
_WRAPPED_MONTHS_IT = {
    1: ("Gennaio", "Gen"),
    2: ("Febbraio", "Feb"),
    3: ("Marzo", "Mar"),
    4: ("Aprile", "Apr"),
    5: ("Maggio", "Mag"),
    6: ("Giugno", "Giu"),
    7: ("Luglio", "Lug"),
    8: ("Agosto", "Ago"),
    9: ("Settembre", "Set"),
    10: ("Ottobre", "Ott"),
    11: ("Novembre", "Nov"),
    12: ("Dicembre", "Dic"),
}
_WRAPPED_WEEKDAYS_IT = (
    "Lunedì",
    "Martedì",
    "Mercoledì",
    "Giovedì",
    "Venerdì",
    "Sabato",
    "Domenica",
)
_WRAPPED_NOTE_LEVELS = (
    (0, 0, "🌟", "Meraviglioso", "0 note"),
    (1, 5, "👍", "Bene", "1–5 note"),
    (6, 10, "😬", "Attenzione", "6–10 note"),
    (11, 15, "⚠️", "A Rischio", "11–15 note"),
    (16, 20, "🚨", "Critico", "16–20 note"),
    (21, 25, "🔥", "Disastroso", "21–25 note"),
    (26, 999, "💀", "Senza Speranza", "26+ note"),
)


def _classify_assenza_server(a: dict) -> str:
    if not isinstance(a, dict):
        return "assenza"
    t = str(a.get("tipo") or "").lower().strip()
    d = str(a.get("descrizione") or a.get("motivo") or "").lower().strip()
    txt = f"{t} {d}"
    if t == "r" or "ritardo" in txt or "entrat" in txt:
        return "ritardo"
    if t == "u" or "uscit" in txt or "permess" in txt or "anticipata" in txt:
        return "uscita"
    return "assenza"


def _parse_time_decimal_server(text: str | None) -> float | None:
    if not text:
        return None
    m = re.search(r"(?:alle |ore )?(\d{1,2})[:.](\d{2})", str(text), re.I)
    if not m:
        return None
    return int(m.group(1)) + (int(m.group(2)) / 60.0)


def _calc_ore_assenza_server(a: dict) -> int:
    cat = _classify_assenza_server(a)
    dt = _parse_date_it_server(a.get("data"))
    # Giovedì in Python weekday() == 3 → 8 ore, altri giorni feriali → 6 ore
    day_hours = 8 if (dt is not None and dt.weekday() == 3) else 6
    if cat == "assenza":
        return day_hours

    time_dec = _parse_time_decimal_server(a.get("tipo"))
    if time_dec is None:
        time_dec = _parse_time_decimal_server(a.get("descrizione") or a.get("motivo"))

    if cat == "ritardo":
        if time_dec is not None:
            missed = time_dec - (8.0 + 10.0 / 60.0)
            if missed > 0:
                return int(round(missed))
        return 0

    if cat == "uscita":
        if time_dec is not None:
            end_of_day = (15.0 + 50.0 / 60.0) if day_hours == 8 else (13.0 + 50.0 / 60.0)
            missed = end_of_day - time_dec
            if missed > 0:
                return max(1, int(round(missed)))
        return 1

    return 1


def _detect_school_year_server(cached: dict) -> tuple[str, str]:
    now = datetime.now()
    cutoff = now + timedelta(days=7)
    dates: list[datetime] = []
    for key in ("voti", "assenze", "argomenti"):
        for item in (cached.get(key) or []):
            if isinstance(item, dict):
                dt = _parse_date_it_server(item.get("data"))
                if dt and dt <= cutoff:
                    dates.append(dt)
    if not dates:
        for item in (cached.get("agenda") or []):
            if isinstance(item, dict):
                dt = _parse_date_it_server(item.get("data"))
                if dt and dt <= cutoff:
                    dates.append(dt)
    ref = max(dates) if dates else now
    start_year = ref.year if ref.month >= 9 else (ref.year - 1)
    end_year = start_year + 1
    return f"{start_year}/{end_year}", str(end_year)


def _extract_first_name_and_initials(full_name: str) -> tuple[str, str]:
    clean = re.sub(r"\s+", " ", (full_name or "Studente").strip())
    parts = [p for p in clean.split(" ") if p]
    if not parts:
        return "Studente", "S"
    # Mastercom spesso usa "COGNOME Nome": se il primo token è tutto maiuscolo e il secondo no, il nome proprio è il secondo
    if len(parts) >= 2 and parts[0].isupper() and not parts[-1].isupper():
        first_name = parts[-1]
    else:
        first_name = parts[0]
    initials = "".join(p[0].upper() for p in parts[:2]) or "S"
    return first_name, initials


def _pick_wrapped_archetype(
    total_voti: int,
    media_globale: float,
    q_delta: float | None,
    media_q2: float | None,
    presenza_pct: float,
    giorni_assenza: int,
    costanza_pct: int,
    longest_streak: int,
    tot_note: int,
    materie_sufficienti: int,
    materie_count: int,
    year_short: str = "2026",
) -> dict:
    traits_common: list[str] = []
    if total_voti > 0:
        traits_common.append(f"Media {media_globale:.2f}")
    if longest_streak >= 3:
        traits_common.append(f"Serie {longest_streak} voti ≥ 6")
    traits_common.append(f"{presenza_pct:.0f}% presenza")
    kicker_yr = f"Archetipo {year_short}"

    if total_voti == 0:
        return {
            "id": "starter",
            "kicker": "Il tuo profilo",
            "title": "Pronto al Decollo",
            "description": "Il registro è una pagina bianca pronta a riempirsi dei tuoi prossimi traguardi.",
            "traits": ["Nuovo inizio", "Obiettivi aperti", "Tutto da scrivere"],
            "palette": "cobalt",
            "emblem": "spark",
        }
    if media_globale >= 8.5 and materie_count > 0 and materie_sufficienti == materie_count:
        return {
            "id": "fuoriclasse",
            "kicker": kicker_yr,
            "title": "Il Fuoriclasse",
            "description": "Precisione chirurgica in ogni materia. Hai dettato il ritmo per tutto l'anno senza mai calare.",
            "traits": [f"Media {media_globale:.2f}", f"{materie_sufficienti}/{materie_count} materie OK", f"Costanza {costanza_pct}%"],
            "palette": "lime",
            "emblem": "crown",
        }
    if q_delta is not None and q_delta >= 0.45 and (media_q2 or 0) >= 6.5:
        return {
            "id": "fenice",
            "kicker": kicker_yr,
            "title": "La Fenice",
            "description": f"Una rimonta da manuale: nel 2° quadrimestre hai alzato la media di +{q_delta:.2f} punti.",
            "traits": [f"+{q_delta:.2f} nel 2° periodo", f"Media {media_globale:.2f}", f"Serie {longest_streak} ≥ 6"],
            "palette": "coral",
            "emblem": "flame",
        }
    if presenza_pct >= 98.5 and giorni_assenza <= 2 and media_globale >= 7.0:
        return {
            "id": "instancabile",
            "kicker": kicker_yr,
            "title": "L'Instancabile",
            "description": "Sempre sul pezzo, praticamente mai assente. La tua presenza costante è la tua arma segreta.",
            "traits": [f"{presenza_pct:.1f}% presenza", f"{giorni_assenza} assenze", f"Media {media_globale:.2f}"],
            "palette": "mint",
            "emblem": "shield",
        }
    if costanza_pct >= 84 and media_globale >= 7.2:
        return {
            "id": "stratega",
            "kicker": kicker_yr,
            "title": "Lo Stratega",
            "description": "Zero montagne russe, solo controllo totale. Sai dosare le energie e chiudere ogni verifica al top.",
            "traits": [f"Costanza {costanza_pct}%", f"Media {media_globale:.2f}", f"Serie {longest_streak} ≥ 6"],
            "palette": "cobalt",
            "emblem": "compass",
        }
    if longest_streak >= 8 and media_globale >= 6.8:
        return {
            "id": "fulmine",
            "kicker": kicker_yr,
            "title": "Il Fulmine",
            "description": f"Quando ingrani la marcia non ti ferma nessuno: hai piazzato una striscia di {longest_streak} voti sufficienti di fila.",
            "traits": [f"Striscia {longest_streak} ≥ 6", f"Media {media_globale:.2f}", f"{presenza_pct:.0f}% presenza"],
            "palette": "gold",
            "emblem": "bolt",
        }
    if tot_note >= 6 and media_globale >= 6.0:
        return {
            "id": "ribelle",
            "kicker": kicker_yr,
            "title": "Il Ribelle Carismatico",
            "description": "I prof conoscono il tuo nome a memoria, ma alla fine i numeri ti danno ragione lo stesso.",
            "traits": [f"{tot_note} note", f"Media {media_globale:.2f}", "Stile inconfondibile"],
            "palette": "coral",
            "emblem": "bolt",
        }
    if media_globale >= 6.8:
        return {
            "id": "esploratore",
            "kicker": kicker_yr,
            "title": "L'Esploratore",
            "description": "Equilibrio, versatilità e carattere: hai affrontato l'anno con ritmo solido e senza perdere colpi.",
            "traits": traits_common[:3],
            "palette": "violet",
            "emblem": "orbit",
        }
    if media_globale >= 6.0:
        return {
            "id": "sopravvissuto",
            "kicker": kicker_yr,
            "title": "Il Clutch Player",
            "description": "Sotto pressione rendi al massimo: hai portato a casa la sufficienza proprio quando contava davvero.",
            "traits": traits_common[:3],
            "palette": "gold",
            "emblem": "shield",
        }
    return {
        "id": "sfidante",
        "kicker": kicker_yr,
        "title": "Lo Sfidante",
        "description": "Un anno tosto, ma ogni ostacolo è carburante per la prossima rimonta. Non mollare di un centimetro.",
        "traits": traits_common[:3],
        "palette": "coral",
        "emblem": "flame",
    }


def _build_wrapped_payload(cached: dict, last_sync: float = 0.0) -> tuple[dict, str]:
    """
    Calcola dal database (student_cache) tutte le metriche ufficiali di EduTrack Wrapped
    usando esattamente la stessa formula di media ponderata e ore assenze della Dashboard.
    """
    user_info = cached.get("utente") or {}
    full_name = str(user_info.get("name") or "Studente").strip() or "Studente"
    first_name, initials = _extract_first_name_and_initials(full_name)
    foto = user_info.get("foto") or (cached.get("badge") or {}).get("foto") or ""

    school_year, year_short = _detect_school_year_server(cached)
    voti_raw = cached.get("voti") or []
    assenze_raw = cached.get("assenze") or []
    argomenti_raw = cached.get("argomenti") or []
    agenda_raw = cached.get("agenda") or []
    note_raw = cached.get("note") or []

    parsed_voti: list[dict] = []
    materie_weighted: dict[str, list[tuple[float, float]]] = {}
    materie_best_voto: dict[str, tuple[float, str]] = {}
    q1_pairs: list[tuple[float, float]] = []
    q2_pairs: list[tuple[float, float]] = []
    monthly_buckets: dict[tuple[int, int], list[tuple[float, float]]] = {}
    weekday_counts: dict[int, int] = {}

    positivi = 0
    negativi = 0
    eccellenze = 0
    voto_max: dict | None = None
    voto_min: dict | None = None

    for v in voti_raw:
        if not isinstance(v, dict) or v.get("peso_zero"):
            continue
        val = _parse_voto_server(v.get("voto"))
        if val is None:
            continue
        try:
            peso = float(v.get("peso")) if v.get("peso") is not None else 1.0
        except Exception:
            peso = 1.0
        if peso <= 0:
            continue

        mat = str(v.get("materia") or "Sconosciuta").strip() or "Sconosciuta"
        dt = _parse_date_it_server(v.get("data"))
        disp = str(v.get("voto") or f"{val:.2f}").strip()
        date_str = dt.strftime("%d/%m/%Y") if dt else str(v.get("data") or "").strip()

        parsed_voti.append({
            "val": val,
            "peso": peso,
            "display": disp,
            "materia": mat,
            "dt": dt,
            "data": date_str,
        })

        if val >= 6.0:
            positivi += 1
        else:
            negativi += 1
        if val >= 8.0:
            eccellenze += 1

        if voto_max is None or val > voto_max["value"]:
            voto_max = {"value": round(val, 2), "display": disp, "materia": mat, "data": date_str}
        if voto_min is None or val < voto_min["value"]:
            voto_min = {"value": round(val, 2), "display": disp, "materia": mat, "data": date_str}

        materie_weighted.setdefault(mat, []).append((val, peso))
        prev_best = materie_best_voto.get(mat)
        if prev_best is None or val > prev_best[0]:
            materie_best_voto[mat] = (val, disp)

        if dt is not None:
            if _in_school_period(dt, "q1"):
                q1_pairs.append((val, peso))
            else:
                q2_pairs.append((val, peso))
            monthly_buckets.setdefault((dt.year, dt.month), []).append((val, peso))
            wd = dt.weekday()
            weekday_counts[wd] = weekday_counts.get(wd, 0) + 1

    total_voti = len(parsed_voti)
    sum_w = sum(x["val"] * x["peso"] for x in parsed_voti)
    tot_w = sum(x["peso"] for x in parsed_voti)
    media_globale = round(sum_w / tot_w, 2) if tot_w > 0 else 0.0

    def _wavg(pairs: list[tuple[float, float]]) -> float | None:
        tw = sum(w for _, w in pairs)
        if tw <= 0:
            return None
        return round(sum(val * w for val, w in pairs) / tw, 2)

    media_q1 = _wavg(q1_pairs)
    media_q2 = _wavg(q2_pairs)
    q_delta = round(media_q2 - media_q1, 2) if (media_q1 is not None and media_q2 is not None) else None

    # Serie positiva più lunga (in ordine cronologico)
    chrono_voti = sorted(
        parsed_voti,
        key=lambda x: x["dt"] if x["dt"] is not None else datetime(1970, 1, 1),
    )
    longest_streak = 0
    cur_streak = 0
    for item in chrono_voti:
        if item["val"] >= 6.0:
            cur_streak += 1
            if cur_streak > longest_streak:
                longest_streak = cur_streak
        else:
            cur_streak = 0

    # Costanza (0-100%)
    costanza_pct = 100
    if total_voti >= 2:
        raw_vals = [x["val"] for x in parsed_voti]
        mean_r = sum(raw_vals) / len(raw_vals)
        var = sum((x - mean_r) ** 2 for x in raw_vals) / len(raw_vals)
        costanza_pct = int(max(35, min(99, round(100 - math.sqrt(var) * 22))))

    # Andamento mensile cronologico
    monthly_trend: list[dict] = []
    for (yr, mo) in sorted(monthly_buckets.keys()):
        pairs = monthly_buckets[(yr, mo)]
        avg_m = _wavg(pairs)
        if avg_m is None:
            continue
        full_m, short_m = _WRAPPED_MONTHS_IT.get(mo, (str(mo), str(mo)))
        monthly_trend.append({
            "key": f"{yr}-{mo:02d}",
            "label": full_m,
            "short": short_m,
            "avg": avg_m,
            "count": len(pairs),
        })

    best_month = None
    busiest_month = None
    if monthly_trend:
        eligible_months = [m for m in monthly_trend if m["count"] >= 2] or monthly_trend
        bm = max(eligible_months, key=lambda m: (m["avg"], m["count"]))
        best_month = {"label": bm["label"], "avg": bm["avg"], "count": bm["count"]}
        busy_m = max(monthly_trend, key=lambda m: (m["count"], m["avg"]))
        busiest_month = {"label": busy_m["label"], "count": busy_m["count"], "avg": busy_m["avg"]}

    busiest_weekday = None
    if weekday_counts:
        top_wd = max(weekday_counts.items(), key=lambda kv: kv[1])
        busiest_weekday = {
            "label": _WRAPPED_WEEKDAYS_IT[top_wd[0]],
            "count": top_wd[1],
        }

    # Materie ranking (media ponderata esatta per materia)
    materie_ranked: list[dict] = []
    for mat, pairs in materie_weighted.items():
        avg_mat = _wavg(pairs)
        if avg_mat is None:
            continue
        materie_ranked.append({
            "name": mat,
            "media": avg_mat,
            "count": len(pairs),
            "best_voto": materie_best_voto.get(mat, (avg_mat, f"{avg_mat:.2f}"))[1],
        })
    materie_ranked.sort(key=lambda m: (m["media"], m["count"]), reverse=True)

    def _is_excluded_sub(name: str) -> bool:
        low = name.lower()
        return any(ex in low for ex in _WRAPPED_EXCLUDED_SUBJECTS)

    academic_materie = [m for m in materie_ranked if not _is_excluded_sub(m["name"])]
    excluded_applied = bool(academic_materie)
    pool_materie = academic_materie if academic_materie else materie_ranked

    top_materia = dict(pool_materie[0]) if pool_materie else None
    worst_materia = dict(pool_materie[-1]) if len(pool_materie) >= 2 else None
    top_5_materie = [
        {"rank": idx + 1, "name": m["name"], "media": m["media"], "count": m["count"]}
        for idx, m in enumerate(materie_ranked[:5])
    ]
    materie_count = len(materie_ranked)
    materie_sufficienti = sum(1 for m in materie_ranked if m["media"] >= 6.0)

    # Assenze & ore perse (identico a populateAssenze in script.js)
    giorni_assenza = 0
    ritardi = 0
    uscite = 0
    giustificate = 0
    da_giustificare = 0
    ore_perse = 0
    for a in assenze_raw:
        if not isinstance(a, dict):
            continue
        cat = _classify_assenza_server(a)
        ore_perse += _calc_ore_assenza_server(a)
        if cat == "assenza":
            giorni_assenza += 1
        elif cat == "ritardo":
            ritardi += 1
        elif cat == "uscita":
            uscite += 1
        if a.get("giustificata"):
            giustificate += 1
        else:
            da_giustificare += 1

    assenza_pct = round(min(100.0, (ore_perse / _WRAPPED_MONTE_ORE_TOTALE) * 100.0), 1)
    presenza_pct = round(max(0.0, 100.0 - assenza_pct), 1)

    # Argomenti, compiti & agenda
    tot_argomenti = 0
    tot_compiti = 0
    tot_studio = 0
    for arg in argomenti_raw:
        if not isinstance(arg, dict):
            continue
        tot_argomenti += 1
        tipo = str(arg.get("tipo") or "").lower()
        if "compit" in tipo or "asseg" in tipo:
            tot_compiti += 1
        else:
            tot_studio += 1

    tot_agenda = len(agenda_raw)
    tot_verifiche = sum(
        1 for ev in agenda_raw
        if isinstance(ev, dict) and any(
            k in f"{ev.get('tipo', '')} {ev.get('titolo', '')}".lower()
            for k in ("verif", "interrog", "compito in classe", "esame")
        )
    )

    # Note disciplinari & termometro 7 livelli
    tot_note = len(note_raw)
    note_level = 7 if tot_note >= 26 else 1
    note_icon, note_name, note_range = ("💀", "Senza Speranza", "26+ note") if tot_note >= 26 else ("🌟", "Meraviglioso", "0 note")
    for idx, (lo, hi, icon, name, rng) in enumerate(_WRAPPED_NOTE_LEVELS, start=1):
        if lo <= tot_note <= hi:
            note_level = idx
            note_icon, note_name, note_range = icon, name, rng
            break

    # Frasi editoriali
    if total_voti > 60:
        phrase_voti = "Hai macinato verifiche come una macchina da record."
    elif total_voti > 40:
        phrase_voti = "Un calendario fitto di sfide, e le hai affrontate tutte."
    elif total_voti > 20:
        phrase_voti = "Un ritmo costante per tutto l'anno scolastico."
    else:
        phrase_voti = "Ogni voto racconta una tappa del tuo percorso."

    if media_globale >= 8.5:
        phrase_media = "Fuoriclasse assoluto"
    elif media_globale >= 8.0:
        phrase_media = "Rendimento d'eccellenza"
    elif media_globale >= 7.0:
        phrase_media = "Ottima tenuta tutto l'anno"
    elif media_globale >= 6.0:
        phrase_media = "Obiettivo centrato"
    elif total_voti > 0:
        phrase_media = "Pronto per la rimonta"
    else:
        phrase_media = "In attesa dei primi voti"

    if top_materia and top_materia["media"] >= 8.5:
        phrase_top = "Qui giochi praticamente in un altro campionato."
    elif top_materia and top_materia["media"] >= 7.5:
        phrase_top = "Il tuo vero punto di forza quest'anno."
    else:
        phrase_top = "La materia in cui hai brillato di più."

    if giorni_assenza == 0:
        phrase_assenze = "Presenza perfetta: praticamente una colonna dell'istituto."
    elif giorni_assenza <= 3:
        phrase_assenze = "Solo pochissime assenze: costanza da manuale."
    elif giorni_assenza <= 10:
        phrase_assenze = "Qualche giorno di pausa, sempre ampiamente in sicurezza."
    elif giorni_assenza <= 20:
        phrase_assenze = "Tieni d'occhio il monte ore, ma sei ancora in gioco."
    else:
        phrase_assenze = "Soglia del 25% vicina: ogni ora in classe conta."

    if tot_argomenti > 150:
        phrase_studio = "Una mole impressionante di lezioni, appunti e consegne."
    elif tot_argomenti > 80:
        phrase_studio = "Hai attraversato decine di argomenti senza fermarti."
    else:
        phrase_studio = "Ogni lezione ha aggiunto un tassello al tuo anno."

    if tot_note == 0:
        phrase_note = "Zero note in tutto l'anno: comportamento impeccabile."
    elif tot_note <= 5:
        phrase_note = "Solo qualche piccolo richiamo, andamento molto positivo."
    elif tot_note <= 10:
        phrase_note = "Qualche nota di troppo: meglio tenere alta l'attenzione."
    elif tot_note <= 15:
        phrase_note = "Situazione da tenere sotto controllo prima che peggiori."
    else:
        phrase_note = "Un anno decisamente movimentato sul fronte disciplinare."

    archetype = _pick_wrapped_archetype(
        total_voti=total_voti,
        media_globale=media_globale,
        q_delta=q_delta,
        media_q2=media_q2,
        presenza_pct=presenza_pct,
        giorni_assenza=giorni_assenza,
        costanza_pct=costanza_pct,
        longest_streak=longest_streak,
        tot_note=tot_note,
        materie_sufficienti=materie_sufficienti,
        materie_count=materie_count,
        year_short=year_short,
    )

    if media_globale >= 8.5:
        finale_title = "Un anno da incorniciare."
    elif media_globale >= 7.0:
        finale_title = "Che grande stagione."
    elif media_globale >= 6.0:
        finale_title = "Missione compiuta."
    elif total_voti > 0:
        finale_title = "Ancora in piedi, testa alta."
    else:
        finale_title = "Il tuo EduTrack Wrapped."

    sufficienza_pct = int(round((positivi / total_voti) * 100)) if total_voti > 0 else 0
    has_data = bool(total_voti > 0 or tot_argomenti > 0 or len(assenze_raw) > 0 or tot_note > 0)

    payload = {
        "meta": {
            "school_year": school_year,
            "year_short": year_short,
            "last_sync": float(last_sync or 0.0),
            "has_data": has_data,
        },
        "student": {
            "name": full_name,
            "first_name": first_name,
            "initials": initials,
            "foto": foto,
        },
        "voti": {
            "total": total_voti,
            "positivi": positivi,
            "negativi": negativi,
            "eccellenze": eccellenze,
            "sufficienza_pct": sufficienza_pct,
            "media_globale": media_globale,
            "media_q1": media_q1,
            "media_q2": media_q2,
            "q_delta": q_delta,
            "voto_max": voto_max,
            "voto_min": voto_min,
            "longest_streak": longest_streak,
            "costanza_pct": costanza_pct,
            "monthly_trend": monthly_trend,
            "best_month": best_month,
            "busiest_month": busiest_month,
            "busiest_weekday": busiest_weekday,
            "phrase_voti": phrase_voti,
            "phrase_media": phrase_media,
        },
        "materie": {
            "count": materie_count,
            "sufficienti": materie_sufficienti,
            "excluded_non_core": excluded_applied,
            "top": top_materia,
            "worst": worst_materia,
            "top_5": top_5_materie,
            "phrase_top": phrase_top,
        },
        "assenze": {
            "giorni": giorni_assenza,
            "ritardi": ritardi,
            "uscite": uscite,
            "giustificate": giustificate,
            "da_giustificare": da_giustificare,
            "ore_perse": ore_perse,
            "monte_ore": _WRAPPED_MONTE_ORE_TOTALE,
            "presenza_pct": presenza_pct,
            "assenza_pct": assenza_pct,
            "phrase": phrase_assenze,
        },
        "studio": {
            "tot_argomenti": tot_argomenti,
            "tot_compiti": tot_compiti,
            "tot_studio": tot_studio,
            "tot_agenda": tot_agenda,
            "tot_verifiche": tot_verifiche,
            "phrase": phrase_studio,
        },
        "note": {
            "total": tot_note,
            "level": note_level,
            "rank_name": note_name,
            "rank_icon": note_icon,
            "rank_range": note_range,
            "title": "Zero note quest'anno" if tot_note == 0 else ("1 nota quest'anno" if tot_note == 1 else f"{tot_note} note quest'anno"),
            "phrase": phrase_note,
        },
        "archetype": archetype,
        "finale": {
            "title": finale_title,
            "subtitle": archetype["description"],
        },
    }

    hash_basis = dict(payload)
    hash_basis["meta"] = {k: v for k, v in payload["meta"].items() if k != "last_sync"}
    hash_basis["student"] = {k: v for k, v in payload["student"].items() if k != "foto"}
    data_hash = hashlib.sha256(
        json.dumps(hash_basis, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:24]

    return payload, data_hash


def get_wrapped_snapshot_db(user_hash: str, school_year: str | None = None) -> dict | None:
    if not user_hash:
        return None
    if is_firebase_enabled():
        return fs_get_wrapped_snapshot(user_hash, school_year=school_year)
    try:
        with get_db() as conn:
            if school_year:
                row = conn.execute(
                    "SELECT school_year, data_hash, payload_json, updated_at FROM wrapped_snapshots WHERE user_hash = ? AND school_year = ?",
                    (user_hash, school_year),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT school_year, data_hash, payload_json, updated_at FROM wrapped_snapshots WHERE user_hash = ? ORDER BY updated_at DESC LIMIT 1",
                    (user_hash,),
                ).fetchone()
            if row:
                return {
                    "school_year": row["school_year"],
                    "data_hash": row["data_hash"],
                    "updated_at": float(row["updated_at"]),
                    "payload": json.loads(row["payload_json"]),
                }
    except Exception as exc:
        app.logger.warning(f"Errore lettura SQLite wrapped_snapshots: {exc}")
    return None


def save_wrapped_snapshot_db(user_hash: str, school_year: str, payload: dict, data_hash: str) -> bool:
    if not user_hash or not school_year or not isinstance(payload, dict):
        return False
    if is_firebase_enabled():
        return fs_save_wrapped_snapshot(user_hash, school_year, payload, data_hash)
    try:
        clean_payload = dict(payload)
        if isinstance(clean_payload.get("student"), dict):
            st = dict(clean_payload["student"])
            if isinstance(st.get("foto"), str) and len(st["foto"]) > 256:
                st["foto"] = ""
            clean_payload["student"] = st
        with get_db() as conn:
            prev = conn.execute(
                "SELECT data_hash FROM wrapped_snapshots WHERE user_hash = ? AND school_year = ?",
                (user_hash, school_year),
            ).fetchone()
            if prev and prev["data_hash"] == data_hash:
                return True
            conn.execute("""
                INSERT INTO wrapped_snapshots (user_hash, school_year, data_hash, payload_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_hash, school_year) DO UPDATE SET
                    data_hash = excluded.data_hash,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
            """, (user_hash, school_year, data_hash, json.dumps(clean_payload, ensure_ascii=False), time.time()))
            conn.commit()
            return True
    except Exception as exc:
        app.logger.warning(f"Errore salvataggio SQLite wrapped_snapshots: {exc}")
        return False


@app.route('/api/wrapped', methods=['GET'])
def api_wrapped():
    """
    Restituisce i dati completi e verificati dell'Anno Wrapped dello studente
    calcolati direttamente dal database (Firestore / SQLite), con archivio automatico
    per preservare il riepilogo anche dopo il reset estivo del registro.
    """
    user, u_hash, cached = _ensure_authenticated_student_snapshot()
    if not user or not u_hash:
        return jsonify({"success": False, "error": "Sessione non attiva. Effettua l'accesso."}), 401

    req_year = (request.args.get("year") or "").strip() or None
    live_foto = ""
    last_sync = 0.0
    if isinstance(cached, dict):
        live_foto = (cached.get("utente") or {}).get("foto") or (cached.get("badge") or {}).get("foto") or ""
        last_sync = float(cached.get("last_sync") or cached.get("timestamp") or 0.0)

    # Se lo studente richiede esplicitamente un anno archiviato, servilo dallo snapshot DB
    if req_year:
        archived = get_wrapped_snapshot_db(u_hash, school_year=req_year)
        if archived and isinstance(archived.get("payload"), dict):
            payload = dict(archived["payload"])
            if live_foto and isinstance(payload.get("student"), dict) and not payload["student"].get("foto"):
                payload["student"] = dict(payload["student"], foto=live_foto)
            return jsonify({
                "success": True,
                "wrapped": payload,
                "from_archive": True,
                "school_year": archived.get("school_year"),
            })

    if isinstance(cached, dict):
        payload, data_hash = _build_wrapped_payload(cached, last_sync=last_sync)
        if payload["meta"]["has_data"]:
            save_wrapped_snapshot_db(u_hash, payload["meta"]["school_year"], payload, data_hash)
            return jsonify({
                "success": True,
                "wrapped": payload,
                "from_archive": False,
                "school_year": payload["meta"]["school_year"],
            })

    # Se il registro è stato azzerato a fine anno (Anno Concluso), recupera lo snapshot salvato nel DB!
    archived = get_wrapped_snapshot_db(u_hash)
    if archived and isinstance(archived.get("payload"), dict):
        payload = dict(archived["payload"])
        if live_foto and isinstance(payload.get("student"), dict) and not payload["student"].get("foto"):
            payload["student"] = dict(payload["student"], foto=live_foto)
        return jsonify({
            "success": True,
            "wrapped": payload,
            "from_archive": True,
            "school_year": archived.get("school_year"),
        })

    # Fallback pulito se l'utente è nuovissimo e non ha ancora alcun dato nel registro
    empty_payload, _ = _build_wrapped_payload(cached or {}, last_sync=last_sync)
    return jsonify({
        "success": True,
        "wrapped": empty_payload,
        "from_archive": False,
        "school_year": empty_payload["meta"]["school_year"],
    })


@app.route('/api/leaderboard', methods=['GET'])
def leaderboard_get():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]

    fb_lb = fs_get_leaderboard(user_hash)
    if fb_lb is not None:
        entries, my_pos = fb_lb
    else:
        with get_db() as conn:
            rows = conn.execute("""
                SELECT display_name, media,
                       RANK() OVER (ORDER BY media DESC) AS rank
                FROM leaderboard
                ORDER BY media DESC
            """).fetchall()

            my_row = conn.execute("""
                SELECT media,
                       RANK() OVER (ORDER BY media DESC) AS rank
                FROM leaderboard
                WHERE user_hash = ?
            """, (user_hash,)).fetchone()

        entries = [
            {"rank": r["rank"], "name": r["display_name"], "media": r["media"]}
            for r in rows
        ]
        my_pos = {"rank": my_row["rank"], "media": my_row["media"]} if my_row else None

    return jsonify({
        "success": True,
        "entries": entries,
        "my_position": my_pos,
        "total": len(entries)
    })


@app.route('/api/leaderboard/opt-out', methods=['DELETE'])
def leaderboard_opt_out():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
    if not fs_delete_leaderboard(user_hash) and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("DELETE FROM leaderboard WHERE user_hash = ?", (user_hash,))
                conn.commit()
        except Exception:
            pass

    return jsonify({"success": True})


@app.route('/api/leaderboard/consent', methods=['GET'])
def leaderboard_consent_get():
    """Restituisce la scelta di consenso salvata per questo utente."""
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
    fb_ok, fb_consent = fs_get_lb_consent(user_hash)
    if fb_ok:
        return jsonify({"success": True, "consent": fb_consent})
    with get_db() as conn:
        row = conn.execute(
            "SELECT lb_consent FROM user_prefs WHERE user_hash = ?",
            (user_hash,)
        ).fetchone()
    consent = row['lb_consent'] if row else None
    return jsonify({"success": True, "consent": consent})


@app.route('/api/leaderboard/consent', methods=['POST'])
def leaderboard_consent_post():
    """Salva la scelta di consenso (yes/no) per questo utente."""
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    body = request.json or {}
    consent = body.get('consent')
    if consent not in ('yes', 'no'):
        return jsonify({"error": "Valore non valido"}), 400
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
    if not fs_set_lb_consent(user_hash, consent) and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO user_prefs (user_hash, lb_consent)
                    VALUES (?, ?)
                    ON CONFLICT(user_hash) DO UPDATE SET
                        lb_consent = excluded.lb_consent,
                        updated_at = datetime('now','localtime')
                """, (user_hash, consent))
                conn.commit()
        except Exception:
            pass
    return jsonify({"success": True})


@app.route('/api/feedback', methods=['POST'])
def send_feedback():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    body = request.json or {}
    tipo     = body.get('tipo', 'Feedback')
    testo    = body.get('messaggio', '').strip()
    studente = body.get('studente', session.get('user', 'Sconosciuto'))

    if not testo:
        return jsonify({"success": False, "error": "Messaggio vuoto"}), 400

    DEST_MAIL = "lorenzo.ruscica2008@gmail.com"
    FROM_MAIL = "lorenzo.ruscica2008@gmail.com"
    APP_PASS  = os.environ.get("GMAIL_APP_PASSWORD", "")

    if not APP_PASS:
        # Salva il feedback in un file locale come fallback
        try:
            fb_path = os.path.join(os.path.dirname(__file__), 'feedback_log.txt')
            with open(fb_path, 'a', encoding='utf-8') as f:
                import datetime
                f.write(f"[{datetime.datetime.now()}] [{tipo}] {studente}: {testo}\n")
            return jsonify({"success": True, "note": "salvato_localmente"})
        except Exception as e:
            return jsonify({"success": False, "error": f"GMAIL_APP_PASSWORD non configurata e salvataggio fallito: {e}"}), 500

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"[EduTrack Feedback] {tipo} da {studente}"
        msg['From']    = FROM_MAIL
        msg['To']      = DEST_MAIL

        html_body = f"""\
<html><body style="font-family:sans-serif;background:#f0f4ff;padding:24px;">
  <div style="max-width:520px;margin:auto;background:#fff;border-radius:12px;padding:28px;box-shadow:0 4px 20px rgba(0,0,0,.08);">
    <h2 style="color:#2563eb;margin-top:0">📩 Nuovo Feedback — EduTrack</h2>
    <table style="width:100%;border-collapse:collapse;font-size:0.95rem;">
      <tr><td style="padding:8px 0;font-weight:700;color:#6b7280;width:110px;">Tipo</td>
          <td style="padding:8px 0;font-weight:800;color:#111;">{tipo}</td></tr>
      <tr><td style="padding:8px 0;font-weight:700;color:#6b7280;">Studente</td>
          <td style="padding:8px 0;color:#111;">{studente}</td></tr>
    </table>
    <hr style="margin:16px 0;border:none;border-top:1px solid #e5e7eb;">
    <p style="font-size:0.9rem;color:#6b7280;margin-bottom:6px;">Messaggio:</p>
    <div style="background:#f8fafc;border-radius:8px;padding:14px;font-size:1rem;color:#1e293b;white-space:pre-wrap;line-height:1.6;">{testo}</div>
    <p style="margin-top:20px;font-size:0.78rem;color:#9ca3af;text-align:center;">Inviato da EduTrack Registro Elettronico</p>
  </div>
</body></html>"""

        msg.attach(MIMEText(html_body, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(FROM_MAIL, APP_PASS)
            server.sendmail(FROM_MAIL, DEST_MAIL, msg.as_string())

        return jsonify({"success": True})

    except smtplib.SMTPAuthenticationError:
        return jsonify({"success": False, "error": "Autenticazione Gmail fallita. Verifica GMAIL_APP_PASSWORD."}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Integrazione e Sincronizzazione Google Calendar / iCalendar ──────────
MESI_IT_MAP = {
    "gennaio": 1, "gen": 1,
    "febbraio": 2, "feb": 2,
    "marzo": 3, "mar": 3,
    "aprile": 4, "apr": 4,
    "maggio": 5, "mag": 5,
    "giugno": 6, "giu": 6,
    "luglio": 7, "lug": 7,
    "agosto": 8, "ago": 8,
    "settembre": 9, "set": 9, "sett": 9,
    "ottobre": 10, "ott": 10,
    "novembre": 11, "nov": 11,
    "dicembre": 12, "dic": 12
}

def parse_date_it(date_str: str) -> date | None:
    if not date_str or not isinstance(date_str, str):
        return None
    cleaned = date_str.lower().strip()
    
    # 1. ISO format: YYYY-MM-DD
    iso_match = re.search(r'\b(20\d\d)[-/](\d{1,2})[-/](\d{1,2})\b', cleaned)
    if iso_match:
        try:
            return date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            pass

    # 2. DD/MM/YYYY or DD-MM-YYYY
    num_match = re.search(r'\b(\d{1,2})[-/](\d{1,2})[-/](20\d\d)\b', cleaned)
    if num_match:
        try:
            return date(int(num_match.group(3)), int(num_match.group(2)), int(num_match.group(1)))
        except ValueError:
            pass

    # 3. Testuale: es. "27 marzo", "27 mar Venerdì", "15 settembre 2024"
    text_match = re.search(r'(\d{1,2})\s+([a-zàèéìòù]+)(?:\s+(\d{4}))?', cleaned)
    if text_match:
        day = int(text_match.group(1))
        month_name = text_match.group(2)
        year_cand = text_match.group(3)

        month = None
        for k, v in MESI_IT_MAP.items():
            if month_name == k or month_name.startswith(k):
                month = v
                break
        
        if month:
            today = date.today()
            if year_cand:
                y = int(year_cand)
            else:
                if today.month < 9:
                    y = today.year - 1 if month >= 9 else today.year
                else:
                    y = today.year if month >= 9 else today.year + 1
            try:
                return date(y, month, day)
            except ValueError:
                pass
    return None

def parse_time_range(time_str: str):
    if not time_str or not isinstance(time_str, str):
        return None, None
    s = time_str.strip()
    times = re.findall(r'\b(\d{1,2})[:\.](\d{2})\b', s)
    if len(times) >= 2:
        try:
            h1, m1 = int(times[0][0]), int(times[0][1])
            h2, m2 = int(times[1][0]), int(times[1][1])
            if h2 < h1 or (h2 == h1 and m2 <= m1):
                h2 = (h1 + 1) % 24
                m2 = m1
            return dtime(h1, m1), dtime(h2, m2)
        except Exception:
            pass
    elif len(times) == 1:
        try:
            h1, m1 = int(times[0][0]), int(times[0][1])
            h2 = (h1 + 1) % 24
            return dtime(h1, m1), dtime(h2, m1)
        except Exception:
            pass
    return None, None

def escape_ics(text: str) -> str:
    if not text:
        return ""
    t = str(text).replace('\\', '\\\\').replace(';', r'\;').replace(',', r'\,')
    t = t.replace('\r\n', r'\n').replace('\r', r'\n').replace('\n', r'\n')
    return t

def get_external_base_url():
    proto = request.headers.get("X-Forwarded-Proto", "https" if request.is_secure else "http")
    host = request.headers.get("X-Forwarded-Host", request.host)
    return f"{proto}://{host}"

def get_or_create_calendar_token(user_hash: str) -> str:
    if not user_hash:
        return ""
    fb_tok = fs_get_calendar_token(user_hash)
    if fb_tok:
        return fb_tok
    if not is_firebase_enabled():
        try:
            with get_db() as conn:
                row = conn.execute("SELECT feed_token FROM calendar_tokens WHERE user_hash = ?", (user_hash,)).fetchone()
                if row and row["feed_token"]:
                    return row["feed_token"]
        except Exception as e:
            app.logger.error(f"Errore lettura calendar_token per {user_hash}: {e}")

    new_token = hashlib.sha256(f"{user_hash}_{time.time()}_{random.random()}".encode('utf-8')).hexdigest()[:32]
    if not fs_save_calendar_token(user_hash, new_token) and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO calendar_tokens (user_hash, feed_token)
                    VALUES (?, ?)
                    ON CONFLICT(user_hash) DO UPDATE SET feed_token = excluded.feed_token
                """, (user_hash, new_token))
                conn.commit()
        except Exception as e:
            app.logger.error(f"Errore salvataggio SQLite calendar_token per {user_hash}: {e}")
    return new_token

def reset_calendar_token(user_hash: str) -> str:
    if not user_hash:
        return ""
    new_token = hashlib.sha256(f"{user_hash}_{time.time()}_{random.random()}".encode('utf-8')).hexdigest()[:32]
    if not fs_save_calendar_token(user_hash, new_token) and not is_firebase_enabled():
        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO calendar_tokens (user_hash, feed_token)
                    VALUES (?, ?)
                    ON CONFLICT(user_hash) DO UPDATE SET feed_token = excluded.feed_token
                """, (user_hash, new_token))
                conn.commit()
        except Exception as e:
            app.logger.error(f"Errore reset_calendar_token per {user_hash}: {e}")
    return new_token

def get_user_hash_by_calendar_token(token: str) -> str:
    if not token or len(token) < 16:
        return ""
    fb_hash = fs_find_user_by_calendar_token(token)
    if fb_hash:
        return fb_hash
    if not is_firebase_enabled():
        try:
            with get_db() as conn:
                row = conn.execute("SELECT user_hash FROM calendar_tokens WHERE feed_token = ?", (token,)).fetchone()
                if row:
                    return row["user_hash"]
        except Exception as e:
            app.logger.error(f"Errore get_user_hash_by_calendar_token: {e}")
    return ""

def build_edutrack_ics(data: dict, include_compiti=True, include_argomenti=True, include_agenda=True) -> str:
    if not isinstance(data, dict):
        data = {}
    if isinstance(data.get("data"), dict) and ("agenda" in data["data"] or "argomenti" in data["data"]):
        data = data["data"]

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//EduTrack//Registro Elettronico//IT",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:EduTrack Registro",
        "X-WR-TIMEZONE:Europe/Rome",
        "X-WR-CALDESC:Sincronizzazione Compiti, Argomenti e Agenda EduTrack",
        "BEGIN:VTIMEZONE",
        "TZID:Europe/Rome",
        "X-LIC-LOCATION:Europe/Rome",
        "BEGIN:DAYLIGHT",
        "TZOFFSETFROM:+0100",
        "TZOFFSETTO:+0200",
        "TZNAME:CEST",
        "DTSTART:19700329T020000",
        "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
        "END:DAYLIGHT",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0200",
        "TZOFFSETTO:+0100",
        "TZNAME:CET",
        "DTSTART:19701025T030000",
        "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
        "END:STANDARD",
        "END:VTIMEZONE"
    ]
    
    now_stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    
    # 1. AGENDA
    if include_agenda:
        agenda_items = data.get("agenda", [])
        if isinstance(agenda_items, list):
            for i, item in enumerate(agenda_items):
                if not isinstance(item, dict):
                    continue
                d_val = parse_date_it(item.get("data", ""))
                if not d_val:
                    continue
                
                tipo = (item.get("tipo") or "Agenda").strip().capitalize()
                titolo = (item.get("titolo") or item.get("nota") or "Impegno").strip()
                docente = (item.get("docente") or "").strip()
                orario_str = (item.get("orario") or "").strip()
                nota_str = (item.get("nota") or "").strip()
                
                time_source = f"{orario_str} {docente} {titolo} {nota_str}"
                t_start, t_end = parse_time_range(time_source)
                
                clean_nota = " ".join(nota_str.split()).strip()
                if clean_nota and clean_nota != titolo and clean_nota.lower() != "nessun dettaglio":
                    if len(clean_nota) > 80:
                        clean_nota = clean_nota[:77].strip() + "…"
                    summary = f"[{tipo}] {titolo} - {clean_nota}"
                else:
                    summary = f"[{tipo}] {titolo}"
                desc_parts = []
                if orario_str:
                    desc_parts.append(f"Orario: {orario_str}")
                if docente:
                    desc_parts.append(f"Docente: {docente}")
                if item.get("nota") and item.get("nota") != titolo:
                    desc_parts.append(f"Note: {item.get('nota')}")
                desc_parts.append("EduTrack Registro Elettronico")
                description = "\\n".join(desc_parts)
                
                uid_seed = f"agenda_{d_val}_{orario_str}_{titolo}_{docente}_{i}"
                uid = hashlib.md5(uid_seed.encode('utf-8')).hexdigest() + "@edutrack.app"
                
                lines.append("BEGIN:VEVENT")
                lines.append(f"UID:{uid}")
                lines.append(f"DTSTAMP:{now_stamp}")
                
                if t_start and t_end:
                    dt_s = datetime.combine(d_val, t_start).strftime("%Y%m%dT%H%M%S")
                    dt_e = datetime.combine(d_val, t_end).strftime("%Y%m%dT%H%M%S")
                    lines.append(f"DTSTART;TZID=Europe/Rome:{dt_s}")
                    lines.append(f"DTEND;TZID=Europe/Rome:{dt_e}")
                else:
                    dt_s = d_val.strftime("%Y%m%d")
                    dt_e = (d_val + timedelta(days=1)).strftime("%Y%m%d")
                    lines.append(f"DTSTART;VALUE=DATE:{dt_s}")
                    lines.append(f"DTEND;VALUE=DATE:{dt_e}")
                
                lines.append(f"SUMMARY:{escape_ics(summary)}")
                lines.append(f"DESCRIPTION:{escape_ics(description)}")
                lines.append("CATEGORIES:Scuola,Agenda,EduTrack")
                lines.append("STATUS:CONFIRMED")
                lines.append("TRANSP:OPAQUE")
                lines.append("END:VEVENT")

    # 2. ARGOMENTI & COMPITI
    argomenti_items = data.get("argomenti", [])
    if isinstance(argomenti_items, list):
        for i, item in enumerate(argomenti_items):
            if not isinstance(item, dict):
                continue
            tipo_raw = (item.get("tipo") or "").lower()
            is_compito = ("compito" in tipo_raw or "assegna" in tipo_raw or item.get("stato") in ("Da fare", "Fatto"))
            
            if is_compito and not include_compiti:
                continue
            if not is_compito and not include_argomenti:
                continue
            
            d_val = parse_date_it(item.get("data", ""))
            if not d_val:
                continue
            
            materia = (item.get("materia") or "Generale").strip()
            docente = (item.get("docente") or "").strip()
            contenuto = (item.get("contenuto") or item.get("argomento") or "Nessun dettaglio").strip()
            stato = (item.get("stato") or "").strip()
            
            clean_cont = " ".join(contenuto.split()).strip()
            if clean_cont and clean_cont.lower() != "nessun dettaglio":
                if len(clean_cont) > 80:
                    clean_cont = clean_cont[:77].strip() + "…"
                det_suffix = f" - {clean_cont}"
            else:
                det_suffix = ""
            
            if is_compito:
                summary = f"Compito: {materia}{det_suffix}"
                cat = "Compiti"
            else:
                summary = f"Lezione: {materia}{det_suffix}"
                cat = "Argomenti"
            
            desc_parts = [
                f"Materia: {materia}",
                f"Tipo: {'Compito / Assegnazione' if is_compito else 'Argomento lezione'}"
            ]
            if docente:
                desc_parts.append(f"Docente: {docente}")
            if stato:
                desc_parts.append(f"Stato: {stato}")
            desc_parts.append(f"Dettagli: {contenuto}")
            desc_parts.append("EduTrack Registro Elettronico")
            description = "\\n".join(desc_parts)
            
            uid_seed = f"arg_{d_val}_{materia}_{tipo_raw}_{contenuto[:30]}_{i}"
            uid = hashlib.md5(uid_seed.encode('utf-8')).hexdigest() + "@edutrack.app"
            
            lines.append("BEGIN:VEVENT")
            lines.append(f"UID:{uid}")
            lines.append(f"DTSTAMP:{now_stamp}")
            
            time_source = f"{item.get('orario') or ''} {docente} {contenuto}"
            t_start, t_end = parse_time_range(time_source)
            if t_start and t_end:
                dt_s = datetime.combine(d_val, t_start).strftime("%Y%m%dT%H%M%S")
                dt_e = datetime.combine(d_val, t_end).strftime("%Y%m%dT%H%M%S")
                lines.append(f"DTSTART;TZID=Europe/Rome:{dt_s}")
                lines.append(f"DTEND;TZID=Europe/Rome:{dt_e}")
            else:
                dt_s = d_val.strftime("%Y%m%d")
                dt_e = (d_val + timedelta(days=1)).strftime("%Y%m%d")
                lines.append(f"DTSTART;VALUE=DATE:{dt_s}")
                lines.append(f"DTEND;VALUE=DATE:{dt_e}")
            
            lines.append(f"SUMMARY:{escape_ics(summary)}")
            lines.append(f"DESCRIPTION:{escape_ics(description)}")
            lines.append(f"CATEGORIES:Scuola,{cat},EduTrack")
            lines.append("STATUS:CONFIRMED")
            lines.append("TRANSP:TRANSPARENT" if not is_compito else "TRANSP:OPAQUE")
            lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"

@app.route("/api/calendar/info", methods=["GET"])
def api_calendar_info():
    user = session.get('user')
    user_hash = None
    if user:
        user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    else:
        cand_hash = request.args.get('user_hash') or request.headers.get('X-User-Hash')
        if cand_hash and len(cand_hash) == 20:
            user_hash = cand_hash
            
    if not user_hash:
        return jsonify({"success": False, "error": "Non autenticato. Effettua prima l'accesso."}), 401

    token = get_or_create_calendar_token(user_hash)
    if not token:
        return jsonify({"success": False, "error": "Impossibile generare il token del calendario."}), 500

    base_url = get_external_base_url()
    feed_url = f"{base_url}/api/calendar/feed/{token}.ics"
    webcal_url = re.sub(r'^https?://', 'webcal://', feed_url)
    gcal_subscribe_url = f"https://calendar.google.com/calendar/render?cid={urllib.parse.quote(feed_url, safe='')}"

    return jsonify({
        "success": True,
        "token": token,
        "feed_url": feed_url,
        "webcal_url": webcal_url,
        "gcal_subscribe_url": gcal_subscribe_url
    })

@app.route("/api/calendar/token/reset", methods=["POST"])
def api_calendar_token_reset():
    user = session.get('user')
    user_hash = None
    if user:
        user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    else:
        req_data = request.json or {}
        cand_hash = req_data.get('user_hash') or request.headers.get('X-User-Hash')
        if cand_hash and len(cand_hash) == 20:
            user_hash = cand_hash

    if not user_hash:
        return jsonify({"success": False, "error": "Non autenticato."}), 401

    token = reset_calendar_token(user_hash)
    if not token:
        return jsonify({"success": False, "error": "Errore durante il reset del token."}), 500

    base_url = get_external_base_url()
    feed_url = f"{base_url}/api/calendar/feed/{token}.ics"
    webcal_url = re.sub(r'^https?://', 'webcal://', feed_url)
    gcal_subscribe_url = f"https://calendar.google.com/calendar/render?cid={urllib.parse.quote(feed_url, safe='')}"

    return jsonify({
        "success": True,
        "token": token,
        "feed_url": feed_url,
        "webcal_url": webcal_url,
        "gcal_subscribe_url": gcal_subscribe_url
    })

@app.route("/api/calendar/feed/<token>.ics", methods=["GET"])
def api_calendar_feed(token):
    user_hash = get_user_hash_by_calendar_token(token)
    if not user_hash:
        return "Calendario non trovato o token non valido.", 404

    cached_data, _ = get_cached_user_data(user_hash)
    if not cached_data:
        cached_data = {"agenda": [], "argomenti": []}

    inc_compiti = request.args.get("compiti", "1") in ("1", "true", "True")
    inc_argomenti = request.args.get("argomenti", "1") in ("1", "true", "True")
    inc_agenda = request.args.get("agenda", "1") in ("1", "true", "True")

    ics_content = build_edutrack_ics(
        cached_data,
        include_compiti=inc_compiti,
        include_argomenti=inc_argomenti,
        include_agenda=inc_agenda
    )

    resp = make_response(ics_content)
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    resp.headers["Content-Disposition"] = 'inline; filename="edutrack_calendar.ics"'
    resp.headers["Cache-Control"] = "public, max-age=3600, s-maxage=3600, stale-while-revalidate=7200"
    return resp

@app.route("/api/calendar/export.ics", methods=["GET"])
def api_calendar_export():
    token = request.args.get("token")
    user_hash = None
    if token:
        user_hash = get_user_hash_by_calendar_token(token)
    
    if not user_hash:
        user = session.get('user')
        if user:
            user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]

    if not user_hash:
        return "Non autorizzato. Token mancante o sessione scaduta.", 401

    cached_data, _ = get_cached_user_data(user_hash)
    if not cached_data:
        cached_data = {"agenda": [], "argomenti": []}

    inc_compiti = request.args.get("compiti", "1") in ("1", "true", "True")
    inc_argomenti = request.args.get("argomenti", "1") in ("1", "true", "True")
    inc_agenda = request.args.get("agenda", "1") in ("1", "true", "True")

    ics_content = build_edutrack_ics(
        cached_data,
        include_compiti=inc_compiti,
        include_argomenti=inc_argomenti,
        include_agenda=inc_agenda
    )

    resp = make_response(ics_content)
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    resp.headers["Content-Disposition"] = 'attachment; filename="edutrack_calendar.ics"'
    return resp

@app.route("/api/calendar/single.ics", methods=["GET"])
def api_calendar_single_ics():
    title = (request.args.get("title") or "Evento").strip()
    date_str = (request.args.get("date") or "").strip()
    time_str = (request.args.get("time") or "").strip()
    details = (request.args.get("details") or "").strip()

    d_val = parse_date_it(date_str) if date_str else date.today()
    if not d_val:
        d_val = date.today()

    t_start, t_end = parse_time_range(time_str)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//EduTrack//Registro Elettronico//IT",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VTIMEZONE",
        "TZID:Europe/Rome",
        "X-LIC-LOCATION:Europe/Rome",
        "BEGIN:DAYLIGHT",
        "TZOFFSETFROM:+0100",
        "TZOFFSETTO:+0200",
        "TZNAME:CEST",
        "DTSTART:19700329T020000",
        "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
        "END:DAYLIGHT",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0200",
        "TZOFFSETTO:+0100",
        "TZNAME:CET",
        "DTSTART:19701025T030000",
        "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
        "END:STANDARD",
        "END:VTIMEZONE",
        "BEGIN:VEVENT",
        f"UID:single_{int(time.time())}_{random.randint(1000, 9999)}@edutrack.app",
        f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}"
    ]

    if t_start and t_end:
        dt_s = datetime.combine(d_val, t_start).strftime("%Y%m%dT%H%M%S")
        dt_e = datetime.combine(d_val, t_end).strftime("%Y%m%dT%H%M%S")
        lines.append(f"DTSTART;TZID=Europe/Rome:{dt_s}")
        lines.append(f"DTEND;TZID=Europe/Rome:{dt_e}")
    else:
        dt_s = d_val.strftime("%Y%m%d")
        dt_e = (d_val + timedelta(days=1)).strftime("%Y%m%d")
        lines.append(f"DTSTART;VALUE=DATE:{dt_s}")
        lines.append(f"DTEND;VALUE=DATE:{dt_e}")

    lines.append(f"SUMMARY:{escape_ics(title)}")
    lines.append(f"DESCRIPTION:{escape_ics(details)}")
    lines.append("STATUS:CONFIRMED")
    lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")

    resp = make_response("\r\n".join(lines) + "\r\n")
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    resp.headers["Content-Disposition"] = 'attachment; filename="evento.ics"'
    return resp


if __name__ == "__main__":
    app.run(debug=True, port=5000)