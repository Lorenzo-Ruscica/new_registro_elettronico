"""
Cloud Firestore persistence layer for EduTrack.

Stores student snapshots (zlib-compressed to stay well under Firestore's 1 MiB
document limit with 1 read / 1 write per sync, writing ONLY when actual content
changes) and user metadata collections (push_subscribers, leaderboard,
user_prefs, user_notify_prefs, ai_usage, share_codes, calendar_tokens).
"""

import base64
import hashlib
import json
import logging
import os
import time
import zlib
from datetime import datetime

logger = logging.getLogger(__name__)

# Incrementare questa versione invalida automaticamente tutte le vecchie cache
# (sia su Firestore, sia su SQLite, sia su localStorage lato client), forzando
# una risincronizzazione pulita da Mastercom per TUTTI gli account.
CACHE_SCHEMA_VERSION = 3

DEFAULT_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "edutrack-agnelli-1127")
MAX_INLINE_BYTES = 850_000  # Sicurezza ben sotto il limite di 1,048,576 byte di Firestore

_firestore_client = None
_init_attempted = False
_cache_client_id = None
_LAST_SAVED_HASH: dict[str, str] = {}
_SUBSCRIBER_CACHE: dict[str, dict] = {}
_NOTIFY_PREFS_CACHE: dict[str, dict] = {}
_ADMIN_LIST_CACHE: dict = {"ts": 0.0, "items": []}


def _ensure_ram_caches_bound(db) -> None:
    """Azzera le cache in RAM se l'istanza del client Firestore cambia (es. nei test)."""
    global _cache_client_id
    cid = id(db) if db is not None else None
    if cid != _cache_client_id:
        _LAST_SAVED_HASH.clear()
        _SUBSCRIBER_CACHE.clear()
        _NOTIFY_PREFS_CACHE.clear()
        _ADMIN_LIST_CACHE["ts"] = 0.0
        _ADMIN_LIST_CACHE["items"] = []
        _cache_client_id = cid


def compute_student_content_hash(data_dict: dict) -> str:
    """
    Calcola un hash SHA-256 deterministico dei soli contenuti reali dello studente
    (escludendo campi volatili come timestamp/last_sync/source/is_stale), così da
    scrivere su Cloud Firestore SOLO quando qualcosa è davvero cambiato.
    """
    if not isinstance(data_dict, dict):
        return ""
    canonical = {
        "schema_version": int(data_dict.get("schema_version") or CACHE_SCHEMA_VERSION),
        "utente": data_dict.get("utente") or {},
        "voti": data_dict.get("voti") or [],
        "agenda": data_dict.get("agenda") or [],
        "argomenti": data_dict.get("argomenti") or [],
        "assenze": data_dict.get("assenze") or [],
        "note": data_dict.get("note") or [],
        "notizie": data_dict.get("notizie") or [],
        "orario": data_dict.get("orario") or [],
        "corsi": data_dict.get("corsi") or [],
        "badge": data_dict.get("badge") or {},
        "_sent_keys": sorted(set(data_dict.get("_sent_keys") or [])),
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_service_account_dict() -> dict | None:
    raw = (
        os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
        or os.environ.get("FIREBASE_CREDENTIALS_JSON")
        or ""
    ).strip()

    if raw:
        # 1. JSON diretto
        if raw.startswith("{"):
            try:
                return json.loads(raw)
            except Exception:
                # Gestisce eventuali \n doppiamente escapati nelle env var di Vercel
                try:
                    fixed = raw.replace("\\n", "\n")
                    return json.loads(fixed)
                except Exception as exc:
                    logger.error(f"[Firebase] Errore parsing FIREBASE_SERVICE_ACCOUNT_JSON: {exc}")
        else:
            # 2. JSON codificato in Base64
            try:
                decoded = base64.b64decode(raw).decode("utf-8")
                return json.loads(decoded)
            except Exception as exc:
                logger.error(f"[Firebase] Errore decodifica base64 FIREBASE_SERVICE_ACCOUNT_JSON: {exc}")

    # 3. File locale gitignored (sviluppo locale)
    local_dir = os.path.dirname(os.path.abspath(__file__))
    for candidate in (
        os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", ""),
        os.path.join(local_dir, "firebase-service-account.json"),
    ):
        if candidate and os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except Exception as exc:
                logger.error(f"[Firebase] Errore lettura file credenziali {candidate}: {exc}")

    return None


def get_firestore_client():
    """Restituisce l'istanza condivisa del client Cloud Firestore (o None se non configurato)."""
    global _firestore_client, _init_attempted
    if _firestore_client is not None:
        return _firestore_client
    if _init_attempted:
        return None

    _init_attempted = True
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        sa_dict = _load_service_account_dict()
        if not firebase_admin._apps:
            if sa_dict:
                if "private_key" in sa_dict and isinstance(sa_dict["private_key"], str):
                    sa_dict["private_key"] = sa_dict["private_key"].replace("\\n", "\n")
                cred = credentials.Certificate(sa_dict)
                project_id = sa_dict.get("project_id") or DEFAULT_PROJECT_ID
                firebase_admin.initialize_app(cred, {"projectId": project_id})
            elif os.environ.get("FIRESTORE_EMULATOR_HOST"):
                firebase_admin.initialize_app(options={"projectId": DEFAULT_PROJECT_ID})
            else:
                # Nessuna credenziale esplicita trovata
                logger.warning("[Firebase] FIREBASE_SERVICE_ACCOUNT_JSON non configurato; fallback SQLite attivo.")
                return None

        _firestore_client = firestore.client()
        logger.info("[Firebase] Cloud Firestore connesso con successo.")
        return _firestore_client
    except Exception as exc:
        logger.error(f"[Firebase] Inizializzazione Firestore fallita: {exc}")
        return None


def is_firebase_enabled() -> bool:
    return get_firestore_client() is not None


# ── Student Cache (student_cache/{user_hash}) ────────────────────────────────

def fs_get_student_cache(user_hash: str):
    """
    Legge lo snapshot dello studente da Firestore.
    Se schema_version < CACHE_SCHEMA_VERSION, restituisce (None, 0) forzando la risincronizzazione.
    """
    db = get_firestore_client()
    if not db or not user_hash:
        return None, 0
    _ensure_ram_caches_bound(db)
    try:
        doc_ref = db.collection("student_cache").document(user_hash)
        snap = doc_ref.get()
        if not snap.exists:
            return None, 0

        meta = snap.to_dict() or {}
        if int(meta.get("schema_version") or 0) < CACHE_SCHEMA_VERSION:
            logger.info(f"[Firebase] Cache obsoleta per {user_hash} (v{meta.get('schema_version')}), forzo risincronizzazione.")
            _LAST_SAVED_HASH.pop(user_hash, None)
            return None, 0

        encoding = meta.get("encoding", "zlib")
        last_sync = float(meta.get("last_sync") or 0)

        if encoding == "zlib":
            compressed = meta.get("payload_zlib")
            if not compressed:
                return None, 0
            raw_json = zlib.decompress(bytes(compressed)).decode("utf-8")
            data_dict = json.loads(raw_json)
        elif encoding == "zlib_chunked":
            chunk_count = int(meta.get("chunk_count") or 0)
            parts = []
            for idx in range(chunk_count):
                c_snap = doc_ref.collection("chunks").document(str(idx)).get()
                if not c_snap.exists:
                    return None, 0
                parts.append(bytes((c_snap.to_dict() or {}).get("data") or b""))
            raw_json = zlib.decompress(b"".join(parts)).decode("utf-8")
            data_dict = json.loads(raw_json)
        else:
            data_dict = meta.get("data")
            if not isinstance(data_dict, dict):
                return None, 0

        data_dict["schema_version"] = CACHE_SCHEMA_VERSION
        stored_hash = str(meta.get("content_hash") or "") or compute_student_content_hash(data_dict)
        data_dict["_content_hash"] = stored_hash
        _LAST_SAVED_HASH[user_hash] = stored_hash
        return data_dict, last_sync
    except Exception as exc:
        logger.error(f"[Firebase] Errore lettura student_cache/{user_hash}: {exc}")
        return None, 0


def fs_save_student_cache(user_hash: str, data_dict: dict, prev_data: dict | None = None) -> bool:
    """
    Salva in modo atomico lo snapshot completo ed autorevole dello studente su Firestore,
    ma esegue la scrittura SOLO se il contenuto reale (content_hash) è cambiato.
    """
    db = get_firestore_client()
    if not db or not user_hash or not isinstance(data_dict, dict):
        return False
    _ensure_ram_caches_bound(db)
    try:
        now = float(data_dict.get("last_sync") or time.time())
        data_dict["schema_version"] = CACHE_SCHEMA_VERSION
        data_dict["last_sync"] = now
        data_dict["timestamp"] = now

        new_hash = compute_student_content_hash(data_dict)
        prev_hash = _LAST_SAVED_HASH.get(user_hash, "")
        if (
            not prev_hash
            and isinstance(prev_data, dict)
            and int(prev_data.get("schema_version") or 0) >= CACHE_SCHEMA_VERSION
        ):
            prev_hash = str(prev_data.get("_content_hash") or "") or compute_student_content_hash(prev_data)

        if prev_hash and new_hash == prev_hash:
            data_dict["_content_hash"] = new_hash
            _LAST_SAVED_HASH[user_hash] = new_hash
            logger.debug(f"[Firebase] Nessuna modifica per {user_hash}, scrittura Firestore evitata.")
            return True

        payload = {k: v for k, v in data_dict.items() if k != "_content_hash"}
        raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        compressed = zlib.compress(raw_bytes, level=6)

        student_name = ""
        if isinstance(payload.get("utente"), dict):
            student_name = str(payload["utente"].get("name") or "")

        doc_ref = db.collection("student_cache").document(user_hash)
        if len(compressed) <= MAX_INLINE_BYTES:
            doc_ref.set({
                "user_hash": user_hash,
                "student_name": student_name,
                "schema_version": CACHE_SCHEMA_VERSION,
                "content_hash": new_hash,
                "last_sync": now,
                "updated_at": datetime.utcnow().isoformat() + "Z",
                "encoding": "zlib",
                "compressed_bytes": len(compressed),
                "payload_zlib": compressed,
            })
        else:
            chunks = [compressed[i:i + MAX_INLINE_BYTES] for i in range(0, len(compressed), MAX_INLINE_BYTES)]
            batch = db.batch()
            for idx, chunk in enumerate(chunks):
                c_ref = doc_ref.collection("chunks").document(str(idx))
                batch.set(c_ref, {"idx": idx, "data": chunk})
            batch.set(doc_ref, {
                "user_hash": user_hash,
                "student_name": student_name,
                "schema_version": CACHE_SCHEMA_VERSION,
                "content_hash": new_hash,
                "last_sync": now,
                "updated_at": datetime.utcnow().isoformat() + "Z",
                "encoding": "zlib_chunked",
                "chunk_count": len(chunks),
                "compressed_bytes": len(compressed),
            })
            batch.commit()

        data_dict["_content_hash"] = new_hash
        _LAST_SAVED_HASH[user_hash] = new_hash
        _ADMIN_LIST_CACHE["ts"] = 0.0
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio student_cache/{user_hash}: {exc}")
        return False


def fs_list_student_summaries(force_refresh: bool = False) -> list[dict]:
    """
    Restituisce i soli metadati leggeri degli studenti salvati in student_cache
    usando una field projection (.select) per NON scaricare payload_zlib sulla rete,
    con cache RAM di 60s per non appesantire mai Firebase. Zero scritture.
    """
    db = get_firestore_client()
    if not db:
        return []
    _ensure_ram_caches_bound(db)

    now = time.time()
    if not force_refresh and _ADMIN_LIST_CACHE["items"] and (now - _ADMIN_LIST_CACHE["ts"]) < 60:
        return list(_ADMIN_LIST_CACHE["items"])

    try:
        col = db.collection("student_cache")
        fields = [
            "user_hash",
            "student_name",
            "schema_version",
            "last_sync",
            "updated_at",
            "compressed_bytes",
            "encoding",
            "content_hash",
        ]
        query = col.select(fields) if hasattr(col, "select") else col
        items = []
        for doc in query.stream():
            d = doc.to_dict() or {}
            items.append({
                "user_hash": d.get("user_hash") or doc.id,
                "student_name": d.get("student_name") or "Studente",
                "schema_version": int(d.get("schema_version") or 0),
                "last_sync": float(d.get("last_sync") or 0),
                "updated_at": d.get("updated_at") or "",
                "compressed_bytes": int(d.get("compressed_bytes") or 0),
                "encoding": d.get("encoding") or "zlib",
                "content_hash": str(d.get("content_hash") or "")[:16],
            })
        items.sort(key=lambda x: x["last_sync"], reverse=True)
        _ADMIN_LIST_CACHE["ts"] = now
        _ADMIN_LIST_CACHE["items"] = items
        return list(items)
    except Exception as exc:
        logger.error(f"[Firebase] Errore lista metadati student_cache: {exc}")
        return []


# ── Credenziali / Sottoscrittori Push (push_subscribers/{user_hash}) ─────────

def fs_get_subscriber(user_hash: str) -> dict | None:
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    _ensure_ram_caches_bound(db)
    if user_hash in _SUBSCRIBER_CACHE:
        return dict(_SUBSCRIBER_CACHE[user_hash])
    try:
        snap = db.collection("push_subscribers").document(user_hash).get()
        if snap.exists:
            d = snap.to_dict() or {}
            _SUBSCRIBER_CACHE[user_hash] = d
            return dict(d)
        return None
    except Exception as exc:
        logger.error(f"[Firebase] Errore lettura push_subscribers/{user_hash}: {exc}")
        return None


def fs_upsert_subscriber(user_hash: str, username: str, password: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash or not username or not password:
        return False
    _ensure_ram_caches_bound(db)
    cached_sub = _SUBSCRIBER_CACHE.get(user_hash)
    if cached_sub and cached_sub.get("username") == username and cached_sub.get("password") == password:
        return True
    try:
        record = {
            "user_hash": user_hash,
            "username": username,
            "password": password,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        db.collection("push_subscribers").document(user_hash).set(record, merge=True)
        _SUBSCRIBER_CACHE[user_hash] = record
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio push_subscribers/{user_hash}: {exc}")
        return False


def fs_list_subscribers() -> list[tuple[str, str]]:
    db = get_firestore_client()
    if not db:
        return []
    _ensure_ram_caches_bound(db)
    try:
        out = []
        for doc in db.collection("push_subscribers").stream():
            d = doc.to_dict() or {}
            if d.get("username") and d.get("password"):
                _SUBSCRIBER_CACHE[doc.id] = d
                out.append((str(d["username"]).strip(), str(d["password"])))
        return out
    except Exception as exc:
        logger.error(f"[Firebase] Errore lista push_subscribers: {exc}")
        return []


# ── Preferenze Notifiche (user_notify_prefs/{user_hash}) ─────────────────────

def fs_get_notify_prefs(user_hash: str) -> dict | None:
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    _ensure_ram_caches_bound(db)
    if user_hash in _NOTIFY_PREFS_CACHE:
        cached = _NOTIFY_PREFS_CACHE[user_hash]
        return dict(cached) if cached else None
    try:
        snap = db.collection("user_notify_prefs").document(user_hash).get()
        if snap.exists:
            d = snap.to_dict() or {}
            if isinstance(d.get("prefs"), dict):
                _NOTIFY_PREFS_CACHE[user_hash] = dict(d["prefs"])
                return dict(d["prefs"])
        _NOTIFY_PREFS_CACHE[user_hash] = {}
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura user_notify_prefs/{user_hash}: {exc}")
    return None


def fs_save_notify_prefs(user_hash: str, prefs: dict) -> bool:
    db = get_firestore_client()
    if not db or not user_hash or not isinstance(prefs, dict):
        return False
    _ensure_ram_caches_bound(db)
    if _NOTIFY_PREFS_CACHE.get(user_hash) == prefs:
        return True
    try:
        clean_prefs = dict(prefs)
        db.collection("user_notify_prefs").document(user_hash).set({
            "user_hash": user_hash,
            "prefs": clean_prefs,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })
        _NOTIFY_PREFS_CACHE[user_hash] = clean_prefs
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio user_notify_prefs/{user_hash}: {exc}")
        return False


# Nota: le chiavi delle notifiche già inviate (_sent_keys) sono incluse direttamente
# nel singolo documento compresso student_cache/{user_hash}, evitando una collezione
# separata sent_notifications e centinaia di letture/scritture extra.


# ── Utilizzo AI Giornaliero (ai_usage/{user_hash}_{YYYY-MM-DD}) ──────────────

def fs_get_ai_usage(user_hash: str, usage_date: str) -> int | None:
    db = get_firestore_client()
    if not db or not user_hash or not usage_date:
        return None
    try:
        snap = db.collection("ai_usage").document(f"{user_hash}_{usage_date}").get()
        if snap.exists:
            return int((snap.to_dict() or {}).get("count") or 0)
        return 0
    except Exception:
        return None


def fs_increment_ai_usage(user_hash: str, usage_date: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash or not usage_date:
        return False
    try:
        from google.cloud import firestore as gc_firestore
        db.collection("ai_usage").document(f"{user_hash}_{usage_date}").set({
            "user_hash": user_hash,
            "usage_date": usage_date,
            "count": gc_firestore.Increment(1),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        return True
    except Exception:
        return False


# ── Share Codes Confronto 1v1 (share_codes/{code}) ───────────────────────────

def fs_save_share_code(code: str, user_hash: str, stats: dict) -> bool:
    db = get_firestore_client()
    if not db or not code or not isinstance(stats, dict):
        return False
    try:
        db.collection("share_codes").document(code.upper()).set({
            "code": code.upper(),
            "user_hash": user_hash,
            "stats": stats,
            "created_at": time.time(),
        })
        return True
    except Exception:
        return False


def fs_get_share_code(code: str) -> dict | None:
    db = get_firestore_client()
    if not db or not code:
        return None
    try:
        snap = db.collection("share_codes").document(code.upper()).get()
        if snap.exists:
            return (snap.to_dict() or {}).get("stats")
    except Exception:
        pass
    return None


# ── Leaderboard & Consenso (leaderboard/{user_hash}, user_prefs/{user_hash}) ─

def fs_upsert_leaderboard(user_hash: str, display_name: str, media: float) -> bool:
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    try:
        db.collection("leaderboard").document(user_hash).set({
            "user_hash": user_hash,
            "display_name": display_name,
            "media": float(media),
            "submitted_at": datetime.utcnow().isoformat() + "Z",
        })
        return True
    except Exception:
        return False


def fs_get_leaderboard(user_hash: str) -> tuple[list[dict], dict | None] | None:
    db = get_firestore_client()
    if not db:
        return None
    try:
        docs = list(db.collection("leaderboard").stream())
        raw_items = []
        for doc in docs:
            d = doc.to_dict() or {}
            if "media" in d:
                raw_items.append({
                    "user_hash": doc.id,
                    "name": d.get("display_name", "Studente"),
                    "media": float(d["media"]),
                })
        raw_items.sort(key=lambda x: x["media"], reverse=True)
        entries = []
        my_pos = None
        prev_media = None
        current_rank = 0
        for idx, item in enumerate(raw_items, start=1):
            if prev_media is None or item["media"] < prev_media:
                current_rank = idx
                prev_media = item["media"]
            entries.append({"rank": current_rank, "name": item["name"], "media": item["media"]})
            if item["user_hash"] == user_hash:
                my_pos = {"rank": current_rank, "media": item["media"]}
        return entries, my_pos
    except Exception:
        return None


def fs_delete_leaderboard(user_hash: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    try:
        db.collection("leaderboard").document(user_hash).delete()
        return True
    except Exception:
        return False


def fs_get_lb_consent(user_hash: str) -> tuple[bool, str | None]:
    db = get_firestore_client()
    if not db or not user_hash:
        return False, None
    try:
        snap = db.collection("user_prefs").document(user_hash).get()
        if snap.exists:
            return True, (snap.to_dict() or {}).get("lb_consent")
        return True, None
    except Exception:
        return False, None


def fs_set_lb_consent(user_hash: str, consent: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    try:
        db.collection("user_prefs").document(user_hash).set({
            "user_hash": user_hash,
            "lb_consent": consent,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        return True
    except Exception:
        return False


# ── Calendar Tokens (calendar_tokens/{user_hash}) ────────────────────────────

def fs_get_calendar_token(user_hash: str) -> str | None:
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    try:
        snap = db.collection("calendar_tokens").document(user_hash).get()
        if snap.exists:
            return (snap.to_dict() or {}).get("feed_token")
    except Exception:
        pass
    return None


def fs_save_calendar_token(user_hash: str, feed_token: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash or not feed_token:
        return False
    try:
        db.collection("calendar_tokens").document(user_hash).set({
            "user_hash": user_hash,
            "feed_token": feed_token,
            "created_at": datetime.utcnow().isoformat() + "Z",
        })
        return True
    except Exception:
        return False


def fs_find_user_by_calendar_token(token: str) -> str | None:
    db = get_firestore_client()
    if not db or not token:
        return None
    try:
        from google.cloud.firestore_v1.base_query import FieldFilter
        docs = list(
            db.collection("calendar_tokens")
            .where(filter=FieldFilter("feed_token", "==", token))
            .limit(1)
            .stream()
        )
        if docs:
            return docs[0].id
    except Exception:
        pass
    return None
