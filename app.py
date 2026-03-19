from flask import Flask, request, jsonify, render_template, session
from MastercomAPI import MastercomAPI
import os
import requests
import time
import threading
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")

GLOBAL_CACHE = {}
UPDATE_LOCK = threading.Lock()
CACHE_DURATION = 3600

def background_update(user, password):
    if not UPDATE_LOCK.acquire(blocking=False):
        return
        
    try:
        api = MastercomAPI(user, password)
        if api.login():
            data = {
                "utente": api.data_session.get("user_info", {}),
                "voti": api.prendi_voti(),
                "agenda": api.get_agenda(),
                "argomenti": api.get_argomenti_compiti(),
                "assenze": api.get_assenze(),
                "note": api.get_note(),
                "notizie": api.get_notizie(),
                "orario": api.get_orario(),
                "corsi": api.get_corsi(),
                "timestamp": time.time()
            }
            GLOBAL_CACHE[user] = data
    finally:
        UPDATE_LOCK.release()

@app.route("/")
def index():
    return render_template("index.html")

@app.route('/sw.js')
def service_worker():
    return app.send_static_file('sw.js')

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    user = data.get("username")
    password = data.get("password")
    
    api = MastercomAPI(user, password)
    if api.login():
        session['user'] = user
        session['password'] = password
        threading.Thread(target=background_update, args=(user, password)).start()
        return jsonify({"success": True, "message": "Login effettuato!"})
    else:
        return jsonify({"success": False, "message": "Credenziali non valide o login fallito."})

@app.route("/api/data", methods=["GET"])
def get_all_data():
    if 'user' not in session or 'password' not in session:
        return jsonify({"error": "Non autorizzato"}), 401

    user = session['user']
    
    if user in GLOBAL_CACHE:
        cached_data = GLOBAL_CACHE[user]
        if time.time() - cached_data.get("timestamp", 0) > CACHE_DURATION:
            threading.Thread(target=background_update, args=(user, session['password'])).start()
        return jsonify(cached_data)

    api = MastercomAPI(user, session['password'])
    if not api.login():
        return jsonify({"error": "Sessione scaduta"}), 401
        
    data = {
        "utente": api.data_session.get("user_info", {}),
        "voti": api.prendi_voti(),
        "agenda": api.get_agenda(),
        "argomenti": api.get_argomenti_compiti(),
        "assenze": api.get_assenze(),
        "note": api.get_note(),
        "notizie": api.get_notizie(),
        "orario": api.get_orario(),
        "corsi": api.get_corsi(),
        "timestamp": time.time()
    }
    
    GLOBAL_CACHE[user] = data
    return jsonify(data)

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

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": "Genera l'analisi JSON dello studente."}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json"
        }
    }
    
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
        else:
            return jsonify({"success": False, "error": f"Errore API: {r.status_code}"})
    except Exception as e:
        return jsonify({"success": False, "error": f"Errore di connessione: {str(e)}"})

if __name__ == "__main__":
    app.run(debug=True, port=5000)