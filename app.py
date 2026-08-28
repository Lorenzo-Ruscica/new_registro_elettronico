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
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

try:
    # pyrefly: ignore [missing-import]
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")

# Versione app: usa il commit SHA di Vercel (aggiornato ad ogni git push)
# Fallback su un timestamp fisso solo in sviluppo locale
APP_VERSION = "v1.0.0"

GLOBAL_CACHE = {}
CACHE_DURATION = int(os.environ.get("CACHE_DURATION", 7200)) # 2 ore (7200 secondi)


# Database temporaneo in RAM per i codici amico
SHARE_DB = {}

# ── Database persistente su SQLite ──
DB_PATH = os.environ.get("SQLITE_DB_PATH", os.path.join(os.path.dirname(__file__), 'leaderboard.db'))


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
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
        conn.commit()


init_leaderboard_db = init_db
init_db()


def get_cached_user_data(user_hash):
    """
    Recupera data (decodificato da JSON a dizionario Python) e last_sync.
    Restituisce (data_dict, last_sync) oppure (None, 0) se l'utente non è presente.
    """
    if not user_hash:
        return None, 0
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT data, last_sync FROM user_data WHERE user_hash = ?",
                (user_hash,)
            ).fetchone()
            if row:
                data_dict = json.loads(row["data"])
                last_sync = float(row["last_sync"])
                return data_dict, last_sync
    except Exception as e:
        app.logger.error(f"Errore recupero user_data per {user_hash}: {e}")
    return None, 0


def save_user_data(user_hash, data_dict):
    """
    Esegue un INSERT ... ON CONFLICT(user_hash) DO UPDATE
    salvando il dizionario serializzato in JSON e il timestamp corrente.
    """
    if not user_hash or not data_dict:
        return False
    try:
        now = time.time()
        json_data = json.dumps(data_dict, ensure_ascii=False)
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
        app.logger.error(f"Errore salvataggio user_data per {user_hash}: {e}")
        return False


def get_user_cached_or_db_data(user):
    """
    Recupera i dati dello studente cercando prima in GLOBAL_CACHE (RAM),
    poi nella tabella user_data di SQLite (Database).
    Restituisce (data_dict, last_sync) oppure (None, 0).
    """
    if not user:
        return None, 0
    if user in GLOBAL_CACHE:
        cached = GLOBAL_CACHE[user]
        last_sync = cached.get("last_sync", cached.get("timestamp", 0))
        return cached, last_sync

    user_hash = hashlib.sha256(user.encode()).hexdigest()[:20]
    cached_db, last_sync = get_cached_user_data(user_hash)
    if cached_db:
        GLOBAL_CACHE[user] = cached_db
        return cached_db, last_sync
    return None, 0


def fetch_data_sequential(api):
    # Esegue in modo rigorosamente sequenziale per non invalidare la current_key
    now = time.time()
    data = {"utente": api.data_session.get("user_info", {})}
    data["voti"] = api.prendi_voti()
    data["agenda"] = api.get_agenda()
    data["argomenti"] = api.get_argomenti_compiti()
    data["assenze"] = api.get_assenze()
    data["note"] = api.get_note()
    data["notizie"] = api.get_notizie()
    data["orario"] = api.get_orario()
    data["corsi"] = api.get_corsi()
    data["timestamp"] = now
    data["last_sync"] = now
    return data
@app.route("/")
def index():
    return render_template("index.html", app_version=APP_VERSION)

@app.route('/sw.js')
def service_worker():
    """Serve il Service Worker con header no-cache: il browser lo ricarica sempre
    e confronta il contenuto — se CACHE_NAME è cambiato, si aggiorna da solo."""
    response = make_response(app.send_static_file('sw.js'))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/api/version')
def api_version():
    """Endpoint usato dal Service Worker per controllare se c'è una nuova versione."""
    return jsonify({"version": APP_VERSION})

@app.route('/favicon.ico')
def favicon():
    return app.send_static_file('favicon.ico')

@app.route('/robots.txt')
def robots():
    return app.send_static_file('robots.txt')

@app.route('/sitemap.xml')
def sitemap():
    return app.send_static_file('sitemap.xml')

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    user = data.get("username")
    password = data.get("password")
    
    api = MastercomAPI(user, password)
    if api.login():
        session['user'] = user
        session['password'] = password
        return jsonify({"success": True, "message": "Login effettuato!"})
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

    # 1. Verifica cache (RAM prima, poi Database)
    cached_data = None
    last_sync = 0

    if user in GLOBAL_CACHE:
        cached_data = GLOBAL_CACHE[user]
        last_sync = cached_data.get("last_sync", cached_data.get("timestamp", 0))
    else:
        cached_data, last_sync = get_cached_user_data(user_hash)
        if cached_data:
            GLOBAL_CACHE[user] = cached_data

    # 2. Se i dati esistono nel database/RAM e time.time() - last_sync <= CACHE_DURATION e force=false
    if cached_data and not force:
        if (time.time() - last_sync) <= CACHE_DURATION:
            response_data = dict(cached_data)
            response_data["source"] = "database"
            response_data["last_sync"] = last_sync
            return jsonify(response_data)

    # 3. Sincronizzazione Live (Scraping)
    api = MastercomAPI(user, password)
    if not api.login():
        # Fallback offline se presenti dati salvati nel database
        if cached_data:
            fallback_data = dict(cached_data)
            fallback_data["source"] = "offline_fallback"
            fallback_data["warning"] = "Sessione scaduta, mostro dati salvati"
            fallback_data["last_sync"] = last_sync
            return jsonify(fallback_data)
        return jsonify({"error": "Sessione scaduta"}), 401

    fresh_data = fetch_data_sequential(api)
    now = time.time()
    fresh_data["timestamp"] = now
    fresh_data["last_sync"] = now
    GLOBAL_CACHE[user] = fresh_data
    save_user_data(user_hash, fresh_data)

    response_data = dict(fresh_data)
    response_data["source"] = "live_sync"
    response_data["last_sync"] = now
    return jsonify(response_data)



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

@app.route("/api/logout", methods=["POST"])
def logout():
    user = session.get('user')
    if user and user in GLOBAL_CACHE:
        del GLOBAL_CACHE[user]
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
            context_data = {
                "nome": cached.get("utente", {}).get("name", "Studente"),
                "voti": cached.get("voti", []),
                "agenda": cached.get("agenda", []),
                "argomenti": cached.get("argomenti", []),
                "oggi": data.get("oggi", "")
            }
    
    system_prompt = f"""Sei EduTrack AI, l'analista scolastico avanzato di uno studente.
Il tuo scopo è produrre un REPORT TATTICO per lo studente, basato sui suoi dati.
NON usare markdown generale, DEVI restituire un oggetto JSON puro (senza blocchi ```json o altro), secondo questa esatta struttura:
{{
  "motivazione": "Frase di 15-20 parole sul rendimento generale o sullo stato attuale",
  "priorita": ["Azione 1 (es. Studiare per la verifica di domani)", "Azione 2", "Azione 3"],
  "focus_materie": ["Punto critico 1 (es. Hai 5 in Matematica, devi rimediare!)", "Punto critico 2"],
  "consiglio_studio": "Un consiglio breve (max 30 parole) su come affrontare le materie o gestire il tempo"
}}

ECCO I DATI REALI DELLO STUDENTE ORA:
Nome: {context_data.get('nome', 'Studente')}
Voti: {context_data.get('voti', [])}
Appuntamenti e Agenda: {context_data.get('agenda', [])}
Compiti e Argomenti: {context_data.get('argomenti', [])}
Oggi è il: {context_data.get('oggi', '')}
"""

    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": "Genera l'analisi JSON dello studente."}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json"
        }
    }
    
    # Per combattere l'errore 404 (Modello non trovato), testiamo in ordine le versioni supportate e attive.
    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-pro"]
    
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            r = requests.post(url, json=payload, headers=headers)
            if r.status_code == 200:
                resp_txt = r.json()['candidates'][0]['content']['parts'][0]['text']
                try:
                    insights = json.loads(resp_txt)
                    return jsonify({"success": True, "insights": insights})
                except:
                    return jsonify({"success": False, "error": "Formato risposta non valido dal server AI."})
            elif r.status_code == 404:
                continue # Model non trovato, andiamo al prossimo
            else:
                return jsonify({"success": False, "error": f"Errore API ({model_name}): {r.status_code} - {r.text}"})
        except Exception as e:
            return jsonify({"success": False, "error": f"Errore di connessione: {str(e)}"})
            
    # Se il loop finisce significa che tutti hanno dato 404
    return jsonify({"success": False, "error": "Errore API: 404 - Nessun modello Gemini trovato o supportato con questa chiave."})

@app.route("/api/ai/usage", methods=["GET"])
def get_ai_usage():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
    with get_db() as conn:
        row = conn.execute("""
            SELECT count FROM ai_usage 
            WHERE user_hash = ? AND usage_date = date('now', 'localtime')
        """, (user_hash,)).fetchone()
    current_count = row['count'] if row else 0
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
    with get_db() as conn:
        row = conn.execute("""
            SELECT count FROM ai_usage 
            WHERE user_hash = ? AND usage_date = date('now', 'localtime')
        """, (user_hash,)).fetchone()
    current_count = row['count'] if row else 0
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
                with get_db() as conn:
                    conn.execute("""
                        INSERT INTO ai_usage (user_hash, usage_date, count)
                        VALUES (?, date('now', 'localtime'), 1)
                        ON CONFLICT(user_hash, usage_date) DO UPDATE SET count = count + 1
                    """, (user_hash,))
                    conn.commit()
                
                return jsonify({"success": True, "reply": resp_txt, "remaining": 10 - new_count})
            elif r.status_code == 404:
                continue
            else:
                return jsonify({"success": False, "error": f"Errore API: {r.status_code}"})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)})
    return jsonify({"success": False, "error": "Nessun modello AI disponibile."})

@app.route('/api/share/generate', methods=['POST'])
def generate_share_code():
    if 'user' not in session: return jsonify({"error":"Non autorizzato"}),401
    user = session['user']
    cached, _ = get_user_cached_or_db_data(user)
    if not cached:
        return jsonify({"error":"Dati non disponibili, fai prima la sincronizzazione"}),400
    
    # Rimuovi eventuali codici vecchi di questo utente per non intasare la memoria
    codes_to_delete = []
    for code, data in SHARE_DB.items():
        if data.get('username') == user:
            codes_to_delete.append(code)
    for c in codes_to_delete:
        del SHARE_DB[c]
            
    chars = string.ascii_uppercase + string.digits
    new_code = ''.join(random.choice(chars) for _ in range(6))
    
    voti = cached.get("voti", [])
    assenze = cached.get("assenze", [])
    assenze_count = len(assenze)
    
    materie = {}
    for v in voti:
        try:
            val = str(v.get("voto", "")).replace(",", ".")
            if not val or v.get("peso_zero"): continue
            n = float(re.sub(r'[^0-9.]', '', val)) if any(c.isdigit() for c in val) else None
            if n is not None:
                mat = v.get("materia", "Sconosciuta")
                if mat not in materie: materie[mat] = []
                materie[mat].append(n)
        except: continue
        
    medie_materie = {mat: round(sum(v)/len(v), 2) for mat, v in materie.items() if v}
    all_voti = [v for lst in materie.values() for v in lst]
    media_globale = round(sum(all_voti)/len(all_voti), 2) if all_voti else 0
    
    SHARE_DB[new_code] = {
        "username": user,
        "name": cached.get("utente", {}).get("name", user),
        "media_globale": media_globale,
        "medie_materie": medie_materie,
        "voti_count": len(all_voti),
        "assenze_count": assenze_count
    }
    
    return jsonify({"success": True, "code": new_code})


@app.route('/api/share/compare/<code>', methods=['GET'])
def compare_share_code(code):
    if 'user' not in session: return jsonify({"error":"Non autorizzato"}),401
    code = code.upper()
    if code not in SHARE_DB:
        return jsonify({"success": False, "error": "Codice non trovato o scaduto."})
        
    return jsonify({"success": True, "data": SHARE_DB[code]})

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
    
    id_file = request.args.get('id_file')
    app_name = request.args.get('app', 'messenger')
    
    if 'user' not in session: return "Non autorizzato", 401
    if not id_file: return "ID Allegato mancante", 400
        
    api = MastercomAPI(session['user'], session['password'])
    if not api.login(): return "Sessione scaduta", 401
    
    # 1° Tentativo: GET su funzioni_comuni/download_documento.php
    url_1 = f"https://agnelli-to.registroelettronico.com/mastercom/funzioni_comuni/download_documento.php?id_documento={id_file}&applicazione={app_name}"
    res = api.session.get(url_1, stream=True)
    
    if not res.ok or res.headers.get('Content-Type', '').startswith('text/html'):
        # 2° Tentativo: POST sul messenger con operazione=download
        payload = {
            'stato_principale': 'messenger',
            'operazione': 'scarica_allegato',
            'id_allegato': id_file
        }
        url_2 = "https://agnelli-to.registroelettronico.com/mastercom/index.php"
        res = api.session.post(url_2, data=payload, stream=True)
    
    if not res.ok: 
        return "Errore nel download dell'allegato.", res.status_code
    
    headers = {
        'Content-Type': res.headers.get('Content-Type', 'application/octet-stream'),
        'Content-Disposition': res.headers.get('Content-Disposition', f'attachment; filename="allegato_{id_file}"')
    }
    
    return Response(res.iter_content(chunk_size=1024), content_type=headers['Content-Type'], headers=headers)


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

    return jsonify({"success": True})


@app.route('/api/leaderboard', methods=['GET'])
def leaderboard_get():
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]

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
    with get_db() as conn:
        conn.execute("DELETE FROM leaderboard WHERE user_hash = ?", (user_hash,))
        conn.commit()

    return jsonify({"success": True})


@app.route('/api/leaderboard/consent', methods=['GET'])
def leaderboard_consent_get():
    """Restituisce la scelta di consenso salvata per questo utente."""
    if 'user' not in session:
        return jsonify({"error": "Non autorizzato"}), 401
    user_hash = hashlib.sha256(session['user'].encode()).hexdigest()[:20]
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
    with get_db() as conn:
        conn.execute("""
            INSERT INTO user_prefs (user_hash, lb_consent)
            VALUES (?, ?)
            ON CONFLICT(user_hash) DO UPDATE SET
                lb_consent = excluded.lb_consent,
                updated_at = datetime('now','localtime')
        """, (user_hash, consent))
        conn.commit()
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


if __name__ == "__main__":
    app.run(debug=True, port=5000)