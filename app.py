from flask import Flask, request, jsonify, render_template, session
from MastercomAPI import MastercomAPI
import os
import requests
import time
import threading
import json
import re
import random
import string
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")

GLOBAL_CACHE = {}
CACHE_DURATION = 3600

# Variabili per l'online su Vercel: /tmp/ rimane tra un riavvio e l'altro della funzione container se non ci sono troppi cold boot
SCHOOL_REGISTRY_FILE = "/tmp/school_registry.json"

# Database temporaneo in RAM per i codici amico
SHARE_DB = {}

def get_school_stats():
    # Helper online DB: usa il file /tmp garantito da Vercel runtime
    if not os.path.exists(SCHOOL_REGISTRY_FILE):
        return {}
    try:
        with open(SCHOOL_REGISTRY_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def update_school_user(username, data):
    stats = get_school_stats()
    
    voti = data.get("voti", [])
    voti_numerici = []
    
    for v in voti:
        try:
            val = str(v.get("voto", "")).replace(",", ".")
            if not val or v.get("peso_zero"): continue
            n = float(re.sub(r'[^0-9.]', '', val)) if any(c.isdigit() for c in val) else None
            if n is not None: voti_numerici.append(n)
        except: continue
        
    media = sum(voti_numerici)/len(voti_numerici) if voti_numerici else 0
    
    stats[username] = {
        "name": data.get("utente", {}).get("name", username),
        "media": round(media, 2),
        "voti_count": len(voti_numerici),
        "last_sync": time.time(),
        "foto": data.get("utente", {}).get("foto")
    }
    
    try:
        with open(SCHOOL_REGISTRY_FILE, "w") as f:
            json.dump(stats, f)
    except Exception as e:
        print(f"Errore scrittura Vercel /tmp DB: {e}")

def fetch_data_sequential(api):
    # Esegue in modo rigorosamente sequenziale per non invalidare la current_key
    data = {"utente": api.data_session.get("user_info", {})}
    data["voti"] = api.prendi_voti()
    data["agenda"] = api.get_agenda()
    data["argomenti"] = api.get_argomenti_compiti()
    data["assenze"] = api.get_assenze()
    data["note"] = api.get_note()
    data["notizie"] = api.get_notizie()
    data["orario"] = api.get_orario()
    data["corsi"] = api.get_corsi()
    data["timestamp"] = time.time()
    return data
@app.route("/")
def index():
    return render_template("index.html")

@app.route('/sw.js')
def service_worker():
    return app.send_static_file('sw.js')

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
    
    if user in GLOBAL_CACHE:
        cached_data = GLOBAL_CACHE[user]
        if time.time() - cached_data.get("timestamp", 0) <= CACHE_DURATION:
            return jsonify(cached_data)

    api = MastercomAPI(user, password)
    if not api.login():
        return jsonify({"error": "Sessione scaduta"}), 401
        
    data = fetch_data_sequential(api)
    GLOBAL_CACHE[user] = data
    
    # Salva utente logindato online
    try:
        threading.Thread(target=update_school_user, args=(user, data), daemon=True).start()
    except Exception:
        # Fallback sincrono se thread non permessi su provider serverless specifici
        update_school_user(user, data)
        
    return jsonify(data)

@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.json
    user = data.get("username")
    password = data.get("password")
    
    if user == "admin" and password == "password_scuola_2024":
        session['is_admin'] = True
        session['user'] = "Admin"
        return jsonify({"success": True, "message": "Benvenuto Admin!"})
    
    return jsonify({"success": False, "message": "Credenziali Admin errate."}), 401

@app.route("/api/admin/school_overview", methods=["GET"])
def get_school_overview():
    if not session.get('is_admin'):
        return jsonify({"error": "Accesso negato"}), 403
        
    stats = get_school_stats()
    return jsonify(stats)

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
    data = request.json
    api_key = os.environ.get("GEMINI_API_KEY", "")
    
    if not api_key:
        return jsonify({"success": False, "error": "Chiave API Mancante. Configura GEMINI_API_KEY per usare le funzioni AI."})
    
    context_data = data.get("context", {})
    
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
                import json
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

@app.route('/api/share/generate', methods=['POST'])
def generate_share_code():
    if 'user' not in session: return jsonify({"error":"Non autorizzato"}),401
    user = session['user']
    if user not in GLOBAL_CACHE:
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
    
    cached = GLOBAL_CACHE[user]
    voti = cached.get("voti", [])
    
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
        "voti_count": len(all_voti)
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
    
    dati = api.leggi_notizia(notizia_id)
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

if __name__ == "__main__":
    app.run(debug=True, port=5000)