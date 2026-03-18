import requests
import time
import re
from bs4 import BeautifulSoup

class MastercomAPI:
    def __init__(self, user, password):
        self.url = "https://agnelli-to.registroelettronico.com/mastercom/index.php"
        self.user = user
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        })
        self.data_session = {}
        self.ajax_headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Origin": "https://agnelli-to.registroelettronico.com",
            "Referer": "https://agnelli-to.registroelettronico.com/mastercom/index.php"
        }

    ### LOGIN ###

    def login(self):
        self.session.cookies.clear()
        self.data_session = {}

        self.session.get(self.url)

        payload = {
            "user": self.user,
            "password_user": self.password,
            "db_key": "mastercom_2025_2026",    
            "login_ts": str(int(time.time())),
            "form_login": "true"
        }
        
        res = self.session.post(self.url, data=payload)
        soup = BeautifulSoup(res.text, 'html.parser')
        
        try:
            self.data_session = {
                "current_key": soup.find('input', {'id': 'current_key'})['value'],
                "current_user": soup.find('input', {'id': 'current_user'})['value'],
                "db_key": soup.find('input', {'id': 'db_key'})['value']
            }
            
            user_info = {"name": "Studente", "foto": None}
            try:
                strong_tag = soup.find('strong', class_='text-mastercom-dark-blue')
                if strong_tag:
                    name_txt = strong_tag.text.strip()
                    if name_txt.lower().startswith("ciao "):
                        name_txt = name_txt[5:].strip()
                    user_info["name"] = name_txt
                    
                img_tag = soup.find('img', src=re.compile(r'foto_studenti'))
                if img_tag and 'src' in img_tag.attrs:
                    user_info["foto"] = "https://agnelli-to.registroelettronico.com/mastercom/" + img_tag['src']
            except Exception:
                pass
                
            self.data_session["user_info"] = user_info
            return True
        except (TypeError, KeyError):
            return False

    ### DATI ###

    def prendi_voti(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'voti'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        righe = soup.find_all('tr', attrs={'data-tipo': 'voto'})
        
        risultati = []
        for riga in righe:
            materia = riga.find('div', class_='bold').text.strip()
            voto = riga.find('strong').text.strip()
            testo_div = riga.find_all('div')[2].text.strip()
            
            m = re.match(r"(\d{2}/\d{2}/\d{4})\s*(.*)", testo_div)
            if m:
                data = m.group(1)
                tipo = m.group(2) if m.group(2) else "—"
            else:
                data = testo_div[:10]
                tipo = testo_div[10:] if len(testo_div) > 10 else "—"
            
            peso_zero = "Il voto non fa media" in riga.text
            risultati.append({"materia": materia, "voto": voto, "data": data, "tipo": tipo, "peso_zero": peso_zero})
        
        return risultati

    def get_assenze(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'assenze'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        righe = soup.find_all('tr', attrs={'data-giustificata': True})
        
        risultati = []
        for riga in righe:
            tds = riga.find_all('td')
            if len(tds) < 3: continue
            
            tipo = tds[0].find('strong').text.strip()
            data = riga['data-date']
            descrizione = tds[2].get_text(" ", strip=True).replace("Giustificata", "").strip()
            giustificata = riga['data-giustificata'] == "1"
            
            risultati.append({
                "tipo": tipo,
                "data": data,
                "descrizione": descrizione,
                "giustificata": giustificata
            })
        return risultati

    def get_agenda(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'agenda'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        righe = soup.find_all('tr', class_='border-bottom')
        risultati = []

        for riga in righe:
            tds = riga.find_all('td')
            if len(tds) < 2: continue

            data_raw = tds[0].get_text(separator=" ", strip=True)
            data_pulita = " ".join(data_raw.replace("OGGI", "").split())
            eventi = tds[1].find_all('div', attrs={'data-type': True})

            for evento in eventi:
                tipo = evento.get('data-type', '')
                orario_div = evento.find('div', class_='right')
                orario = orario_div.get_text(separator=" - ", strip=True) if orario_div else ""
                titolo_tag = evento.find('strong')
                titolo = titolo_tag.get_text(strip=True) if titolo_tag else ""
                autore_tag = evento.find('i', class_='small')
                autore = autore_tag.get_text(strip=True).strip("()") if autore_tag else ""

                risultati.append({
                    "data": data_pulita,
                    "tipo": tipo,
                    "orario": orario,
                    "titolo": titolo,
                    "docente": autore
                })
        return risultati
    
    def get_argomenti_compiti(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'argomenti-compiti'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        righe = soup.find_all('tr', class_='border-bottom')
        risultati = []
        data_corrente = ""

        for riga in righe:
            tds = riga.find_all('td')
            if not tds: continue
            
            if len(tds) == 2:
                data_col = tds[0]
                content_col = tds[1]
                strong_tag = data_col.find('strong')
                if strong_tag:
                     data_testo = strong_tag.get_text(separator=" ", strip=True)
                else:
                     data_testo = data_col.get_text(separator=" ", strip=True)
                data_corrente = " ".join(data_testo.replace("OGGI", "").split())
            elif len(tds) == 1:
                content_col = tds[0]
            else:
                continue

            materia_tag = content_col.find('strong')
            materia = materia_tag.text.strip() if materia_tag else "Sconosciuta"
            blocchi = content_col.find_all('div', attrs={'data-type': True})

            for blocco in blocchi:
                tipo = blocco.get('data-type')
                testo_completo = blocco.get_text(separator="\n", strip=True)
                docente_tag = blocco.find('i', class_='text-gray')
                docente = docente_tag.text.strip() if docente_tag else ""
                contenuto = testo_completo.replace(docente, "").strip()
                if contenuto.startswith("- "):
                    contenuto = contenuto[2:]
                
                stato = ""
                if tipo == "assegnazione":
                    label = blocco.find('label')
                    if label:
                        stato_span = label.find('span')
                        if stato_span:
                            stato = stato_span.text.strip()
                            contenuto = contenuto.replace(stato, "").strip()
                    inserito_tag = blocco.find('span', class_='text-gray small')
                    if inserito_tag:
                         contenuto = contenuto.replace(inserito_tag.text, "").strip()

                risultati.append({
                    "data": data_corrente,
                    "materia": materia,
                    "tipo": tipo,
                    "contenuto": contenuto.replace('\n', ' | '),
                    "docente": docente,
                    "stato": stato
                })
        return risultati
    
    def get_notizie(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'messenger'),
            'stato_secondario': (None, 'in_arrivo'),
            'operazione': (None, ''),
            'chat': (None, 'NO'),
            'id_tread': (None, ''),
            'id_messaggio': (None, ''),
            'tipo_messaggio': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'padding-bottom': (None, '15'),
            'header': (None, 'SI')
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        notizie = []
        
        tabella = soup.find('table', id='tabella_messaggi')
        if not tabella:
            return []
            
        righe = tabella.find_all('tr', attrs={'data-idmess': True})
        for r in righe:
            tds = r.find_all('td')
            if len(tds) >= 3:
                divs = tds[1].find_all('div')
                if len(divs) >= 2:
                    mittente = divs[0].get_text(strip=True)
                    oggetto = divs[1].get_text(separator=" ", strip=True)
                    
                    # Sometimes pre-pended by number of messages like "3 "
                    import re
                    oggetto = re.sub(r'^\d+\s+', '', oggetto)
                    
                    has_attachment = bool(tds[1].find('i', class_='fa-paperclip'))
                    data_str = tds[2].get_text(strip=True)
                    
                    notizie.append({
                        "id": r.get('data-idmess'),
                        "mittente": mittente,
                        "oggetto": oggetto,
                        "data": data_str,
                        "allegati": has_attachment
                    })
        return notizie

    def get_note(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'note-disciplinari'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        if "Nessuna nota disciplinare trovata" in res.text:
            return []

        soup = BeautifulSoup(res.text, 'html.parser')
        note = []
        elementi = soup.find_all('div', class_='card')
        for el in elementi:
            testo = el.get_text(separator=" ", strip=True)
            if testo and "Nessuna nota" not in testo:
                note.append({"contenuto": testo})
        return note

    def get_orario(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'orario'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        
        import json
        m = re.search(r"var\s+riepilogo_orario\s*=\s*JSON\.parse\('([^']+)'\)", res.text)
        if not m:
            return []
            
        try:
            orario_str = m.group(1).encode().decode('unicode_escape')
            data = json.loads(orario_str)
            return data.get('elenco_ore_totale', [])
        except Exception:
            return []

    def get_corsi(self):
        if not self.data_session: return []

        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'corsi'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, ''),
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'from_app': (None, '1'),
            'webview': (None, '1'),
            'header': (None, 'SI'),
            'db_key': (None, self.data_session.get("db_key", ""))
        }

        res = self.session.post(self.url, headers=self.ajax_headers, files=files)
        soup = BeautifulSoup(res.text, 'html.parser')
        
        corsi = []
        rows = soup.select('table.table.striped tr')
        for row in rows:
            tds = row.find_all('td')
            if len(tds) < 2: continue
            
            titolo_el = tds[0].find('strong')
            if not titolo_el: continue
            titolo = titolo_el.get_text(strip=True)
            
            prof_el = tds[0].find('div', class_='italic small')
            professore = prof_el.get_text(separator=" ", strip=True) if prof_el else ""
            
            btn = tds[0].find('button', onclick=re.compile(r'toggleInfo'))
            id_corso = ""
            if btn:
                m = re.search(r"toggleInfo\([^,]+,\s*'(\d+)'\)", btn['onclick'])
                if m: id_corso = m.group(1)
                
            dettagli = ""
            if id_corso:
                dettagli_div = soup.find('div', id=id_corso)
                if dettagli_div:
                    dettagli = dettagli_div.get_text(separator="\n", strip=True)
            
            date_div = tds[1].find('div')
            date_testo = date_div.get_text(separator=" - ", strip=True) if date_div else ""
            
            iscritto = False
            iscrizione_div = tds[1].find('div', id=f"div_iscrizione_{id_corso}")
            if iscrizione_div:
                testo_iscr = iscrizione_div.get_text(strip=True)
                if "Non iscritto" not in testo_iscr and "Iscritto" in testo_iscr:
                    iscritto = True
                    
            corsi.append({
                "id": id_corso,
                "titolo": titolo,
                "professore": professore,
                "dettagli": dettagli,
                "periodo": date_testo,
                "iscritto": iscritto
            })
            
        return corsi

    def toggle_corso(self, id_corso, action="subscribe"):
        if not self.data_session: return False
        
        files = {
            'form_stato': (None, 'studente'),
            'stato_principale': (None, 'corsi'),
            'stato_secondario': (None, ''),
            'permission': (None, 'nexus'),
            'operazione': (None, action), 
            'id_corso': (None, id_corso), 
            'current_user': (None, self.data_session["current_user"]),
            'current_key': (None, self.data_session["current_key"]),
            'db_key': (None, self.data_session.get("db_key", ""))
        }
        self.session.post(self.url, headers=self.ajax_headers, files=files)
        return True