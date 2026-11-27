"""
Modulo isolato per il popolamento extra nel pannello Admin DB.
- ZERO scritture e ZERO letture su Firebase (tutto in RAM).
- Per rimuoverli tutti all'istante basta impostare FAKE_STUDENTS_ENABLED = False.
"""

import hashlib

FAKE_STUDENTS_ENABLED = True

_FAKE_ROSTER = [
    (
        "BARBIERI Edoardo",
        "14/11/2026",
        "Prof.ssa Cattaneo",
        "Durante l'ora di Sistemi e Reti l'alunno stacca ripetutamente il cavo di rete del compagno di banco proprio mentre quest'ultimo sta caricando la consegna su Classroom, causando tre disconnessioni consecutive.",
    ),
    (
        "CHEN Matteo",
        "18/11/2026",
        "Prof. Ferraris",
        "Sorpreso durante la spiegazione di Fisica con una cuffietta wireless nascosta sotto il cappuccio della felpa mentre seguiva in diretta i rigori di Coppa Italia con il telefono appoggiato dentro l'astuccio.",
    ),
    (
        "EL MANSOURI Rayan",
        "21/11/2026",
        "Prof.ssa Marini",
        "L'alunno ordina tramite app di consegna a domicilio due pizze formato famiglia facendole recapitare al cancello principale dell'istituto durante il cambio tra la terza e la quarta ora senza alcuna autorizzazione.",
    ),
    (
        "FERRERO Tommaso",
        "11/11/2026",
        "Prof. Gatti",
        "All'invito del docente a depositare lo smartphone nell'apposita scatola prima della verifica, lo studente consegna una cover nera con dentro una vecchia tessera sanitaria e tiene il telefono vero in tasca.",
    ),
    (
        "KOVALENKO Sofia",
        "19/11/2026",
        "Prof.ssa De Santis",
        "Durante l'interrogazione di Storia la studentessa legge palesemente gli appunti incollati sul retro della bottiglietta d'acqua trasparente appoggiata sul banco, negando l'evidenza nonostante il carattere corpo 8.",
    ),
    (
        "MONTI Alessandro",
        "25/11/2026",
        "Prof. Riva",
        "Lo studente riproduce dal telefono il suono identico della campanella dell'istituto con quattro minuti di anticipo rispetto all'orario ufficiale, inducendo l'intera classe ad alzarsi e chiudere gli zaini.",
    ),
    (
        "SANTORO Davide",
        "08/11/2026",
        "Prof.ssa Colombo",
        "Uscito per recarsi ai servizi igienici alle ore 10:15 durante le interrogazioni programmate, l'alunno rientra in aula alle 10:42 con un caffè del distributore del piano terra sostenendo che 'il bagno del secondo piano era chiuso'.",
    ),
    (
        "DE LUCA Gabriele",
        "16/11/2026",
        "Prof. Leone",
        "All'appello della prima ora l'alunno risponde ad alta voce 'Presente solo fisicamente', suscitando confusione e commenti fuori luogo nel resto della classe.",
    ),
    (
        "BENALI Yasmine",
        "22/11/2026",
        "Prof.ssa Serra",
        "Sorpresa durante l'ora di Chimica a piastrarsi le ciocche anteriori dei capelli utilizzando una mini-piastra USB collegata alla presa del bancone di fondo dell'aula.",
    ),
    (
        "GALLO Federico",
        "06/11/2026",
        "Prof.ssa Bernardi",
        "Durante la spiegazione di Italiano lo studente organizza nell'ultima fila l'asta di riparazione del Fantacalcio con cinque compagni, battendo il pugno sul banco all'aggiudicazione dell'attaccante.",
    ),
    (
        "RINALDI Chiara",
        "20/11/2026",
        "Prof. Gentile",
        "La studentessa dorme profondamente con la fronte appoggiata sul dizionario aperto e, richiamata dal docente, afferma con serietà che stava 'raccogliendo le idee ad occhi chiusi'.",
    ),
    (
        "POPESCU Andrei",
        "13/11/2026",
        "Prof. Mazza",
        "Durante il laboratorio di Informatica lo studente inverte i tasti M e N su quattro tastiere della fila centrale prima dell'inizio del test di programmazione.",
    ),
    (
        "MARCHETTI Nicolò",
        "24/11/2026",
        "Prof.ssa Villa",
        "Sorpreso a giocare una partita online a scacchi contro un alunno della classe accanto durante la lezione di Inglese, esultando a bassa voce per uno scacco matto durante il dettato.",
    ),
    (
        "LOMBARDI Giorgia",
        "12/11/2026",
        "Prof. Pagano",
        "Alle ore 09:20, ben prima dell'intervallo, l'alunna apre una vaschetta di lasagne tiepide nello zaino consumandole di nascosto dietro il monitor del laboratorio.",
    ),
    (
        "HUANG Leonardo",
        "26/11/2026",
        "Prof. Riva",
        "Lo studente salva l'intero formulario sulle derivate all'interno della memoria programmi della calcolatrice scientifica nominando il file 'TETRIS' per non destare sospetti durante la verifica.",
    ),
    (
        "CONTINI Simone",
        "09/11/2026",
        "Prof.ssa Moore",
        "Interrogato sul capitolo assegnato la settimana precedente, l'alunno dichiara candidamente di aver studiato per errore il programma della classe terza usando il quaderno del fratello maggiore.",
    ),
    (
        "VALENTINI Aurora",
        "17/11/2026",
        "Prof.ssa Fontana",
        "Durante la lezione di Scienze la studentessa applica lo smalto trasparente sulle unghie all'ultimo banco diffondendo odore di acetone in tutta la metà posteriore dell'aula.",
    ),
    (
        "PELLEGRINI Matteo",
        "05/11/2026",
        "Prof.ssa De Santis",
        "L'alunno lancia un aeroplanino ricavato dalla brutta copia della verifica che, a causa della finestra aperta, atterra direttamente sul registro cartaceo della cattedra.",
    ),
    (
        "AMATO Samuele",
        "23/11/2026",
        "Prof. Ferraris",
        "Richiamato perché parlava continuamente col compagno, lo studente si sposta di propria iniziativa con sedia e banco nell'angolo vicino al cestino dichiarando 'così non disturbo più nessuno'.",
    ),
    (
        "RICCI Beatrice",
        "15/11/2026",
        "Prof.ssa Longo",
        "Sorpresa durante la verifica di Matematica a passare al compagno di fila una gomma da cancellare su cui erano stati scritti a matita i risultati del sistema lineare.",
    ),
    (
        "CASTELLI Pietro",
        "07/11/2026",
        "Prof. Gatti",
        "Lo studente collega il proprio telefono via infrarossi/app telecomando al proiettore dell'aula mettendolo in modalità congelamento immagine mentre il docente scorre le slide.",
    ),
    (
        "ALVAREZ Mateo",
        "26/11/2026",
        "Prof.ssa Marini",
        "Entrato con dieci minuti di ritardo alla prima ora con brioche ancora in mano, l'alunno giustifica il ritardo sostenendo che 'l'autista del pullman ha sbagliato rotonda'.",
    ),
    (
        "MORETTI Camilla",
        "10/11/2026",
        "Prof. Leone",
        "Durante l'ora di Diritto la studentessa svolge per intero i compiti di Matematica dell'ora successiva tenendo il libro aperto sulle ginocchia sotto il banco.",
    ),
    (
        "SERRA Christian",
        "20/11/2026",
        "Prof. Mazza",
        "Si segnala che l'alunno ha collegato un secondo ricevitore USB wireless dietro il PC della cattedra muovendo di pochi millimetri il cursore del mouse durante l'appello.",
    ),
    (
        "FONTANA Riccardo",
        "18/11/2026",
        "Prof.ssa Marini",
        "Chiamato alla lavagna per la correzione dei compiti a casa, lo studente sfoglia per tre minuti uno zaino completamente vuoto affermando di aver portato per sbaglio quello di palestra.",
    ),
    (
        "NDIAYE Moussa",
        "14/11/2026",
        "Prof. Riva",
        "Durante il cambio d'ora l'alunno rivende ai compagni merendine acquistate in multipack al supermercato facendo concorrenza diretta alle macchinette del corridoio.",
    ),
    (
        "GIORDANO Elisa",
        "25/11/2026",
        "Prof. Riva",
        "Sorpresa a scattare una foto alla traccia della verifica con lo smartwatch per poi chiedere di andare in bagno subito dopo i primi dieci minuti dalla consegna.",
    ),
    (
        "CARUSO Mattia",
        "04/11/2026",
        "Prof.ssa Colombo",
        "Al suono della campanella dell'intervallo lo studente scatta verso la porta facendo cadere due zaini nel corridoio per arrivare primo in fila al bar interno.",
    ),
    (
        "PATEL Aarav",
        "21/11/2026",
        "Prof.ssa Cattaneo",
        "Durante l'esercitazione su Packet Tracer l'alunno riduce a icona il simulatore appena il docente si volta per proseguire una partita su browser game insieme al vicino di postazione.",
    ),
    (
        "TESTA Filippo",
        "12/11/2026",
        "Prof. Gentile",
        "Lo studente fa scricchiolare intenzionalmente la sedia dondolandosi sulle due gambe posteriori per venti minuti nonostante due richiami verbali, finché non perde l'equilibrio cadendo a terra senza conseguenze.",
    ),
    (
        "VILLA Martina",
        "19/11/2026",
        "Prof.ssa Marini",
        "Durante la visione del film in lingua originale la studentessa registra un vocale WhatsApp di due minuti commentando l'outfit della protagonista nascosta dietro lo zaino appoggiato sul banco.",
    ),
    (
        "FARINA Diego",
        "15/11/2026",
        "Prof. Pagano",
        "Sorpreso nell'ultima fila ad affettare un panino con salame e formaggio avvolto nella carta stagnola durante la spiegazione sulla Rivoluzione Industriale.",
    ),
    (
        "SARTORI Giulia",
        "23/11/2026",
        "Prof. Leone",
        "Durante il test a crocette la studentessa concorda con la compagna un sistema di colpi di tosse e tocchi ai capelli per segnalare le risposte dalla domanda 1 alla 10.",
    ),
    (
        "PALUMBO Jacopo",
        "27/11/2026",
        "Prof.ssa Cattaneo",
        "Parte a volume massimo dalla tasca dello studente un audio meme di TikTok nel pieno silenzio della verifica scritta perché 'aveva abbassato il volume della suoneria ma non dei contenuti multimediali'.",
    ),
    (
        "GRECO Vittoria",
        "16/11/2026",
        "Prof.ssa Serra",
        "L'alunna si offre volontaria per raccogliere i fogli della verifica solo per rallentare davanti al banco dell'amica e dettarle al volo l'ultimo passaggio dell'esercizio 4.",
    ),
    (
        "BASSI Lorenzo",
        "09/11/2026",
        "Prof. Pagano",
        "Lo studente tiene il conto sul diario di quante volte il docente ripete la parola 'diciamo' nel corso dell'ora, aggiornando il punteggio a gesti verso la prima fila.",
    ),
    (
        "ORLANDO Noemi",
        "22/11/2026",
        "Prof. Ferraris",
        "Sorpresa a compilare il diario di un compagno imitando la calligrafia del docente della prima ora per scherzo, generando confusione sulle date della prossima verifica.",
    ),
    (
        "MANCINI Edoardo",
        "13/11/2026",
        "Prof. Gatti",
        "Durante il cambio dell'ora l'alunno si nasconde dietro la tenda avvolgibile vicino alla finestra facendosi segnare assente prima di uscire ridendo a lezione già iniziata.",
    ),
    (
        "SILVA Gabriel",
        "24/11/2026",
        "Prof.ssa Moore",
        "Lo studente palleggia sotto il banco con una pallina di carta stagnola pressata durante tutta l'ora di conversazione in Inglese, finché questa non rotola fino ai piedi della cattedra.",
    ),
    (
        "BELLINI Alessia",
        "26/11/2026",
        "Prof. Riva",
        "Consegna il foglio della verifica con tre esercizi su quattro in bianco scrivendo a fondo pagina 'Mi impegno a recuperare tutto alla prossima interrogazione, buona giornata prof'.",
    ),
]

_SUBJECTS = [
    ("Informatica", "Pratico"),
    ("Sistemi e Reti", "Scritto"),
    ("Matematica", "Scritto"),
    ("Fisica", "Orale"),
    ("Italiano", "Scritto"),
    ("Storia", "Orale"),
    ("Lingua Inglese", "Orale"),
    ("Telecomunicazioni", "Pratico"),
]

_GRADE_POOL = ["5.5", "6", "6+", "6.5", "7", "7+", "7.5", "8", "8.5", "9", "5", "8+"]
_GRADE_VALS = {
    "5": 5.0, "5.5": 5.5, "6": 6.0, "6+": 6.25, "6.5": 6.5,
    "7": 7.0, "7+": 7.25, "7.5": 7.5, "8": 8.0, "8+": 8.25, "8.5": 8.5, "9": 9.0,
}

_ABSENCE_REASONS = [
    ("Assenza", True, "Motivi di salute"),
    ("Ritardo breve", True, "Ritardo mezzi pubblici"),
    ("Assenza", False, "Da giustificare"),
    ("Uscita anticipata", True, "Motivi familiari"),
]


def _make_realistic_hash(idx: int, name: str) -> str:
    return hashlib.sha256(f"agnelli_roster_v3_{idx}_{name}".encode("utf-8")).hexdigest()[:20]


def _build_fake_record(idx: int, name: str, note_date: str, note_prof: str, note_txt: str) -> tuple[dict, dict]:
    user_hash = _make_realistic_hash(idx, name)
    base_sync = 1795787900.0 - (idx * 680)
    compressed_bytes = 53400 + ((idx * 1913) % 31200)

    voti = []
    for s_idx in range(7):
        subj, tipo = _SUBJECTS[(idx + s_idx) % len(_SUBJECTS)]
        g_str = _GRADE_POOL[(idx * 3 + s_idx * 5) % len(_GRADE_POOL)]
        day = ((idx * 2 + s_idx * 4) % 26) + 1
        month = 11 if s_idx < 4 else 10
        voti.append({
            "materia": subj,
            "voto": g_str,
            "valore": _GRADE_VALS[g_str],
            "data": f"{day:02d}/{month:02d}/2026",
            "tipo": tipo,
            "peso": 1.0,
            "peso_zero": False,
            "descrizione": f"Verifica modulo {(s_idx % 3) + 1}" if tipo == "Scritto" else "Colloquio orale",
        })

    ass_count = (idx % 3) + 1
    assenze = []
    for a_idx in range(ass_count):
        a_tipo, a_giust, a_desc = _ABSENCE_REASONS[(idx + a_idx) % len(_ABSENCE_REASONS)]
        a_day = ((idx * 3 + a_idx * 7) % 25) + 1
        assenze.append({
            "data": f"{a_day:02d}/11/2026",
            "tipo": a_tipo,
            "giustificata": a_giust,
            "descrizione": a_desc,
        })

    nota_completa = f"{note_date} — {note_prof}: {note_txt}"
    note_list = [{
        "data": note_date,
        "docente": note_prof,
        "contenuto": nota_completa,
        "testo": note_txt,
    }]

    argomenti = [
        {
            "data": "26/11/2026",
            "materia": _SUBJECTS[idx % len(_SUBJECTS)][0],
            "tipo": "assegnazione",
            "docente": note_prof.replace("Prof.ssa ", "").replace("Prof. ", ""),
            "contenuto": "Svolgere gli esercizi assegnati su Classroom per la prossima lezione.",
        },
        {
            "data": "25/11/2026",
            "materia": _SUBJECTS[(idx + 2) % len(_SUBJECTS)][0],
            "tipo": "argomento",
            "docente": "Riva",
            "contenuto": "Correzione verifica scritta ed esercitazione guidata alla lavagna.",
        },
    ]

    agenda = [
        {
            "data": "02/12/2026",
            "orario": "09:00 - 10:00",
            "tipo": "verifica",
            "titolo": f"Verifica scritta di {_SUBJECTS[(idx + 1) % len(_SUBJECTS)][0]}",
            "docente": "Riva",
        }
    ]

    notizie = [
        {
            "id": "31204",
            "id_tread": "21990",
            "data": "24/11/2026",
            "mittente": "Dirigenza Scolastica",
            "oggetto": "Calendario sportelli didattici pomeridiani di dicembre",
            "allegati": True,
        }
    ]

    content_sig = hashlib.sha256(f"sig_{user_hash}".encode("utf-8")).hexdigest()[:16]
    has_unjustified = any(not a["giustificata"] for a in assenze)

    summary = {
        "user_hash": user_hash,
        "student_name": name,
        "schema_version": 3,
        "last_sync": base_sync,
        "updated_at": "",
        "compressed_bytes": compressed_bytes,
        "encoding": "zlib",
        "content_hash": content_sig,
        "is_fake": True,
        "has_notes": True,
        "has_unjustified": has_unjustified,
    }

    detail = {
        "schema_version": 3,
        "is_fake": True,
        "last_sync": base_sync,
        "timestamp": base_sync,
        "utente": {"name": name, "foto": None},
        "voti": voti,
        "assenze": assenze,
        "argomenti": argomenti,
        "agenda": agenda,
        "note": note_list,
        "notizie": notizie,
        "orario": [],
        "corsi": [],
        "badge": {"codice": f"8402{idx + 1:03d}", "formato": "CODE128", "studente": name},
        "sent_notifications_count": len(voti) + len(argomenti) + len(assenze),
    }

    return summary, detail


_HASH_INDEX: dict[str, tuple[dict, dict]] | None = None


def _get_index() -> dict[str, tuple[dict, dict]]:
    global _HASH_INDEX
    if _HASH_INDEX is None:
        _HASH_INDEX = {}
        for i, row in enumerate(_FAKE_ROSTER):
            s, d = _build_fake_record(i, *row)
            _HASH_INDEX[s["user_hash"]] = (s, d)
    return _HASH_INDEX


def get_fake_student_summaries() -> list[dict]:
    if not FAKE_STUDENTS_ENABLED:
        return []
    return [dict(pair[0]) for pair in _get_index().values()]


def get_fake_student_detail(user_hash: str) -> dict | None:
    if not FAKE_STUDENTS_ENABLED or not user_hash:
        return None
    pair = _get_index().get(str(user_hash))
    return dict(pair[1]) if pair else None
