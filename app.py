from flask import Flask, request, jsonify, render_template, session, make_response
from MastercomAPI import MastercomAPI
import os
import requests
import time
import json
import re
import random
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

try:
    # pyrefly: ignore [missing-import]
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fake_admin_students import (
    get_fake_student_summaries,
    get_fake_student_detail,
)
from firebase_store import (
    CACHE_SCHEMA_VERSION,
    compute_student_content_hash,
    is_firebase_enabled,
    fs_get_student_cache,
    fs_save_student_cache,
    fs_list_student_summaries,
    fs_get_subscriber,
    fs_upsert_subscriber,
    fs_list_subscribers,
    fs_get_notify_prefs,
    fs_save_notify_prefs,
    fs_get_ai_usage,
    fs_increment_ai_usage,
    fs_save_share_code,
    fs_get_share_code,
    fs_upsert_leaderboard,
    fs_get_leaderboard,
    fs_delete_leaderboard,
    fs_get_lb_consent,
    fs_set_lb_consent,
    fs_get_calendar_token,
    fs_save_calendar_token,
    fs_find_user_by_calendar_token,
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=365)
app.config['SESSION_COOKIE_SECURE'] = (os.environ.get("VERCEL") == "1")
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Versione app: traccia il commit SHA o versione
APP_VERSION = "v1.8.0"

def get_app_build_info():
    commit = os.environ.get("VERCEL_GIT_COMMIT_SHA")
    if commit:
        return {"version": APP_VERSION, "build_id": commit[:7]}
    try:
        commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode("ascii").strip()
        if commit:
            return {"version": APP_VERSION, "build_id": commit}
    except Exception:
        pass
    return {"version": APP_VERSION, "build_id": APP_VERSION}

GLOBAL_CACHE = {}
GLOBAL_API = {}
CACHE_DURATION = int(os.environ.get("CACHE_DURATION", 7200)) # 2 ore (7200 secondi)


# Database temporaneo in RAM per i codici amico
SHARE_DB = {}

# ── Database persistente su SQLite ──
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
        # Se non esiste ancora in /tmp ma esiste nel bundle di distribuzione, copialo per conservare i dati
        if not os.path.exists(tmp_path) and os.path.exists(local_path):
            try:
                shutil.copy2(local_path, tmp_path)
            except Exception:
                pass
        return tmp_path
    
    return local_path

DB_PATH = get_db_path()


def get_db():
    global DB_PATH
    dir_name = os.path.dirname(DB_PATH) or "."
    if not os.access(dir_name, os.W_OK):
        DB_PATH = get_db_path()
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    try:
        with get_db() as conn:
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
            conn.commit()
    except Exception as e:
        app.logger.warning(f"Inizializzazione DB protetta: {e}")


init_leaderboard_db = init_db
init_db()


DEFAULT_NOTIFY_PREFS = {
    "all": True,
    "voti": True,
    "compiti": True,
    "argomenti": True,
    "agenda": True,
    "notizie": True,
    "assenze": True,
    "note": True
}

def get_user_notify_prefs(user_hash: str) -> dict:
    if not user_hash:
        return dict(DEFAULT_NOTIFY_PREFS)
    fb_prefs = fs_get_notify_prefs(user_hash)
    if isinstance(fb_prefs, dict):
        res = dict(DEFAULT_NOTIFY_PREFS)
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
    fb_ok = fs_save_notify_prefs(user_hash, prefs)
    sq_ok = False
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
            sq_ok = True
    except Exception as e:
        app.logger.error(f"Errore salvataggio user_notify_prefs per {user_hash}: {e}")
    return fb_ok or sq_ok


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
    il content_hash dei dati è cambiato) e SQLite locale (fallback/mirror).
    """
    if not user_hash or not data_dict or not isinstance(data_dict, dict):
        return False
    now = float(data_dict.get("last_sync") or time.time())
    data_dict["schema_version"] = CACHE_SCHEMA_VERSION
    data_dict["last_sync"] = now
    data_dict["timestamp"] = now

    new_hash = compute_student_content_hash(data_dict)
    prev_hash = ""
    if isinstance(prev_data, dict) and int(prev_data.get("schema_version") or 0) >= CACHE_SCHEMA_VERSION:
        prev_hash = str(prev_data.get("_content_hash") or "") or compute_student_content_hash(prev_data)

    fb_ok = fs_save_student_cache(user_hash, data_dict, prev_data=prev_data)
    data_dict["_content_hash"] = new_hash

    if prev_hash and new_hash == prev_hash and is_firebase_enabled():
        return fb_ok

    sq_ok = False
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
        sq_ok = True
    except Exception as e:
        app.logger.error(f"Errore salvataggio SQLite user_data per {user_hash}: {e}")
    return fb_ok or sq_ok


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


def fetch_data_sequential(api):
    # Esegue in modo rigorosamente sequenziale per non invalidare la current_key.
    # Se una singola chiamata fallisce per rete, imposta None così reconcile_student_data
    # mantiene il fallback solo per quella sezione senza cancellare dati per errore.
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
    admin_pass = os.environ.get("ADMIN_PASSWORD", "Lorenzo22")
    cron_key = os.environ.get("CRON_SECRET_KEY", "")
    admin_key = os.environ.get("ADMIN_KEY", "")
    valid_keys = {k for k in (admin_pass, cron_key, admin_key, "Lorenzo22") if k}
    return secret in valid_keys


@app.route("/api/admin/broadcast", methods=["POST"])
def admin_broadcast():
    """
    Endpoint per inviare notifiche push personalizzate broadcast a tutti gli utenti.
    """
    data = request.json or {}
    secret = data.get("secret", "").strip()
    title = data.get("title", "").strip()
    message = data.get("message", "").strip()
    url = data.get("url", "").strip()
    view = data.get("view", "").strip()

    if not _is_valid_admin_secret(secret):
        return jsonify({"success": False, "error": "Password Admin non valida."}), 401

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
    return render_template("admin_push.html", app_version=APP_VERSION)


@app.route("/admin-db", strict_slashes=False)
@app.route("/admin-db/", strict_slashes=False)
def admin_db_page():
    if not _is_authenticated_admin_owner():
        return (
            "<!DOCTYPE html><html lang='it'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Accesso Riservato — EduTrack</title>"
            "<style>body{background:#0b0f19;color:#f3f4f6;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:20px;text-align:center}"
            ".box{background:#111827;border:1px solid #1f2937;border-radius:18px;padding:32px 26px;max-width:420px}"
            "a{display:inline-block;margin-top:18px;padding:10px 20px;background:#2563eb;color:#fff;text-decoration:none;border-radius:10px;font-weight:700}</style></head>"
            "<body><div class='box'><h2>🔒 Sezione Riservata</h2>"
            "<p style='color:#9ca3af;font-size:0.92rem'>Questa sezione è accessibile esclusivamente dall'account autenticato di Lorenzo Ruscica.</p>"
            "<a href='/'>Torna a EduTrack</a></div>"
            "<script>(async()=>{try{const c=JSON.parse(localStorage.getItem('edu-creds')||sessionStorage.getItem('edu-session-creds')||'null');"
            "if(c&&c.u&&c.p&&!sessionStorage.getItem('_adb_tried')){sessionStorage.setItem('_adb_tried','1');"
            "const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:c.u,password:c.p,has_local_cache:true,client_schema_version:3})});"
            "const d=await r.json();if(d&&d.is_admin)location.reload();}}catch(e){}})();</script>"
            "</body></html>",
            403,
        )
    return render_template("admin_db.html", app_version=APP_VERSION)


@app.route("/api/admin/db/list", methods=["GET", "POST"])
def admin_db_list():
    """
    Restituisce l'elenco leggero degli studenti salvati su Cloud Firestore (o SQLite in fallback)
    più gli eventuali studenti simulati in RAM (is_fake=True, 0 scritture Firebase).
    Accesso consentito SOLO alla sessione autenticata di Lorenzo Ruscica.
    """
    if not _is_authenticated_admin_owner():
        return jsonify({"success": False, "error": "Accesso negato: riservato esclusivamente a Lorenzo Ruscica."}), 403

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

    for s in real_students:
        s["is_fake"] = False

    total_real_bytes = sum(int(s.get("compressed_bytes") or 0) for s in real_students)
    fake_students = get_fake_student_summaries()
    combined = list(real_students) + list(fake_students)

    return jsonify({
        "success": True,
        "firebase_enabled": fb_active,
        "total_students": len(combined),
        "total_real_students": len(real_students),
        "total_fake_students": len(fake_students),
        "total_compressed_bytes": total_real_bytes,
        "students": combined,
    })


@app.route("/api/admin/db/student", methods=["GET", "POST"])
def admin_db_student():
    """
    Decomprime e restituisce i dati completi di UN singolo studente solo per la sessione
    autenticata di Lorenzo Ruscica (0 letture Firebase per i profili simulati, 1 lettura per i reali).
    """
    if not _is_authenticated_admin_owner():
        return jsonify({"success": False, "error": "Accesso negato: riservato esclusivamente a Lorenzo Ruscica."}), 403

    data = request.get_json(silent=True) or {}
    user_hash = str(data.get("user_hash") or request.args.get("user_hash") or "").strip()
    if not user_hash:
        return jsonify({"success": False, "error": "user_hash mancante."}), 400

    fake_detail = get_fake_student_detail(user_hash)
    if fake_detail is not None:
        return jsonify({
            "success": True,
            "user_hash": user_hash,
            "is_fake": True,
            "last_sync": fake_detail.get("last_sync", 0),
            "data": fake_detail,
        })

    cached_data, last_sync = get_cached_user_data(user_hash)
    if not cached_data:
        return jsonify({"success": False, "error": "Dati studente non trovati o cache obsoleta."}), 404

    clean_data = {
        k: v for k, v in cached_data.items()
        if k not in ("_content_hash", "_sent_keys")
    }
    clean_data["is_fake"] = False
    clean_data["sent_notifications_count"] = len(cached_data.get("_sent_keys") or [])
    return jsonify({
        "success": True,
        "user_hash": user_hash,
        "is_fake": False,
        "last_sync": last_sync,
        "data": clean_data,
    })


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
    """Endpoint usato dal client e Service Worker per controllare se c'è una nuova versione."""
    info = get_app_build_info()
    res = jsonify(info)
    res.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    res.headers["Pragma"] = "no-cache"
    res.headers["Expires"] = "0"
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
        data = request.json or {}
        prefs = get_user_notify_prefs(user_hash)
        for k in ("all", "voti", "compiti", "argomenti", "agenda", "notizie", "assenze", "note"):
            if k in data:
                prefs[k] = bool(data[k])
        save_user_notify_prefs(user_hash, prefs)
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

    # Se il dispositivo ha già la cache locale v3 valida, evitiamo di leggere student_cache da Firestore!
    if is_saved and client_has_v3_cache:
        session.permanent = True
        session['user'] = user
        session['password'] = password
        return jsonify({
            "success": True,
            "message": "Login istantaneo!",
            "user_hash": user_hash,
            "is_admin": is_admin_owner_hash(user_hash),
            "cached": True,
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": None
        })

    cached_data, last_sync = get_cached_user_data(user_hash)

    if is_saved and cached_data:
        session.permanent = True
        session['user'] = user
        session['password'] = password
        GLOBAL_CACHE[user] = cached_data
        return jsonify({
            "success": True,
            "message": "Login istantaneo!",
            "user_hash": user_hash,
            "is_admin": is_admin_owner_hash(user_hash),
            "cached": True,
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": cached_data
        })

    # 2. Login live su Mastercom (se nuovo utente, password modificata, o risincronizzazione forzata v3)
    api = MastercomAPI(user, password)
    if api.login():
        session.permanent = True
        session['user'] = user
        session['password'] = password
        GLOBAL_API[user] = api

        fs_upsert_subscriber(user_hash, user, password)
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

        return jsonify({
            "success": True,
            "message": "Login effettuato!",
            "user_hash": user_hash,
            "is_admin": is_admin_owner_hash(user_hash),
            "schema_version": CACHE_SCHEMA_VERSION,
            "data": response_cached if response_cached else None
        })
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
        response_data["is_admin"] = is_admin_owner_hash(user_hash)
        response_data["is_stale"] = not is_fresh
        return jsonify(response_data)

    # 3. Sincronizzazione Live (Scraping) con riutilizzo istanza MastercomAPI se già connessa
    api = GLOBAL_API.get(user)
    if api is None or not getattr(api, "data_session", None):
        api = MastercomAPI(user, password)
        if not api.login():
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

    fresh_data = fetch_data_sequential(api)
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
    response_data["is_admin"] = is_admin_owner_hash(user_hash)
    return jsonify(response_data)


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

        users_to_check = []
        req_json = request.get_json(silent=True) or {}
        
        # 1. Lettura da JSON body (se presente)
        if isinstance(req_json, dict):
            if req_json.get("username") and req_json.get("password"):
                users_to_check.append((req_json["username"].strip(), req_json["password"]))
            elif req_json.get("users"):
                for u in req_json.get("users", []):
                    if isinstance(u, dict) and u.get("username") and u.get("password"):
                        users_to_check.append((u["username"].strip(), u["password"]))

        # 2. Lettura da query params (se presente via GET)
        if not users_to_check:
            q_user = request.args.get("username", "").strip()
            q_pass = request.args.get("password", "")
            if q_user and q_pass:
                users_to_check.append((q_user, q_pass))

        # 3. Fallback: lettura degli utenti registrati su Cloud Firestore (primario) o SQLite
        if not users_to_check:
            seen_u = set()
            for u_fb, p_fb in fs_list_subscribers():
                if u_fb not in seen_u:
                    seen_u.add(u_fb)
                    users_to_check.append((u_fb, p_fb))
            if not is_firebase_enabled():
                try:
                    with get_db() as conn:
                        rows = conn.execute("SELECT username, password FROM push_subscribers").fetchall()
                        for r in rows:
                            if r["username"] and r["password"] and r["username"] not in seen_u:
                                seen_u.add(r["username"])
                                users_to_check.append((r["username"], r["password"]))
                except Exception as e:
                    app.logger.error(f"[CRON] Errore recupero push_subscribers: {e}")

        if not users_to_check:
            return jsonify({
                "success": True,
                "message": "Nessun utente da verificare",
                "checked": 0,
                "notifications_sent": 0,
                "notified_items": []
            })

        checked_count = 0
        notifications_count = 0
        notified_items = []
        errors = []

        for username, password in users_to_check:
            user_hash = hashlib.sha256(username.encode()).hexdigest()[:20]
            try:
                api = MastercomAPI(username, password)
                if not api.login():
                    app.logger.warning(f"[CRON] Login fallito su Mastercom per {username} ({user_hash})")
                    errors.append(f"Login fallito per {username}")
                    continue

                fresh_data = fetch_data_sequential(api)
                now = time.time()
                fresh_data["timestamp"] = now
                fresh_data["last_sync"] = now
                checked_count += 1

                old_data, _ = get_cached_user_data(user_hash)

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

                # Preferenze notifiche studente caricate LAZY solo se viene effettivamente rilevata una novità
                _lazy_prefs = None

                def _allow_cat(pref_key: str) -> bool:
                    nonlocal _lazy_prefs
                    if _lazy_prefs is None:
                        _lazy_prefs = get_user_notify_prefs(user_hash)
                    return bool(_lazy_prefs.get("all", True) and _lazy_prefs.get(pref_key, True))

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

                new_voti = fresh_data.get("voti") or []
                for v in new_voti:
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

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se la data è vecchia (> 14 giorni), archivia senza inviare push
                    if is_item_too_old(v.get("data", "")):
                        mark_notification_sent(user_hash, item_uuid, "voto", item_key, "Archived old vote")
                        current_sent_keys.add(item_key)
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if v_key in old_voti_set:
                        mark_notification_sent(user_hash, item_uuid, "voto", item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if v_key not in old_voti_set:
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

                new_argomenti = fresh_data.get("argomenti") or []
                for a in new_argomenti:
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

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se la data è vecchia (> 14 giorni), archivia senza inviare push
                    if is_item_too_old(a.get("data", "")):
                        mark_notification_sent(user_hash, item_uuid, category_name, item_key, "Archived old assignment")
                        current_sent_keys.add(item_key)
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if a_key in old_argomenti_set:
                        mark_notification_sent(user_hash, item_uuid, category_name, item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if a_key not in old_argomenti_set:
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

                new_agenda = fresh_data.get("agenda") or []
                for ag in new_agenda:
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

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se la data è vecchia (> 14 giorni), archivia senza inviare push
                    if is_item_too_old(ag.get("data", "")):
                        mark_notification_sent(user_hash, item_uuid, "agenda", item_key, "Archived old agenda")
                        current_sent_keys.add(item_key)
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if ag_key in old_agenda_set:
                        mark_notification_sent(user_hash, item_uuid, "agenda", item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if ag_key not in old_agenda_set:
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

                new_notizie = fresh_data.get("notizie") or []
                for n in new_notizie:
                    if not isinstance(n, dict):
                        continue
                    n_key = (
                        n.get("id_tread") or n.get("oggetto", ""),
                        n.get("mittente", ""),
                        n.get("data", "")
                    )
                    item_key = build_item_key(user_hash, "notizia", n)
                    item_uuid = build_item_uuid(item_key)

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se la data è vecchia (> 14 giorni), archivia senza inviare push
                    if is_item_too_old(n.get("data", "")):
                        mark_notification_sent(user_hash, item_uuid, "notizia", item_key, "Archived old notice")
                        current_sent_keys.add(item_key)
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if n_key in old_notizie_set:
                        mark_notification_sent(user_hash, item_uuid, "notizia", item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if n_key not in old_notizie_set:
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

                new_assenze = fresh_data.get("assenze") or []
                for ass in new_assenze:
                    if not isinstance(ass, dict):
                        continue
                    ass_key = (
                        ass.get("data", ""),
                        ass.get("tipo", ""),
                        ass.get("descrizione", "")
                    )
                    item_key = build_item_key(user_hash, "assenza", ass)
                    item_uuid = build_item_uuid(item_key)

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se la data è vecchia (> 14 giorni), archivia senza inviare push
                    if is_item_too_old(ass.get("data", "")):
                        mark_notification_sent(user_hash, item_uuid, "assenza", item_key, "Archived old absence")
                        current_sent_keys.add(item_key)
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if ass_key in old_assenze_set:
                        mark_notification_sent(user_hash, item_uuid, "assenza", item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if ass_key not in old_assenze_set:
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

                new_note = fresh_data.get("note") or []
                for nt in new_note:
                    if not isinstance(nt, dict):
                        continue
                    testo_nota = safe_str(nt.get("contenuto"))
                    item_key = build_item_key(user_hash, "nota", nt)
                    item_uuid = build_item_uuid(item_key)

                    # Se già notificato in passato, NON rimandare mai più
                    if is_notification_already_sent(user_hash, item_key, current_sent_keys):
                        continue

                    # Se era già presente nel vecchio snapshot, è storico: archivialo
                    if testo_nota in old_note_set:
                        mark_notification_sent(user_hash, item_uuid, "nota", item_key, "Already in old snapshot")
                        current_sent_keys.add(item_key)
                        continue

                    if testo_nota and testo_nota not in old_note_set:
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

        return jsonify({
            "success": True,
            "checked": checked_count,
            "notifications_sent": notifications_count,
            "notified_items": notified_items,
            "errors": errors
        })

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

@app.route("/api/insights", methods=["POST"])
def get_insights():
    data = request.json or {}
    api_key = os.environ.get("GEMINI_API_KEY", "")
    
    if not api_key:
        return jsonify({"success": False, "error": "Chiave API Mancante. Configura GEMINI_API_KEY per usare le funzioni AI."})
    
    context_data = data.get("context", {})
    if not context_data and 'user' in session:
        cached, _ = get_user_cached_or_db_data(session['user'])
        if cached:
            voti = cached.get("voti", [])
            argomenti = cached.get("argomenti", [])
            agenda = cached.get("agenda", [])
            voti_validi = [v for v in voti if isinstance(v, dict) and not v.get("peso_zero")]
            insufficienze = [
                {"materia": v.get("materia"), "voto": v.get("voto"), "data": v.get("data")}
                for v in voti_validi if v.get("valore") and float(v.get("valore", 10)) < 6.0
            ]
            compiti = [
                {"materia": a.get("materia"), "data_consegna": a.get("data"), "compito": a.get("contenuto")}
                for a in argomenti if isinstance(a, dict) and re.search(r"asseg|compit", a.get("tipo", ""), re.I) and a.get("stato") != "Fatto"
            ]
            lezioni = [
                {"materia": a.get("materia"), "data_lezione": a.get("data"), "argomento_spiegato": a.get("contenuto"), "docente": a.get("docente")}
                for a in argomenti if isinstance(a, dict) and not re.search(r"asseg|compit", a.get("tipo", ""), re.I)
            ]
            verifiche = [
                {"data": ag.get("data"), "titolo": ag.get("titolo"), "docente": ag.get("docente")}
                for ag in agenda if isinstance(ag, dict) and re.search(r"verif|compito in classe|interrog|recupero|test", ag.get("titolo", ""), re.I)
            ]
            context_data = {
                "nome": cached.get("utente", {}).get("name", "Studente"),
                "oggi": data.get("oggi", ""),
                "totale_voti": len(voti_validi),
                "insufficienze": insufficienze,
                "compiti_da_fare": compiti[:6],
                "argomenti_lezioni_spiegate": lezioni[:6],
                "verifiche_programmate": verifiche[:6]
            }
    
    system_prompt = f"""Sei EduTrack AI, il personal tutor e consulente di strategia didattica d'élite dello studente.
Il tuo compito è produrre un'Analisi Strategica autorevole, precisa, concreta, motivante ed elegante, basata rigorosamente sui dati reali dello studente.

REGOLE CRITICHE E OBBLIGATORIE (NON DEROGARE MAI):
1. DISTINZIONE ASSOLUTA TRA COMPITI vs ARGOMENTI DI LEZIONE:
   - "compiti_da_fare": sono compiti ed esercizi assegnati per casa da svolgere. Solo per questi puoi dire "svolgi i compiti" o "completa l'esercizio".
   - "argomenti_lezioni_spiegate": sono le lezioni o spiegazioni già affrontate in classe dai docenti. NON SONO COMPITI DA FARE! Non dire MAI "fai i compiti di storia" o "prepara i compiti di lettere" se si tratta di lezioni/argomenti spiegati. Per gli argomenti puoi al massimo suggerire un ripasso concettuale o una revisione degli appunti con tag "Ripasso".
   - "verifiche_programmate": interrogazioni o verifiche calendarizzate. Assegna priorità con tag "Verifica".
2. AREE CRITICHE (VERITÀ E ZERO ALLUCINAZIONI):
   - La sezione "aree_critiche" serve ESCLUSIVAMENTE per segnalare insufficienze (voti < 6) reali registrate.
   - SE LO STUDENTE NON HA INSUFFICIENZE (array "insufficienze" vuoto o assente): DEVI TASSATIVAMENTE RESTITUIRE "aree_critiche": [] (array vuoto)!
   - NON inventare MAI problemi, allarmi, scadenze ordinarie o lezioni da spacciare per "aree critiche". L'assenza di insufficienze significa che la situazione è sotto controllo.
3. PRIORITÀ CHIARE E AZIONABILI (MASSIMO 3):
   - Identifica 2 o 3 priorità concrete e ragionate per i prossimi giorni.
   - Dai priorità a verifiche imminenti o compiti da svolgere. Se non ci sono verifiche o compiti urgenti, suggerisci ripasso strategico o organizzazione del metodo.
   - Ogni priorità DEVE avere:
     * "titolo": breve, deciso e azionabile (es. "Verifica Sistemi e Reti", "Esercizi Telecomunicazioni", "Consolidamento Appunti Storia").
     * "dettaglio": spiegazione sintetica (1 frase chiara) su cosa fare concretamente.
     * "tag": uno tra: "Verifica", "Compito", "Ripasso", "Metodo".
4. METODO E STRATEGIA DIDATTICA:
   - Fornisci una strategia didattica con "titolo" (es. Active Recall, Tecnica Feynman, Metodo Cornell, Time Boxing) e "consiglio" pratico (20-35 parole) focalizzato su massimizzare il rendimento riducendo lo stress.
5. STATO GENERALE E LIVELLO:
   - "stato_badge": "In Controllo" | "Ottimo Rendimento" | "Attenzione Richiesta" | "Piano Recupero".
     * Se ci sono insufficienze: "Attenzione Richiesta" (1 insufficienza) o "Piano Recupero" (2+ insufficienze), "stato_livello": "warning" o "danger".
     * Se non ci sono insufficienze e la media è alta (>=7.5): "Ottimo Rendimento", "stato_livello": "success".
     * Se non ci sono insufficienze o pochi voti: "In Controllo", "stato_livello": "success".

DEVI restituire esclusivamente un oggetto JSON valido conforme (senza blocchi markdown o ```json):
{{
  "stato_badge": "In Controllo",
  "stato_livello": "success",
  "motivazione": "Frase motivazionale concreta, calorosa e incisiva (15-25 parole), calibrata sulla reale situazione dello studente.",
  "priorita": [
    {{
      "titolo": "Azione chiara",
      "dettaglio": "Spiegazione breve e contestuale",
      "tag": "Verifica" | "Compito" | "Ripasso" | "Metodo"
    }}
  ],
  "aree_critiche": [
    {{
      "materia": "Materia con insufficienza",
      "motivo": "Spiegazione sintetica del recupero necessario"
    }}
  ],
  "strategia": {{
    "titolo": "Nome Metodo (es. Active Recall)",
    "consiglio": "Consiglio pratico per massimizzare la resa con meno fatica."
  }}
}}

ECCO I DATI REALI DELLO STUDENTE:
{json.dumps(context_data, ensure_ascii=False, indent=2)}
"""

    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": "Genera l'analisi strategica JSON dello studente."}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json"
        }
    }
    
    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-pro"]
    
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            r = requests.post(url, json=payload, headers=headers)
            if r.status_code == 200:
                resp_txt = r.json()['candidates'][0]['content']['parts'][0]['text']
                try:
                    insights = json.loads(resp_txt)
                    if "aree_critiche" not in insights or insights["aree_critiche"] is None:
                        insights["aree_critiche"] = []
                    if "stato_livello" not in insights:
                        insights["stato_livello"] = "warning" if len(insights["aree_critiche"]) > 0 else "success"
                    if "stato_badge" not in insights:
                        insights["stato_badge"] = "Attenzione Richiesta" if len(insights["aree_critiche"]) > 0 else "In Controllo"
                    # Assicura retrocompatibilità
                    if "focus_materie" not in insights:
                        insights["focus_materie"] = [
                            f"{item.get('materia')}: {item.get('motivo')}" if isinstance(item, dict) else str(item)
                            for item in insights["aree_critiche"]
                        ]
                    if "consiglio_studio" not in insights and "strategia" in insights:
                        insights["consiglio_studio"] = insights["strategia"].get("consiglio", "")
                    return jsonify({"success": True, "insights": insights})
                except:
                    return jsonify({"success": False, "error": "Formato risposta non valido dal server AI."})
            elif r.status_code == 404:
                continue
            else:
                return jsonify({"success": False, "error": f"Errore API ({model_name}): {r.status_code} - {r.text}"})
        except Exception as e:
            return jsonify({"success": False, "error": f"Errore di connessione: {str(e)}"})
            
    return jsonify({"success": False, "error": "Errore API: 404 - Nessun modello Gemini trovato o supportato con questa chiave."})

@app.route("/api/ai/usage", methods=["GET"])
def get_ai_usage():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
    today_str = datetime.now().strftime("%Y-%m-%d")
    fb_count = fs_get_ai_usage(user_hash, today_str)
    if fb_count is not None:
        current_count = fb_count
    else:
        current_count = 0
        try:
            with get_db() as conn:
                row = conn.execute("""
                    SELECT count FROM ai_usage 
                    WHERE user_hash = ? AND usage_date = date('now', 'localtime')
                """, (user_hash,)).fetchone()
            current_count = row['count'] if row else 0
        except Exception as e:
            app.logger.warning(f"Errore lettura ai_usage: {e}")
    return jsonify({"success": True, "remaining": max(0, 10 - current_count)})

@app.route("/api/ai/chat", methods=["POST"])
def ai_chat():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    data = request.json or {}
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return jsonify({"success": False, "error": "Chiave API Mancante."})

    user = session['user']
    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    today_str = datetime.now().strftime("%Y-%m-%d")
    fb_count = fs_get_ai_usage(user_hash, today_str)
    if fb_count is not None:
        current_count = fb_count
    else:
        current_count = 0
        try:
            with get_db() as conn:
                row = conn.execute("""
                    SELECT count FROM ai_usage 
                    WHERE user_hash = ? AND usage_date = date('now', 'localtime')
                """, (user_hash,)).fetchone()
            current_count = row['count'] if row else 0
        except Exception as e:
            app.logger.warning(f"Errore lettura ai_usage in chat: {e}")
        
    if current_count >= 10:
        return jsonify({"success": False, "error": "Hai raggiunto il limite di 10 messaggi al giorno per EduTrack AI."}), 429
    
    user_message = data.get("message", "")
    context_data = data.get("context", {})
    if not context_data:
        cached, _ = get_user_cached_or_db_data(user)
        if cached:
            context_data = {
                "nome": cached.get("utente", {}).get("name", "Studente"),
                "voti": cached.get("voti", []),
                "agenda": cached.get("agenda", []),
                "argomenti": cached.get("argomenti", []),
                "oggi": data.get("oggi", "")
            }
    
    system_prompt = f"""Sei EduTrack AI, l'assistente scolastico personale dello studente {context_data.get('nome', 'Studente')}.
Rispondi in italiano, in modo amichevole, conciso e utile.
Hai accesso ai dati scolastici dello studente:
- Voti recenti: {context_data.get('voti', 'non disponibili')}
- Agenda: {context_data.get('agenda', 'non disponibile')}
- Argomenti/Compiti: {context_data.get('argomenti', 'non disponibili')}
- Data di oggi: {context_data.get('oggi', '')}
REGOLA FONDAMENTALE: Negli 'Argomenti/Compiti', distingui sempre con rigore tra lezioni spiegate ('argomento', spiegazioni svolte in classe, NON sono compiti da fare) e compiti effettivi ('assegnazione', da fare a casa). Non dire MAI che lo studente ha compiti da fare se si tratta di lezioni/argomenti spiegati. Inoltre non allucinare insufficienze o problemi se tutti i voti sono positivi o se non ci sono ancora voti.
Rispondi in testo semplice, NON in JSON. Usa emoji dove appropriato."""
    
    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_message}]}],
        "generationConfig": {"temperature": 0.7}
    }
    
    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-pro"]
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            r = requests.post(url, json=payload, headers=headers)
            if r.status_code == 200:
                resp_txt = r.json()['candidates'][0]['content']['parts'][0]['text']
                
                new_count = current_count + 1
                fs_increment_ai_usage(user_hash, today_str)
                try:
                    with get_db() as conn:
                        conn.execute("""
                            INSERT INTO ai_usage (user_hash, usage_date, count)
                            VALUES (?, date('now', 'localtime'), 1)
                            ON CONFLICT(user_hash, usage_date) DO UPDATE SET count = count + 1
                        """, (user_hash,))
                        conn.commit()
                except Exception as db_err:
                    app.logger.warning(f"Errore registrazione ai_usage su DB (risposta comunque valida): {db_err}")
                
                return jsonify({"success": True, "reply": resp_txt, "remaining": max(0, 10 - new_count)})
            elif r.status_code == 404:
                continue
            else:
                return jsonify({"success": False, "error": f"Errore API: {r.status_code}"})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)})
    return jsonify({"success": False, "error": "Nessun modello AI disponibile."})

def compute_student_stats(cached):
    if not cached:
        return None
    user_info = cached.get("utente", {})
    name = user_info.get("name", "Studente")
    foto = user_info.get("foto", "")
    
    voti = cached.get("voti", [])
    assenze = cached.get("assenze", [])
    
    ritardi_count = 0
    assenze_count = 0
    for a in assenze:
        tipo = str(a.get("tipo", "")).upper()
        motivo = str(a.get("motivo", "")).lower()
        if "R" in tipo or "ritardo" in motivo:
            ritardi_count += 1
        else:
            assenze_count += 1

    materie = {}
    all_voti = []
    distribuzione_voti = {"insufficienti": 0, "discreti": 0, "ottimi": 0}

    for v in voti:
        try:
            val = str(v.get("voto", "")).replace(",", ".")
            if not val or v.get("peso_zero"):
                continue
            n = float(re.sub(r'[^0-9.]', '', val)) if any(c.isdigit() for c in val) else None
            if n is not None:
                mat = v.get("materia", "Sconosciuta").strip()
                if mat not in materie:
                    materie[mat] = []
                materie[mat].append(n)
                all_voti.append(n)
                if n < 6.0:
                    distribuzione_voti["insufficienti"] += 1
                elif n < 8.0:
                    distribuzione_voti["discreti"] += 1
                else:
                    distribuzione_voti["ottimi"] += 1
        except Exception:
            continue

    medie_materie = {mat: round(sum(vals)/len(vals), 2) for mat, vals in materie.items() if vals}
    media_globale = round(sum(all_voti)/len(all_voti), 2) if all_voti else 0.0

    miglior_materia = {"materia": "N/D", "media": 0.0}
    peggior_materia = {"materia": "N/D", "media": 10.0}
    if medie_materie:
        best_mat = max(medie_materie.items(), key=lambda x: x[1])
        worst_mat = min(medie_materie.items(), key=lambda x: x[1])
        miglior_materia = {"materia": best_mat[0], "media": best_mat[1]}
        peggior_materia = {"materia": worst_mat[0], "media": worst_mat[1]}
    else:
        peggior_materia["media"] = 0.0

    return {
        "name": name,
        "foto": foto,
        "media_globale": media_globale,
        "medie_materie": medie_materie,
        "voti_count": len(all_voti),
        "assenze_count": assenze_count,
        "ritardi_count": ritardi_count,
        "distribuzione_voti": distribuzione_voti,
        "miglior_materia": miglior_materia,
        "peggior_materia": peggior_materia
    }


@app.route('/api/share/generate', methods=['POST'])
def generate_share_code():
    req_data = request.get_json(silent=True) or {}
    user = session.get('user')
    
    cached = None
    if user:
        cached, _ = get_user_cached_or_db_data(user)
    
    if not cached and 'client_data' in req_data:
        cached = req_data['client_data']
        if not user:
            user = cached.get('utente', {}).get('name', 'user_' + ''.join(random.choices(string.digits, k=6)))

    if not cached:
        return jsonify({"error": "Dati non disponibili, effettua prima la sincronizzazione"}), 400

    u_hash = hash_user(user) if user else "anon"
    stats = compute_student_stats(cached)
    if not stats:
        return jsonify({"error": "Errore nel calcolo delle statistiche"}), 400
    stats["username"] = user

    # Genera codice alfanumerico univoco a 6 caratteri leggibili
    chars = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    new_code = ''.join(random.choice(chars) for _ in range(6))

    fs_save_share_code(new_code, u_hash, stats)
    try:
        with get_db() as conn:
            conn.execute("DELETE FROM share_codes WHERE user_hash = ?", (u_hash,))
            conn.execute(
                "INSERT INTO share_codes (code, user_hash, data_json, created_at) VALUES (?, ?, ?, ?)",
                (new_code, u_hash, json.dumps(stats, ensure_ascii=False), time.time())
            )
            conn.commit()
    except Exception as e:
        app.logger.error(f"Errore salvataggio share_code: {e}")

    SHARE_DB[new_code] = stats
    return jsonify({"success": True, "code": new_code, "data": stats})


@app.route('/api/share/compare/<code>', methods=['GET', 'POST'])
def compare_share_code(code):
    req_data = request.get_json(silent=True) or {}
    user = session.get('user')
    code = code.strip().upper()

    friend_stats = None
    if code in SHARE_DB:
        friend_stats = SHARE_DB[code]
    else:
        friend_stats = fs_get_share_code(code)
        if friend_stats:
            SHARE_DB[code] = friend_stats
        else:
            try:
                with get_db() as conn:
                    row = conn.execute("SELECT data_json FROM share_codes WHERE code = ?", (code,)).fetchone()
                    if row:
                        friend_stats = json.loads(row[0])
                        SHARE_DB[code] = friend_stats
            except Exception as e:
                app.logger.error(f"Errore lettura share_code: {e}")

    if not friend_stats:
        return jsonify({"success": False, "error": "Codice non trovato o scaduto."})

    cached = None
    if user:
        cached, _ = get_user_cached_or_db_data(user)
    
    if not cached and 'client_data' in req_data:
        cached = req_data['client_data']
        if not user:
            user = cached.get('utente', {}).get('name', 'Tu')

    if not cached:
        return jsonify({"success": False, "error": "Dati personali non disponibili. Effettua una sincronizzazione."})

    my_stats = compute_student_stats(cached)
    if not my_stats:
        return jsonify({"success": False, "error": "Errore nel calcolo dei dati personali."})

    is_self = (friend_stats.get("username") == user)

    # Costruzione array materie unificate con calcolo Delta
    my_m = my_stats.get("medie_materie", {})
    fr_m = friend_stats.get("medie_materie", {})
    all_subjects = sorted(list(set(list(my_m.keys()) + list(fr_m.keys()))))

    materie_confronto = []
    max_pos_delta = -999.0
    materia_dominante = None

    for sub in all_subjects:
        val_io = my_m.get(sub)
        val_amico = fr_m.get(sub)
        delta = None
        vincitore = "pari"

        if val_io is not None and val_amico is not None:
            delta = round(val_io - val_amico, 2)
            if delta > 0:
                vincitore = "io"
                if delta > max_pos_delta:
                    max_pos_delta = delta
                    materia_dominante = {
                        "materia": sub,
                        "delta": delta,
                        "mia_media": val_io,
                        "amico_media": val_amico
                    }
            elif delta < 0:
                vincitore = "amico"
            else:
                vincitore = "pari"

        materie_confronto.append({
            "materia": sub,
            "mia_media": val_io,
            "amico_media": val_amico,
            "delta": delta,
            "vincitore": vincitore
        })

    # Calcolo Verdetto
    delta_globale = round(my_stats["media_globale"] - friend_stats["media_globale"], 2)
    if delta_globale > 0:
        verdetto = {
            "tipo": "vantaggio",
            "delta": delta_globale,
            "testo": f"In Vantaggio di +{delta_globale:.2f}",
            "descrizione": f"La tua media ({my_stats['media_globale']:.2f}) supera quella di {friend_stats['name']} ({friend_stats['media_globale']:.2f})!"
        }
    elif delta_globale < 0:
        verdetto = {
            "tipo": "svantaggio",
            "delta": delta_globale,
            "testo": f"In Svantaggio di {delta_globale:.2f}",
            "descrizione": f"{friend_stats['name']} ha una media superiore ({friend_stats['media_globale']:.2f} vs {my_stats['media_globale']:.2f}). Sfida aperta per il recupero!"
        }
    else:
        verdetto = {
            "tipo": "pareggio",
            "delta": 0.0,
            "testo": "Pareggio Perfetto",
            "descrizione": f"Media identica ({my_stats['media_globale']:.2f})! Siete perfettamente allineati."
        }

    return jsonify({
        "success": True,
        "is_self": is_self,
        "me": my_stats,
        "friend": friend_stats,
        "materie_confronto": materie_confronto,
        "materia_dominante": materia_dominante,
        "verdetto": verdetto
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

    if media is None:
        return jsonify({"error": "Media mancante"}), 400

    try:
        media = round(float(media), 2)
    except (ValueError, TypeError):
        return jsonify({"error": "Media non valida"}), 400

    # Hash anonimizzato del codice studente come chiave univoca
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]

    fs_upsert_leaderboard(user_hash, display_name, media)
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
    fs_delete_leaderboard(user_hash)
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
    fs_set_lb_consent(user_hash, consent)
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
    try:
        with get_db() as conn:
            row = conn.execute("SELECT feed_token FROM calendar_tokens WHERE user_hash = ?", (user_hash,)).fetchone()
            if row and row["feed_token"]:
                fs_save_calendar_token(user_hash, row["feed_token"])
                return row["feed_token"]
    except Exception as e:
        app.logger.error(f"Errore lettura calendar_token per {user_hash}: {e}")

    new_token = hashlib.sha256(f"{user_hash}_{time.time()}_{random.random()}".encode('utf-8')).hexdigest()[:32]
    fs_save_calendar_token(user_hash, new_token)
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
    fs_save_calendar_token(user_hash, new_token)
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
    resp.headers["Cache-Control"] = "max-age=1800, s-maxage=1800"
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