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
_FOTO_REF_SENTINEL = "__ref_utente_foto__"
_PUSH_CATEGORY_KEYS = ("voti", "compiti", "argomenti", "agenda", "notizie", "assenze", "note")

_firestore_client = None
_init_attempted = False
_cache_client_id = None
_LAST_SAVED_HASH: dict[str, str] = {}
_SUBSCRIBER_CACHE: dict[str, dict] = {}
_NOTIFY_PREFS_CACHE: dict[str, dict] = {}
_NOTIFY_PREFS_ALL_CACHE: dict = {"ts": 0.0, "loaded": False}
_SHARE_CODE_CACHE: dict[str, tuple[float, dict]] = {}
_USER_SHARE_META_CACHE: dict[str, dict] = {}
_POPUPS_CONFIG_CACHE: dict = {"ts": 0.0, "items": None}
_USER_SEEN_POPUPS_CACHE: dict[str, set[str]] = {}
_LOCAL_POPUPS_FALLBACK: dict = {"items": [], "seen": {}, "responses": {}}
_BANS_CONFIG_CACHE: dict = {"ts": 0.0, "map": None}
_LOCAL_BANS_FALLBACK: dict[str, dict] = {}
_ADMIN_LIST_CACHE: dict = {"ts": 0.0, "items": []}
_LEADERBOARD_CACHE: dict = {"ts": 0.0, "raw_items": None}
_WRAPPED_SNAPSHOT_CACHE: dict[str, dict] = {}
_CALENDAR_USER_TO_TOKEN: dict[str, str] = {}
_CALENDAR_TOKEN_TO_USER: dict[str, str] = {}


def _ensure_ram_caches_bound(db) -> None:
    """Azzera le cache in RAM se l'istanza del client Firestore cambia (es. nei test)."""
    global _cache_client_id
    cid = id(db) if db is not None else None
    if cid != _cache_client_id:
        _LAST_SAVED_HASH.clear()
        _SUBSCRIBER_CACHE.clear()
        _NOTIFY_PREFS_CACHE.clear()
        _NOTIFY_PREFS_ALL_CACHE["ts"] = 0.0
        _NOTIFY_PREFS_ALL_CACHE["loaded"] = False
        _SHARE_CODE_CACHE.clear()
        _USER_SHARE_META_CACHE.clear()
        _POPUPS_CONFIG_CACHE["ts"] = 0.0
        _POPUPS_CONFIG_CACHE["items"] = None
        _USER_SEEN_POPUPS_CACHE.clear()
        _BANS_CONFIG_CACHE["ts"] = 0.0
        _BANS_CONFIG_CACHE["map"] = None
        _ADMIN_LIST_CACHE["ts"] = 0.0
        _ADMIN_LIST_CACHE["items"] = []
        _LEADERBOARD_CACHE["ts"] = 0.0
        _LEADERBOARD_CACHE["raw_items"] = None
        _WRAPPED_SNAPSHOT_CACHE.clear()
        _CALENDAR_USER_TO_TOKEN.clear()
        _CALENDAR_TOKEN_TO_USER.clear()
        _cache_client_id = cid


def _compact_foto_for_hash(obj: dict | None) -> dict:
    """Evita di serializzare centinaia di KB di Data URI Base64 dentro json.dumps(sort_keys=True)."""
    if not isinstance(obj, dict) or not obj:
        return {}
    foto = obj.get("foto")
    if isinstance(foto, str) and len(foto) > 256:
        out = dict(obj)
        digest = hashlib.blake2b(foto.encode("utf-8"), digest_size=16).hexdigest()
        out["foto"] = f"__b64__:{len(foto)}:{digest}"
        return out
    return obj


def compute_student_content_hash(data_dict: dict) -> str:
    """
    Calcola un hash SHA-256 deterministico dei soli contenuti reali dello studente
    (escludendo campi volatili come timestamp/last_sync/source/is_stale), così da
    scrivere su Cloud Firestore SOLO quando qualcosa è davvero cambiato.
    """
    if not isinstance(data_dict, dict):
        return ""
    utente_obj = data_dict.get("utente") if isinstance(data_dict.get("utente"), dict) else {}
    badge_obj = data_dict.get("badge") if isinstance(data_dict.get("badge"), dict) else {}
    if badge_obj.get("foto") == _FOTO_REF_SENTINEL and utente_obj.get("foto"):
        badge_obj = dict(badge_obj)
        badge_obj["foto"] = utente_obj.get("foto")

    canonical = {
        "schema_version": int(data_dict.get("schema_version") or CACHE_SCHEMA_VERSION),
        "utente": _compact_foto_for_hash(utente_obj),
        "voti": data_dict.get("voti") or [],
        "agenda": data_dict.get("agenda") or [],
        "argomenti": data_dict.get("argomenti") or [],
        "assenze": data_dict.get("assenze") or [],
        "note": data_dict.get("note") or [],
        "notizie": data_dict.get("notizie") or [],
        "orario": data_dict.get("orario") or [],
        "corsi": data_dict.get("corsi") or [],
        "badge": _compact_foto_for_hash(badge_obj),
        "_sent_keys": sorted(set(data_dict.get("_sent_keys") or [])),
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def has_firebase_credentials_configured() -> bool:
    """Controllo istantaneo (zero import gRPC/firebase_admin) per sapere se Firebase è configurato."""
    if (
        os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
        or os.environ.get("FIREBASE_CREDENTIALS_JSON")
        or os.environ.get("FIRESTORE_EMULATOR_HOST")
    ):
        return True
    local_dir = os.path.dirname(os.path.abspath(__file__))
    for candidate in (
        os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", ""),
        os.path.join(local_dir, "firebase-service-account.json"),
    ):
        if candidate and os.path.isfile(candidate):
            return True
    return False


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

        # Ripristina trasparentemente badge.foto se deduplicata rispetto a utente.foto
        utente_d = data_dict.get("utente")
        badge_d = data_dict.get("badge")
        if isinstance(badge_d, dict) and badge_d.get("foto") == _FOTO_REF_SENTINEL:
            badge_d["foto"] = utente_d.get("foto") if isinstance(utente_d, dict) else None

        data_dict["schema_version"] = CACHE_SCHEMA_VERSION
        stored_hash = str(meta.get("content_hash") or "") or compute_student_content_hash(data_dict)
        data_dict["_content_hash"] = stored_hash
        _LAST_SAVED_HASH[user_hash] = stored_hash
        return data_dict, last_sync
    except Exception as exc:
        logger.error(f"[Firebase] Errore lettura student_cache/{user_hash}: {exc}")
        return None, 0


def fs_save_student_cache(
    user_hash: str,
    data_dict: dict,
    prev_data: dict | None = None,
    content_hash: str | None = None,
) -> bool:
    """
    Salva in modo atomico lo snapshot completo ed autorevole dello studente su Firestore,
    ma esegue la scrittura SOLO se il contenuto reale (content_hash) è cambiato.
    Deduplica inoltre badge.foto quando identica a utente.foto (dimezzando il payload Base64).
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

        new_hash = content_hash or compute_student_content_hash(data_dict)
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
        utente_p = payload.get("utente")
        badge_p = payload.get("badge")
        if (
            isinstance(utente_p, dict)
            and isinstance(badge_p, dict)
            and utente_p.get("foto")
            and badge_p.get("foto") == utente_p.get("foto")
        ):
            badge_compact = dict(badge_p)
            badge_compact["foto"] = _FOTO_REF_SENTINEL
            payload["badge"] = badge_compact

        raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        # level=3 è ~3x più veloce in Active CPU rispetto a level=6 su JSON+Base64 con <3% differenza dimensione
        compressed = zlib.compress(raw_bytes, level=3)

        student_name = ""
        if isinstance(utente_p, dict):
            student_name = str(utente_p.get("name") or "")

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


def fs_get_student_sync_timestamps() -> dict[str, float]:
    """
    Legge in 1 sola query leggera (field projection senza scaricare payload_zlib!)
    i timestamp last_sync degli studenti con schema_version valida, per evitare
    nel cron di risincronizzare account appena aggiornati.
    """
    db = get_firestore_client()
    if not db:
        return {}
    _ensure_ram_caches_bound(db)
    now = time.time()
    if _ADMIN_LIST_CACHE["items"] and (now - _ADMIN_LIST_CACHE["ts"]) < 60:
        return {
            str(it["user_hash"]): float(it.get("last_sync") or 0.0)
            for it in _ADMIN_LIST_CACHE["items"]
            if int(it.get("schema_version") or 0) >= CACHE_SCHEMA_VERSION and it.get("user_hash")
        }
    try:
        col = db.collection("student_cache")
        fields = ["user_hash", "last_sync", "schema_version"]
        query = col.select(fields) if hasattr(col, "select") else col
        out: dict[str, float] = {}
        for doc in query.stream():
            d = doc.to_dict() or {}
            if int(d.get("schema_version") or 0) >= CACHE_SCHEMA_VERSION:
                uh = str(d.get("user_hash") or doc.id)
                out[uh] = float(d.get("last_sync") or 0.0)
        return out
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura timestamp student_cache: {exc}")
        return {}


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


def fs_get_all_notify_prefs_map(force_refresh: bool = False) -> dict[str, dict]:
    """
    Carica in 1 sola query leggera tutte le preferenze notifiche da user_notify_prefs
    (con cache RAM di 120s), evitando N letture singole durante il cron e permettendo
    di filtrare subito chi ha disattivato o rifiutato le notifiche push.
    """
    db = get_firestore_client()
    if not db:
        return {}
    _ensure_ram_caches_bound(db)
    now = time.time()
    if (
        not force_refresh
        and _NOTIFY_PREFS_ALL_CACHE["loaded"]
        and (now - _NOTIFY_PREFS_ALL_CACHE["ts"]) < 120
    ):
        return {k: dict(v) for k, v in _NOTIFY_PREFS_CACHE.items() if v}

    try:
        out: dict[str, dict] = {}
        for doc in db.collection("user_notify_prefs").stream():
            d = doc.to_dict() or {}
            prefs = d.get("prefs")
            if isinstance(prefs, dict):
                uh = str(d.get("user_hash") or doc.id)
                clean = dict(prefs)
                _NOTIFY_PREFS_CACHE[uh] = clean
                out[uh] = dict(clean)
        _NOTIFY_PREFS_ALL_CACHE["ts"] = now
        _NOTIFY_PREFS_ALL_CACHE["loaded"] = True
        return out
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura batch user_notify_prefs: {exc}")
        return {k: dict(v) for k, v in _NOTIFY_PREFS_CACHE.items() if v}


def is_push_enabled_for_prefs(prefs: dict | None) -> bool:
    """
    Determina se uno studente deve essere controllato dal job delle notifiche push:
    - Se non ha mai salvato preferenze (None / {}), solo gli utenti legacy potrebbero averle,
      ma se ha chiuso/rifiutato il prompt (prompt_dismissed=True senza prompt_accepted=True),
      oppure ha disattivato l'interruttore generale (all=False) o tutte le categorie,
      lo saltiamo PRIMA di effettuare qualsiasi login o scraping su Mastercom.
    """
    if not isinstance(prefs, dict) or not prefs:
        return True
    if prefs.get("all") is False:
        return False
    if prefs.get("prompt_dismissed") is True and not prefs.get("prompt_accepted"):
        return False
    if any(k in prefs for k in _PUSH_CATEGORY_KEYS):
        if not any(bool(prefs.get(k, True)) for k in _PUSH_CATEGORY_KEYS):
            return False
    return True


# Nota: le chiavi delle notifiche già inviate (_sent_keys) sono incluse direttamente
# nel singolo documento compresso student_cache/{user_hash}, evitando una collezione
# separata sent_notifications e centinaia di letture/scritture extra.


# ── Share Codes & Profilo Confronto 1v1 (share_codes/{code}, user_prefs/{user_hash}) ─

def fs_get_user_share_profile(user_hash: str) -> dict | None:
    """
    Recupera il codice sfida attivo, le opzioni privacy e la cronologia sfide
    dello studente dal singolo documento user_prefs/{user_hash} (con cache RAM).
    """
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    _ensure_ram_caches_bound(db)

    now = time.time()
    meta = _USER_SHARE_META_CACHE.get(user_hash)
    if meta is None:
        try:
            snap = db.collection("user_prefs").document(user_hash).get()
            d = (snap.to_dict() or {}) if snap.exists else {}
            meta = {
                "active_code": (str(d.get("active_share_code") or "").strip().upper() or None),
                "created_at": float(d.get("share_created_at") or 0.0),
                "expires_at": float(d.get("share_expires_at") or 0.0) if d.get("share_expires_at") else None,
                "hide_assenze": bool(d.get("share_hide_assenze", False)),
                "battle_history": list(d.get("battle_history") or [])[:8],
            }
            _USER_SHARE_META_CACHE[user_hash] = meta
        except Exception as exc:
            logger.warning(f"[Firebase] Errore lettura user_prefs/{user_hash}: {exc}")
            return None

    # Verifica scadenza codice attivo
    if meta.get("active_code") and meta.get("expires_at") and now > float(meta["expires_at"]):
        old_c = meta["active_code"]
        meta["active_code"] = None
        meta["expires_at"] = None
        _SHARE_CODE_CACHE.pop(old_c, None)
        try:
            batch = db.batch()
            batch.delete(db.collection("share_codes").document(old_c))
            batch.set(db.collection("user_prefs").document(user_hash), {
                "active_share_code": None,
                "share_expires_at": None,
            }, merge=True)
            batch.commit()
        except Exception:
            pass

    return {
        "active_code": meta.get("active_code"),
        "created_at": meta.get("created_at"),
        "expires_at": meta.get("expires_at"),
        "hide_assenze": bool(meta.get("hide_assenze", False)),
        "battle_history": [dict(x) for x in (meta.get("battle_history") or [])[:8]],
    }


def fs_save_share_code(
    code: str,
    user_hash: str,
    stats: dict,
    expires_at: float | None = None,
    hide_assenze: bool = False,
) -> bool:
    """
    Salva il nuovo codice sfida su share_codes/{code}, rimuovendo in modo atomico
    l'eventuale codice precedente dello stesso studente così da evitare documenti orfani.
    """
    db = get_firestore_client()
    if not db or not code or not user_hash or not isinstance(stats, dict):
        return False
    _ensure_ram_caches_bound(db)

    clean_code = code.strip().upper()
    now = time.time()
    prev_profile = fs_get_user_share_profile(user_hash) or {}
    old_code = prev_profile.get("active_code")
    history = prev_profile.get("battle_history") or []

    doc_data = {
        "code": clean_code,
        "user_hash": user_hash,
        "stats": stats,
        "hide_assenze": bool(hide_assenze),
        "created_at": now,
        "expires_at": float(expires_at) if expires_at else None,
        "updated_at": datetime.utcnow().isoformat() + "Z",
    }

    try:
        batch = db.batch()
        if old_code and old_code != clean_code:
            batch.delete(db.collection("share_codes").document(old_code))
            _SHARE_CODE_CACHE.pop(old_code, None)

        batch.set(db.collection("share_codes").document(clean_code), doc_data)
        batch.set(db.collection("user_prefs").document(user_hash), {
            "user_hash": user_hash,
            "active_share_code": clean_code,
            "share_created_at": now,
            "share_expires_at": float(expires_at) if expires_at else None,
            "share_hide_assenze": bool(hide_assenze),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        batch.commit()

        _SHARE_CODE_CACHE[clean_code] = (now, doc_data)
        _USER_SHARE_META_CACHE[user_hash] = {
            "active_code": clean_code,
            "created_at": now,
            "expires_at": float(expires_at) if expires_at else None,
            "hide_assenze": bool(hide_assenze),
            "battle_history": history[:8],
        }
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio share_codes/{clean_code}: {exc}")
        return False


def fs_get_share_code_doc(code: str) -> dict | None:
    """
    Restituisce il documento completo share_codes/{code} verificando eventuale scadenza.
    """
    db = get_firestore_client()
    if not db or not code:
        return None
    _ensure_ram_caches_bound(db)

    clean_code = code.strip().upper()
    now = time.time()

    cached_entry = _SHARE_CODE_CACHE.get(clean_code)
    if cached_entry and (now - cached_entry[0]) < 120:
        doc = cached_entry[1]
        exp = doc.get("expires_at")
        if exp and now > float(exp):
            _SHARE_CODE_CACHE.pop(clean_code, None)
            return None
        return dict(doc)

    try:
        snap = db.collection("share_codes").document(clean_code).get()
        if not snap.exists:
            return None
        d = snap.to_dict() or {}
        exp = d.get("expires_at")
        if exp and now > float(exp):
            try:
                db.collection("share_codes").document(clean_code).delete()
            except Exception:
                pass
            _SHARE_CODE_CACHE.pop(clean_code, None)
            return None
        _SHARE_CODE_CACHE[clean_code] = (now, d)
        return dict(d)
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura share_codes/{clean_code}: {exc}")
        return None


def fs_get_share_code(code: str) -> dict | None:
    doc = fs_get_share_code_doc(code)
    return doc.get("stats") if isinstance(doc, dict) else None


def fs_revoke_share_code(user_hash: str) -> str | None:
    """Revoca immediatamente il codice attivo dello studente."""
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    _ensure_ram_caches_bound(db)

    prof = fs_get_user_share_profile(user_hash) or {}
    old_code = prof.get("active_code")
    try:
        batch = db.batch()
        if old_code:
            batch.delete(db.collection("share_codes").document(old_code))
            _SHARE_CODE_CACHE.pop(old_code, None)
        batch.set(db.collection("user_prefs").document(user_hash), {
            "active_share_code": None,
            "share_expires_at": None,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        batch.commit()
        if user_hash in _USER_SHARE_META_CACHE:
            _USER_SHARE_META_CACHE[user_hash]["active_code"] = None
            _USER_SHARE_META_CACHE[user_hash]["expires_at"] = None
        return old_code
    except Exception as exc:
        logger.error(f"[Firebase] Errore revoca share_code per {user_hash}: {exc}")
        return None


def fs_update_share_privacy(user_hash: str, hide_assenze: bool) -> bool:
    """Aggiorna l'impostazione Nascondi Assenze sul profilo e sul codice attivo."""
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    _ensure_ram_caches_bound(db)

    prof = fs_get_user_share_profile(user_hash) or {}
    active_code = prof.get("active_code")
    try:
        batch = db.batch()
        batch.set(db.collection("user_prefs").document(user_hash), {
            "share_hide_assenze": bool(hide_assenze),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        if active_code:
            batch.set(db.collection("share_codes").document(active_code), {
                "hide_assenze": bool(hide_assenze),
                "updated_at": datetime.utcnow().isoformat() + "Z",
            }, merge=True)
            if active_code in _SHARE_CODE_CACHE:
                ts, doc = _SHARE_CODE_CACHE[active_code]
                doc = dict(doc)
                doc["hide_assenze"] = bool(hide_assenze)
                _SHARE_CODE_CACHE[active_code] = (ts, doc)
        batch.commit()
        if user_hash in _USER_SHARE_META_CACHE:
            _USER_SHARE_META_CACHE[user_hash]["hide_assenze"] = bool(hide_assenze)
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore aggiornamento privacy share per {user_hash}: {exc}")
        return False


def fs_record_battle_history(user_hash: str, entry: dict) -> list[dict]:
    """Salva l'ultima sfida nella cronologia dello studente (max 8 voci deduplicate per codice/nome)."""
    db = get_firestore_client()
    if not db or not user_hash or not isinstance(entry, dict):
        return []
    _ensure_ram_caches_bound(db)

    prof = fs_get_user_share_profile(user_hash) or {}
    existing = prof.get("battle_history") or []
    target_code = str(entry.get("code") or "").upper()
    filtered = [x for x in existing if str(x.get("code") or "").upper() != target_code]
    updated = [entry] + filtered
    updated = updated[:8]

    try:
        db.collection("user_prefs").document(user_hash).set({
            "user_hash": user_hash,
            "battle_history": updated,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        if user_hash in _USER_SHARE_META_CACHE:
            _USER_SHARE_META_CACHE[user_hash]["battle_history"] = updated
    except Exception as exc:
        logger.warning(f"[Firebase] Errore salvataggio battle_history/{user_hash}: {exc}")
    return updated


def fs_clear_battle_history(user_hash: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    _ensure_ram_caches_bound(db)
    try:
        db.collection("user_prefs").document(user_hash).set({
            "battle_history": [],
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        if user_hash in _USER_SHARE_META_CACHE:
            _USER_SHARE_META_CACHE[user_hash]["battle_history"] = []
        return True
    except Exception:
        return False


# ── Leaderboard & Consenso (leaderboard/{user_hash}, user_prefs/{user_hash}) ─

def fs_upsert_leaderboard(user_hash: str, display_name: str, media: float) -> bool:
    db = get_firestore_client()
    if not db or not user_hash:
        return False
    _ensure_ram_caches_bound(db)
    try:
        db.collection("leaderboard").document(user_hash).set({
            "user_hash": user_hash,
            "display_name": display_name,
            "media": float(media),
            "submitted_at": datetime.utcnow().isoformat() + "Z",
        })
        _LEADERBOARD_CACHE["ts"] = 0.0
        _LEADERBOARD_CACHE["raw_items"] = None
        return True
    except Exception:
        return False


def fs_get_leaderboard(user_hash: str) -> tuple[list[dict], dict | None] | None:
    db = get_firestore_client()
    if not db:
        return None
    _ensure_ram_caches_bound(db)
    try:
        now = time.time()
        if _LEADERBOARD_CACHE["raw_items"] is not None and (now - _LEADERBOARD_CACHE["ts"]) < 60:
            raw_items = _LEADERBOARD_CACHE["raw_items"]
        else:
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
            _LEADERBOARD_CACHE["ts"] = now
            _LEADERBOARD_CACHE["raw_items"] = raw_items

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
    _ensure_ram_caches_bound(db)
    try:
        db.collection("leaderboard").document(user_hash).delete()
        _LEADERBOARD_CACHE["ts"] = 0.0
        _LEADERBOARD_CACHE["raw_items"] = None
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
    _ensure_ram_caches_bound(db)
    if user_hash in _CALENDAR_USER_TO_TOKEN:
        return _CALENDAR_USER_TO_TOKEN[user_hash]
    try:
        snap = db.collection("calendar_tokens").document(user_hash).get()
        if snap.exists:
            tok = (snap.to_dict() or {}).get("feed_token")
            if tok:
                _CALENDAR_USER_TO_TOKEN[user_hash] = str(tok)
                _CALENDAR_TOKEN_TO_USER[str(tok)] = user_hash
                return str(tok)
    except Exception:
        pass
    return None


def fs_save_calendar_token(user_hash: str, feed_token: str) -> bool:
    db = get_firestore_client()
    if not db or not user_hash or not feed_token:
        return False
    _ensure_ram_caches_bound(db)
    try:
        old_tok = _CALENDAR_USER_TO_TOKEN.get(user_hash)
        db.collection("calendar_tokens").document(user_hash).set({
            "user_hash": user_hash,
            "feed_token": feed_token,
            "created_at": datetime.utcnow().isoformat() + "Z",
        })
        if old_tok and old_tok != feed_token:
            _CALENDAR_TOKEN_TO_USER.pop(old_tok, None)
        _CALENDAR_USER_TO_TOKEN[user_hash] = feed_token
        _CALENDAR_TOKEN_TO_USER[feed_token] = user_hash
        return True
    except Exception:
        return False


def fs_find_user_by_calendar_token(token: str) -> str | None:
    db = get_firestore_client()
    if not db or not token:
        return None
    _ensure_ram_caches_bound(db)
    if token in _CALENDAR_TOKEN_TO_USER:
        return _CALENDAR_TOKEN_TO_USER[token]
    try:
        from google.cloud.firestore_v1.base_query import FieldFilter
        docs = list(
            db.collection("calendar_tokens")
            .where(filter=FieldFilter("feed_token", "==", token))
            .limit(1)
            .stream()
        )
        if docs:
            uh = docs[0].id
            _CALENDAR_TOKEN_TO_USER[token] = uh
            _CALENDAR_USER_TO_TOKEN[uh] = token
            return uh
    except Exception:
        pass
    return None


# ── Admin Popups & Sondaggi One-Time (app_config/popups, admin_popup_responses/{id}) ─

def fs_list_popups(force_refresh: bool = False) -> list[dict]:
    """
    Legge la lista dei pop-up/sondaggi dal singolo documento leggero app_config/popups
    con cache in RAM di 180s per azzerare letture superflue su Firebase.
    """
    db = get_firestore_client()
    if not db:
        return [dict(x) for x in _LOCAL_POPUPS_FALLBACK["items"]]
    _ensure_ram_caches_bound(db)

    now = time.time()
    if not force_refresh and _POPUPS_CONFIG_CACHE["items"] is not None and (now - _POPUPS_CONFIG_CACHE["ts"]) < 180:
        return [dict(x) for x in _POPUPS_CONFIG_CACHE["items"]]

    try:
        snap = db.collection("app_config").document("popups").get()
        items = list((snap.to_dict() or {}).get("items") or []) if snap.exists else []
        items.sort(key=lambda x: float(x.get("created_at") or 0), reverse=True)
        _POPUPS_CONFIG_CACHE["ts"] = now
        _POPUPS_CONFIG_CACHE["items"] = items
        return [dict(x) for x in items]
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura app_config/popups: {exc}")
        return []


def _write_popups_list(items: list[dict]) -> bool:
    items_sorted = sorted(items, key=lambda x: float(x.get("created_at") or 0), reverse=True)[:30]
    db = get_firestore_client()
    if not db:
        _LOCAL_POPUPS_FALLBACK["items"] = items_sorted
        return True
    _ensure_ram_caches_bound(db)
    try:
        db.collection("app_config").document("popups").set({
            "items": items_sorted,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })
        _POPUPS_CONFIG_CACHE["ts"] = time.time()
        _POPUPS_CONFIG_CACHE["items"] = items_sorted
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio app_config/popups: {exc}")
        return False


def fs_save_popup(popup_obj: dict) -> bool:
    if not isinstance(popup_obj, dict) or not popup_obj.get("id"):
        return False
    items = [x for x in fs_list_popups(force_refresh=True) if x.get("id") != popup_obj["id"]]
    items.insert(0, dict(popup_obj))
    return _write_popups_list(items)


def fs_toggle_popup(popup_id: str, active: bool) -> bool:
    items = fs_list_popups(force_refresh=True)
    found = False
    for it in items:
        if it.get("id") == popup_id:
            it["active"] = bool(active)
            found = True
    return _write_popups_list(items) if found else False


def fs_delete_popup(popup_id: str) -> bool:
    items = [x for x in fs_list_popups(force_refresh=True) if x.get("id") != popup_id]
    ok = _write_popups_list(items)
    db = get_firestore_client()
    if db:
        try:
            db.collection("admin_popup_responses").document(popup_id).delete()
        except Exception:
            pass
    else:
        _LOCAL_POPUPS_FALLBACK["responses"].pop(popup_id, None)
    return ok


def _get_user_seen_popups(user_hash: str) -> set[str]:
    if not user_hash:
        return set()
    db = get_firestore_client()
    if not db:
        return set(_LOCAL_POPUPS_FALLBACK["seen"].get(user_hash, set()))
    _ensure_ram_caches_bound(db)

    if user_hash in _USER_SEEN_POPUPS_CACHE:
        return set(_USER_SEEN_POPUPS_CACHE[user_hash])

    try:
        snap = db.collection("user_prefs").document(user_hash).get()
        seen = set((snap.to_dict() or {}).get("seen_popups") or []) if snap.exists else set()
        _USER_SEEN_POPUPS_CACHE[user_hash] = seen
        return set(seen)
    except Exception:
        return set()


def fs_get_pending_popup_for_user(user_hash: str) -> dict | None:
    """
    Restituisce il primo pop-up attivo destinato allo studente ('all' o user_hash)
    che NON è ancora mai stato visto/chiuso. Zero letture su user_prefs se non ci
    sono pop-up attivi!
    """
    if not user_hash:
        return None
    all_popups = fs_list_popups(force_refresh=False)
    candidates = [
        p for p in all_popups
        if p.get("active") and p.get("target", "all") in ("all", user_hash)
    ]
    if not candidates:
        return None

    seen = _get_user_seen_popups(user_hash)
    for p in candidates:
        if p.get("id") not in seen:
            return dict(p)
    return None


def fs_mark_popup_seen(user_hash: str, popup_id: str, student_name: str = "") -> bool:
    """
    Registra in modo permanente che user_hash ha già visualizzato/chiuso popup_id,
    così non riapparirà mai più né facendo OK né saltando il sondaggio.
    """
    if not user_hash or not popup_id:
        return False
    db = get_firestore_client()
    if not db:
        _LOCAL_POPUPS_FALLBACK["seen"].setdefault(user_hash, set()).add(popup_id)
        r_doc = _LOCAL_POPUPS_FALLBACK["responses"].setdefault(popup_id, {"shown": {}, "answers": {}})
        r_doc["shown"][user_hash] = {"name": student_name or "Studente", "ts": int(time.time())}
        return True

    _ensure_ram_caches_bound(db)
    seen = _get_user_seen_popups(user_hash)
    seen.add(popup_id)
    _USER_SEEN_POPUPS_CACHE[user_hash] = seen

    try:
        batch = db.batch()
        batch.set(db.collection("user_prefs").document(user_hash), {
            "user_hash": user_hash,
            "seen_popups": sorted(seen)[-50:],
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        batch.set(db.collection("admin_popup_responses").document(popup_id), {
            "popup_id": popup_id,
            "shown": {
                user_hash: {
                    "name": student_name or "Studente",
                    "ts": int(time.time()),
                }
            },
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        batch.commit()
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio seen_popups/{user_hash}: {exc}")
        return False


def fs_submit_popup_response(user_hash: str, popup_id: str, answer: dict, student_name: str = "") -> bool:
    """Salva la risposta del sondaggio/form e garantisce anche il flag seen permanente."""
    if not user_hash or not popup_id or not isinstance(answer, dict):
        return False

    fs_mark_popup_seen(user_hash, popup_id, student_name=student_name)
    record = {
        "name": student_name or "Studente",
        "choice": answer.get("choice"),
        "choices": answer.get("choices"),
        "text": answer.get("text"),
        "rating": answer.get("rating"),
        "ts": int(time.time()),
    }

    db = get_firestore_client()
    if not db:
        r_doc = _LOCAL_POPUPS_FALLBACK["responses"].setdefault(popup_id, {"shown": {}, "answers": {}})
        r_doc["answers"][user_hash] = record
        return True

    try:
        db.collection("admin_popup_responses").document(popup_id).set({
            "popup_id": popup_id,
            "answers": {user_hash: record},
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }, merge=True)
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio risposta popup {popup_id}: {exc}")
        return False


def fs_get_popup_results(popup_id: str) -> dict:
    if not popup_id:
        return {"shown_count": 0, "answers_count": 0, "answers": [], "shown_only": []}

    db = get_firestore_client()
    if not db:
        raw = _LOCAL_POPUPS_FALLBACK["responses"].get(popup_id) or {}
    else:
        try:
            snap = db.collection("admin_popup_responses").document(popup_id).get()
            raw = (snap.to_dict() or {}) if snap.exists else {}
        except Exception:
            raw = {}

    shown_map = raw.get("shown") if isinstance(raw.get("shown"), dict) else {}
    ans_map = raw.get("answers") if isinstance(raw.get("answers"), dict) else {}

    answers_list = []
    for u_hash, rec in ans_map.items():
        if isinstance(rec, dict):
            item = dict(rec)
            item["user_hash"] = u_hash
            answers_list.append(item)
    answers_list.sort(key=lambda x: int(x.get("ts") or 0), reverse=True)

    shown_only = []
    for u_hash, s_rec in shown_map.items():
        if u_hash not in ans_map and isinstance(s_rec, dict):
            shown_only.append({
                "user_hash": u_hash,
                "name": s_rec.get("name") or "Studente",
                "ts": int(s_rec.get("ts") or 0),
            })
    shown_only.sort(key=lambda x: x["ts"], reverse=True)

    total_shown = len(set(shown_map.keys()) | set(ans_map.keys()))
    return {
        "shown_count": total_shown,
        "answers_count": len(answers_list),
        "skipped_count": max(0, total_shown - len(answers_list)),
        "answers": answers_list,
        "shown_only": shown_only,
    }


# ── Admin Ban Studenti (app_config/banned_users) ─────────────────────────────

def _filter_active_bans(raw_map: dict, now_ts: float | None = None) -> dict[str, dict]:
    now = now_ts if now_ts is not None else time.time()
    active: dict[str, dict] = {}
    if not isinstance(raw_map, dict):
        return active
    for u_hash, rec in raw_map.items():
        if not isinstance(rec, dict) or not u_hash:
            continue
        until = rec.get("until")
        if until is not None:
            try:
                if float(until) <= now:
                    continue
            except (TypeError, ValueError):
                pass
        active[str(u_hash)] = dict(rec)
    return active


def fs_list_bans(force_refresh: bool = False) -> dict[str, dict]:
    """
    Legge la mappa degli studenti bannati dal singolo documento app_config/banned_users
    con cache RAM di 25s per azzerare letture extra su ogni richiesta API.
    """
    now = time.time()
    db = get_firestore_client()
    if not db:
        cleaned = _filter_active_bans(_LOCAL_BANS_FALLBACK, now)
        _LOCAL_BANS_FALLBACK.clear()
        _LOCAL_BANS_FALLBACK.update(cleaned)
        return {k: dict(v) for k, v in cleaned.items()}

    _ensure_ram_caches_bound(db)
    if not force_refresh and _BANS_CONFIG_CACHE["map"] is not None and (now - _BANS_CONFIG_CACHE["ts"]) < 120:
        return _filter_active_bans(_BANS_CONFIG_CACHE["map"], now)

    try:
        snap = db.collection("app_config").document("banned_users").get()
        raw_users = (snap.to_dict() or {}).get("users") if snap.exists else {}
        active = _filter_active_bans(raw_users or {}, now)
        _BANS_CONFIG_CACHE["ts"] = now
        _BANS_CONFIG_CACHE["map"] = active
        return {k: dict(v) for k, v in active.items()}
    except Exception as exc:
        logger.warning(f"[Firebase] Errore lettura app_config/banned_users: {exc}")
        return _filter_active_bans(_BANS_CONFIG_CACHE["map"] or {}, now)


def _write_bans_map(users_map: dict[str, dict]) -> bool:
    cleaned = _filter_active_bans(users_map)
    db = get_firestore_client()
    if not db:
        _LOCAL_BANS_FALLBACK.clear()
        _LOCAL_BANS_FALLBACK.update(cleaned)
        return True
    _ensure_ram_caches_bound(db)
    try:
        db.collection("app_config").document("banned_users").set({
            "users": cleaned,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })
        _BANS_CONFIG_CACHE["ts"] = time.time()
        _BANS_CONFIG_CACHE["map"] = cleaned
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio app_config/banned_users: {exc}")
        return False


def fs_get_active_ban(user_hash: str) -> dict | None:
    if not user_hash:
        return None
    bans = fs_list_bans(force_refresh=False)
    rec = bans.get(user_hash)
    return dict(rec) if rec else None


def fs_ban_user(
    user_hash: str,
    student_name: str = "",
    reason: str = "",
    until: int | None = None,
) -> dict | None:
    if not user_hash:
        return None
    bans = fs_list_bans(force_refresh=True)
    record = {
        "user_hash": user_hash,
        "student_name": (student_name or "Studente").strip()[:80],
        "reason": (reason or "").strip()[:300],
        "until": int(until) if until is not None else None,
        "banned_at": int(time.time()),
    }
    bans[user_hash] = record
    if not _write_bans_map(bans):
        return None
    return dict(record)


def fs_unban_user(user_hash: str) -> bool:
    if not user_hash:
        return False
    bans = fs_list_bans(force_refresh=True)
    bans.pop(user_hash, None)
    return _write_bans_map(bans)


# ── EduTrack Wrapped Snapshots (wrapped_snapshots/{user_hash}) ───────────────

def _wrapped_year_key(school_year: str) -> str:
    return str(school_year or "").strip().replace("/", "_").replace(" ", "") or "default"


def fs_get_wrapped_snapshot(user_hash: str, school_year: str | None = None) -> dict | None:
    """
    Recupera lo snapshot verificato dell'Anno Wrapped dello studente da Firestore
    (collezione wrapped_snapshots/{user_hash}), con cache in RAM per evitare letture ripetute.
    """
    db = get_firestore_client()
    if not db or not user_hash:
        return None
    _ensure_ram_caches_bound(db)

    doc = _WRAPPED_SNAPSHOT_CACHE.get(user_hash)
    if doc is None:
        try:
            snap = db.collection("wrapped_snapshots").document(user_hash).get()
            doc = (snap.to_dict() or {}) if snap.exists else {}
            _WRAPPED_SNAPSHOT_CACHE[user_hash] = doc
        except Exception as exc:
            logger.warning(f"[Firebase] Errore lettura wrapped_snapshots/{user_hash}: {exc}")
            return None

    years = doc.get("years") if isinstance(doc, dict) else None
    if not isinstance(years, dict) or not years:
        return None

    if school_year:
        yk = _wrapped_year_key(school_year)
        entry = years.get(yk)
        return dict(entry) if isinstance(entry, dict) else None

    latest = doc.get("latest_year")
    if latest and isinstance(years.get(latest), dict):
        return dict(years[latest])
    # Fallback: prendi la chiave anno più recente ordinata alfabeticamente (es. 2025_2026)
    last_key = sorted(years.keys())[-1]
    entry = years.get(last_key)
    return dict(entry) if isinstance(entry, dict) else None


def fs_save_wrapped_snapshot(
    user_hash: str,
    school_year: str,
    payload: dict,
    data_hash: str,
) -> bool:
    """
    Salva lo snapshot verificato dell'Anno Wrapped su wrapped_snapshots/{user_hash},
    scrivendo su Firestore SOLO se il data_hash è effettivamente cambiato.
    """
    db = get_firestore_client()
    if not db or not user_hash or not isinstance(payload, dict):
        return False
    _ensure_ram_caches_bound(db)

    yk = _wrapped_year_key(school_year)
    existing_doc = _WRAPPED_SNAPSHOT_CACHE.get(user_hash)
    if existing_doc is None:
        try:
            snap = db.collection("wrapped_snapshots").document(user_hash).get()
            existing_doc = (snap.to_dict() or {}) if snap.exists else {}
            _WRAPPED_SNAPSHOT_CACHE[user_hash] = existing_doc
        except Exception:
            existing_doc = {}

    existing_years = dict(existing_doc.get("years") or {}) if isinstance(existing_doc, dict) else {}
    prev_entry = existing_years.get(yk)
    if isinstance(prev_entry, dict) and prev_entry.get("data_hash") == data_hash:
        return True

    # Rimuovi eventuale foto Base64 pesante dallo snapshot archiviato
    clean_payload = dict(payload)
    if isinstance(clean_payload.get("student"), dict):
        st = dict(clean_payload["student"])
        if isinstance(st.get("foto"), str) and len(st["foto"]) > 256:
            st["foto"] = ""
        clean_payload["student"] = st

    now_ts = time.time()
    entry = {
        "school_year": school_year,
        "data_hash": data_hash,
        "updated_at": now_ts,
        "payload": clean_payload,
    }
    existing_years[yk] = entry
    new_doc = {
        "user_hash": user_hash,
        "latest_year": yk,
        "years": existing_years,
        "updated_at": datetime.utcnow().isoformat() + "Z",
    }

    try:
        db.collection("wrapped_snapshots").document(user_hash).set(new_doc, merge=True)
        _WRAPPED_SNAPSHOT_CACHE[user_hash] = new_doc
        return True
    except Exception as exc:
        logger.error(f"[Firebase] Errore salvataggio wrapped_snapshots/{user_hash}: {exc}")
        return False
