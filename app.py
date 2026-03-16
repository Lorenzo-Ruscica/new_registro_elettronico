from flask import Flask, request, jsonify, render_template, session
from MastercomAPI import MastercomAPI
import os
import concurrent.futures
import requests
import json
import time
import threading

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "chiave_super_segreta_statica_vercel_123")

CACHE_FILE = "data_cache.json"
CACHE_DURATION = 3600

def background_update(user, password):
    api = MastercomAPI(user, password)
    if api.login():
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_voti = executor.submit(api.prendi_voti)
            future_agenda = executor.submit(api.get_agenda)
            future_argomenti = executor.submit(api.get_argomenti_compiti)
            future_assenze = executor.submit(api.get_assenze)
            future_note = executor.submit(api.get_note)
            future_orario = executor.submit(api.get_orario)
            future_corsi = executor.submit(api.get_corsi)

            data = {
                "utente": api.data_session.get("user_info", {}),
                "voti": future_voti.result(),
                "agenda": future_agenda.result(),
                "argomenti": future_argomenti.result(),
                "assenze": future_assenze.result(),
                "note": future_note.result(),
                "orario": future_orario.result(),
                "corsi": future_corsi.result(),
                "timestamp": time.time()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(data, f)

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

    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r") as f:
            cached_data = json.load(f)
            if time.time() - cached_data.get("timestamp", 0) < CACHE_DURATION:
                threading.Thread(target=background_update, args=(session['user'], session['password'])).start()
                return jsonify(cached_data)

    api = MastercomAPI(session['user'], session['password'])
    if not api.login():
        return jsonify({"error": "Sessione scaduta"}), 401
        
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future_voti = executor.submit(api.prendi_voti)
        future_agenda = executor.submit(api.get_agenda)
        future_argomenti = executor.submit(api.get_argomenti_compiti)
        future_assenze = executor.submit(api.get_assenze)
        future_note = executor.submit(api.get_note)
        future_orario = executor.submit(api.get_orario)
        future_corsi = executor.submit(api.get_corsi)

        data = {
            "utente": api.data_session.get("user_info", {}),
            "voti": future_voti.result(),
            "agenda": future_agenda.result(),
            "argomenti": future_argomenti.result(),
            "assenze": future_assenze.result(),
            "note": future_note.result(),
            "orario": future_orario.result(),
            "corsi": future_corsi.result(),
            "timestamp": time.time()
        }
        
        with open(CACHE_FILE, "w") as f:
            json.dump(data, f)
            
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
    session.clear()
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)
    return jsonify({"success": True})

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    api_key = os.environ.get("GEMINI_API_KEY", "AIzaSyA9xE4OkmA8LSHx7oJyevt1pk-c9-ynCc0")
    
    if not api_key:
        return jsonify({"reply": "⚠️ **Chiave API Mancante** ⚠️\nPer usare l'Assistente AI devi prima configurare la tua chiave *Gemini API*. Apri il file `app.py` e scrivi la tua chiave nella variabile d'ambiente `GEMINI_API_KEY`."})
    
    user_msg = data.get("message", "")
    context_data = data.get("context", {})
    
    system_prompt = f"""Sei EduTrack AI, l'assitente virtuale personale di uno studente all'interno di un registro elettronico di ultima generazione.
Devi rispondere alle domande dello studente in modo amichevole, diretto, motivante e molto conciso. Assolutamente NON USARE MAI le emoji nelle tue risposte.
Sei in grado di leggere e analizzare il rendimento, i compiti e l'orario dello studente. Usa la formattazione markdown per evidenziare i concetti chiave.
Non inventare se non trovi un dato.
ECCO I DATI REALI DELLO STUDENTE ORA:
Nome: {context_data.get('nome', 'Studente')}
Voti: {context_data.get('voti', [])}
Appuntamenti e Agenda: {context_data.get('agenda', [])}
Compiti e Argomenti: {context_data.get('argomenti', [])}
Oggi è il: {context_data.get('oggi', '')}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_msg}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 1000
        }
    }
    
    try:
        r = requests.post(url, json=payload, headers=headers)
        if r.status_code == 200:
            resp_txt = r.json()['candidates'][0]['content']['parts'][0]['text']
            return jsonify({"reply": resp_txt})
        else:
            return jsonify({"reply": f"Si è verificato un errore API: {r.status_code}"})
    except Exception as e:
        return jsonify({"reply": f"Errore di connessione all'Avanguardia AI: {str(e)}"})

if __name__ == "__main__":
    app.run(debug=True, port=5000)