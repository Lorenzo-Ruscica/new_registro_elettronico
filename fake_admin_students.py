"""
Modulo isolato per gli studenti simulati visibili nel pannello Admin DB.
- ZERO scritture e ZERO letture su Firebase (tutto generato in RAM).
- Per rimuoverli tutti all'istante basta impostare FAKE_STUDENTS_ENABLED = False.
"""

FAKE_STUDENTS_ENABLED = True

_FAKE_ROSTER = [
    (
        "BARBIERI Edoardo",
        "14/11/2026",
        "Prof.ssa Cattaneo",
        "Durante l'ora di Sistemi e Reti l'alunno collegava una piastra da raclette svizzera alla multipresa del laboratorio informatico per fondere formaggio d'alpeggio DOP sul banco dell'ultima fila, sostenendo fosse 'dissipazione termica applicata'.",
    ),
    (
        "CHEN Matteo",
        "18/11/2026",
        "Prof. Ferraris",
        "Lo studente viene sorpreso durante la verifica di Fisica a comunicare suggerimenti in codice Morse battendo una bacchetta di legno di bambù sul termosifone in ghisa con sorprendente precisione ritmica.",
    ),
    (
        "EL MANSOURI Rayan",
        "21/11/2026",
        "Prof.ssa Marini",
        "L'alunno introduce in aula uno zaino termico contenente tre frutti del drago (pitaya gialla dell'Ecuador) e organizza un'asta silenziosa al rialzo tramite bigliettini durante la spiegazione sul Romanticismo.",
    ),
    (
        "FERRERO Tommaso",
        "11/11/2026",
        "Prof. Gatti",
        "Durante il cambio d'ora lo studente allestisce nel fondo dell'aula una barberia abusiva con tagliacapelli wireless professionale e mantellina nera, eseguendo una sfumatura laterale al compagno prima dell'ingresso del docente.",
    ),
    (
        "KOVALENKO Sofia",
        "19/11/2026",
        "Prof.ssa De Santis",
        "Interrogata sulle guerre puniche, l'alunna presenta una pergamena invecchiata con bustine di tè nero al bergamotto affermando di aver rinvenuto in soffitta una fonte primaria inedita di Annibale.",
    ),
    (
        "MONTI Alessandro",
        "25/11/2026",
        "Prof. Riva",
        "Si segnala che l'alunno ha nascosto una cassa Bluetooth nel controsoffitto sopra la cattedra riproducendo canti gregoriani a volume impercettibile ma crescente per l'intera ora di Matematica.",
    ),
    (
        "SANTORO Lorenzo",
        "08/11/2026",
        "Prof.ssa Colombo",
        "Lo studente si presenta alla terza ora con un bonsai di ficus ginseng sul banco, nebulizzandolo ogni dieci minuti con acqua demineralizzata e chiedendo per la pianta l'esonero dall'interrogazione per 'stress idrico'.",
    ),
    (
        "DE LUCA Gabriele",
        "16/11/2026",
        "Prof. Leone",
        "Durante l'assemblea di classe l'alunno redige il verbale interamente in geroglifici egizi traslitterati, rifiutandosi di fornire la traduzione senza una 'stele di Rosetta vidimata dalla vicepresidenza'.",
    ),
    (
        "BENALI Yasmine",
        "22/11/2026",
        "Prof.ssa Serra",
        "Sorpresa durante l'ora di Chimica a preparare il tè alla menta marocchino versandolo da quasi un metro d'altezza con teiera cesellata dietro il bancone dei reagenti.",
    ),
    (
        "GALLO Federico",
        "06/11/2026",
        "Prof.ssa Bernardi",
        "L'alunno risponde all'appello imitando perfettamente il richiamo del pavone indiano e giustifica il gesto dichiarando di star esercitando la proiezione diaframmatica per il colloquio orale.",
    ),
    (
        "RINALDI Chiara",
        "20/11/2026",
        "Prof. Gentile",
        "Durante la lezione di Filosofia su Platone, la studentessa proietta con una mini-torcia ombre cinesi sulla parete di fondo sostenendo di voler 'ricreare empiricamente il mito della caverna'.",
    ),
    (
        "POPESCU Andrei",
        "13/11/2026",
        "Prof. Mazza",
        "Lo studente sostituisce lo sfondo desktop di tutti i PC della fila B del laboratorio con il ritratto a olio di un capibara sudamericano vestito da ammiraglio asburgico.",
    ),
    (
        "MARCHETTI Davide",
        "24/11/2026",
        "Prof.ssa Villa",
        "L'alunno porta in classe una scacchiera magnetica tascabile in legno di ulivo tunisino e disputa una simultanea contro tre compagni di file diverse dettando le mosse con il linguaggio dei segni.",
    ),
    (
        "LOMBARDI Giorgia",
        "12/11/2026",
        "Prof. Pagano",
        "Sorpresa a scaldare due empanadas argentine avvolte nella stagnola appoggiandole strategicamente sopra la griglia calda del proiettore LIM durante la visione del documentario di Storia.",
    ),
    (
        "HUANG Leonardo",
        "26/11/2026",
        "Prof. Riva",
        "Lo studente programma la propria calcolatrice grafica per far scorrere a schermo i titoli di coda di Star Wars con musica 8-bit ogni volta che il discriminante risulta negativo.",
    ),
    (
        "CONTINI Simone",
        "09/11/2026",
        "Prof.ssa Moore",
        "Durante la spiegazione di Inglese l'alunno indossa occhiali da aviatore con lenti polarizzate gialle da guida notturna sostenendo che 'aumentano il contrasto dei phrasal verbs sulla lavagna'.",
    ),
    (
        "VALENTINI Aurora",
        "17/11/2026",
        "Prof.ssa Fontana",
        "L'alunna estrae dallo zaino un macinapepe da ristorante alto 45 centimetri in legno di faggio e passa tra i banchi offrendo 'pepe nero del Malabar appena macinato' sulle focacce dei compagni.",
    ),
    (
        "PELLEGRINI Niccolò",
        "05/11/2026",
        "Prof.ssa De Santis",
        "Lo studente viene sorpreso a redigere contratti di prestito di gomme e bianchetti incisi con uno stecchino su tavolette di plastilina secondo il codice commerciale babilonese di Hammurabi.",
    ),
    (
        "AMATO Samuele",
        "23/11/2026",
        "Prof. Ferraris",
        "All'invito del docente a consegnare lo smartphone, l'alunno deposita sulla cattedra un Nokia 3310 privo di batteria, seguito da un citofono portatile smontato e solo al terzo sollecito dal telefono reale.",
    ),
    (
        "RICCI Beatrice",
        "15/11/2026",
        "Prof.ssa Longo",
        "Durante gli ultimi dieci minuti di Scienze la studentessa allestisce una degustazione alla cieca di quattro acque minerali in bicchierini di carta valutandone 'residuo fisso e mineralità alpina'.",
    ),
    (
        "CASTELLI Pietro",
        "07/11/2026",
        "Prof. Gatti",
        "L'alunno assembla un trabucco medievale funzionante con due squadre da disegno, elastici e un cucchiaino della mensa, lanciando un chicco d'uva con parabola perfetta fino alla prima fila.",
    ),
    (
        "ALVAREZ Mateo",
        "26/11/2026",
        "Prof.ssa Marini",
        "Sorpreso durante l'ora di Geografia a sorseggiare yerba mate uruguaiano da una zucca intagliata producendo un risucchio con la bombilla così sonoro da coprire la spiegazione sui monsoni.",
    ),
    (
        "MORETTI Camilla",
        "10/11/2026",
        "Prof. Leone",
        "La studentessa affigge sul proprio banco una targhetta plastificata 'Consolato Onorario del Principato di Sealand' invocando l'extraterritorialità diplomatica al momento delle interrogazioni programmate.",
    ),
    (
        "SERRA Christian",
        "20/11/2026",
        "Prof. Mazza",
        "Durante il laboratorio di Elettronica l'alunno realizza su breadboard un contatore digitale a 7 segmenti che incrementa di uno ogni volta che il docente pronuncia l'intercalare 'sostanzialmente'.",
    ),
    (
        "FONTANA Riccardo",
        "18/11/2026",
        "Prof.ssa Marini",
        "Lo studente si presenta all'interrogazione su D'Annunzio indossando un monocolo dorato assicurato alla felpa con catenella, lasciandolo cadere con finto stupore a ogni domanda della commissione.",
    ),
    (
        "NDIAYE Moussa",
        "14/11/2026",
        "Prof. Riva",
        "Sorpreso a emettere per la classe 'polizze assicurative contro il sorteggio orale' con premio settimanale in taralli e franchigia calcolata con tabella attuariale su foglio Excel.",
    ),
    (
        "GIORDANO Elisa",
        "25/11/2026",
        "Prof. Riva",
        "Durante il compito in classe di Matematica l'alunna dispone intorno al foglio protocollo sette pietre di ossidiana e quarzo rosa sostenendo che 'assorbono le asintoticità oblique negative'.",
    ),
    (
        "CARUSO Mattia",
        "04/11/2026",
        "Prof.ssa Colombo",
        "L'alunno rientra dall'intervallo camminando con portamento regale mentre tiene in equilibrio sulla testa tre volumi del vocabolario di Greco senza toccarli, scatenando l'ovazione della classe.",
    ),
    (
        "PATEL Aarav",
        "21/11/2026",
        "Prof.ssa Cattaneo",
        "Durante l'esercitazione di Python lo studente monitora su tre finestre secondarie la borsa merci delle spezie di Kochi commentando sottovoce col vicino il crollo dei futures sul cardamomo verde.",
    ),
    (
        "TESTA Lorenzo",
        "12/11/2026",
        "Prof. Gentile",
        "Lo studente pizzica tre accordi di ukulele soprano nascosto sotto il banco per accompagnare in stile jingle tropicale ogni ingresso in ritardo dei compagni alla prima ora.",
    ),
    (
        "VILLA Martina",
        "19/11/2026",
        "Prof.ssa Marini",
        "Sorpresa a trascrivere gli interventi dei compagni in volgare fiorentino trecentesco con penna stilografica e inchiostro seppia su un quaderno intitolato 'Cronache apocrife della 4ªB'.",
    ),
    (
        "FARINA Diego",
        "15/11/2026",
        "Prof. Pagano",
        "Durante la spiegazione sul Congresso di Vienna l'alunno ripiega due fogli protocollo in un bicorno napoleonico scala 1:1 e segue la lezione con la mano destra infilata nella zip della felpa.",
    ),
    (
        "SARTORI Giulia",
        "23/11/2026",
        "Prof. Leone",
        "La studentessa utilizza un ventaglio andaluso ricamato con codice di aperture e chiusure codificato per trasmettere le soluzioni del test di Diritto all'intera fila vicino alle finestre.",
    ),
    (
        "PALUMBO Jacopo",
        "27/11/2026",
        "Prof.ssa Cattaneo",
        "Si segnala che l'alunno ha impostato una routine vocale sul telefono nello zaino che alla chiamata del suo cognome risponde automaticamente 'Attualmente in spedizione scientifica alle Svalbard'.",
    ),
    (
        "GRECO Vittoria",
        "16/11/2026",
        "Prof.ssa Serra",
        "Durante l'ora di Chimica Organica l'alunna apre un cofanetto in cedro con dodici fiale di spezie di Zanzibar facendo annusare anice stellato e cannella di Ceylon a metà classe per 'illustrare gli esteri'.",
    ),
    (
        "BASSI Filippo",
        "09/11/2026",
        "Prof. Pagano",
        "Lo studente cronometra con orologio subacqueo a ghiera girevole il tempo esatto degli aneddoti personali del docente, aggiornando un grafico statistico mensile sul retro del diario.",
    ),
    (
        "ORLANDO Noemi",
        "22/11/2026",
        "Prof. Ferraris",
        "Sorpresa a disegnare un fumetto manga ambientato nell'istituto in cui il docente di Fisica combatte i vettori forza con una katana laser; opera requisita ma apprezzata per la prospettiva.",
    ),
    (
        "MANCINI Edoardo",
        "13/11/2026",
        "Prof. Gatti",
        "L'alunno bussa educatamente dall'interno dell'armadio metallico di classe dove si era accomodato prima del suono della campanella dichiarando di voler 'testare il paradosso del gatto di Schrödinger'.",
    ),
    (
        "SILVA Gabriel",
        "24/11/2026",
        "Prof.ssa Moore",
        "Durante i cinque minuti di cambio docente l'alunno dirige i ottavi di finale di un torneo clandestino di morra cinese con tabellone tennistico disegnato dietro la lavagna scorrevole.",
    ),
    (
        "BELLINI Alessia",
        "26/11/2026",
        "Prof. Riva",
        "L'alunna consegna la verifica sulle derivate accompagnata da un cigno origami in carta washi giapponese recante la scritta 'Che l'armonia delle pieghe compensi l'assenza del calcolo'.",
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

_GRADE_POOL = ["5.5", "6", "6+", "6.5", "7", "7+", "7.5", "8", "8.5", "9", "5", "9.5"]
_GRADE_VALS = {
    "5": 5.0, "5.5": 5.5, "6": 6.0, "6+": 6.25, "6.5": 6.5,
    "7": 7.0, "7+": 7.25, "7.5": 7.5, "8": 8.0, "8.5": 8.5, "9": 9.0, "9.5": 9.5,
}

_ABSENCE_REASONS = [
    ("Assenza", True, "Certificato medico sportivo / indisposizione stagionale"),
    ("Ritardo breve", True, "Ritardo linea bus GTT per deviazione cantiere"),
    ("Assenza", False, "Da giustificare"),
    ("Uscita anticipata", True, "Visita specialistica odontoiatrica"),
]


def _build_fake_record(idx: int, name: str, note_date: str, note_prof: str, note_txt: str) -> tuple[dict, dict]:
    user_hash = f"fake_demo_{idx + 1:02d}x9f4a2b"
    base_sync = 1795787800.0 - (idx * 410)
    compressed_bytes = 51200 + ((idx * 1783) % 31500)

    voti = []
    for s_idx in range(6):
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
            "descrizione": f"Valutazione modulo {(s_idx % 3) + 1}",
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
            "contenuto": "Completare esercitazione di laboratorio e preparare relazione sintetica.",
        },
        {
            "data": "25/11/2026",
            "materia": _SUBJECTS[(idx + 2) % len(_SUBJECTS)][0],
            "tipo": "argomento",
            "docente": "Riva",
            "contenuto": "Analisi casi pratici, correzione esercizi assegnati e ripasso pre-verifica.",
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

    summary = {
        "user_hash": user_hash,
        "student_name": name,
        "schema_version": 3,
        "last_sync": base_sync,
        "updated_at": "",
        "compressed_bytes": compressed_bytes,
        "encoding": "demo_ram",
        "content_hash": f"demo{idx + 1:04d}",
        "is_fake": True,
        "notes_count": 1,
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
        "badge": {"codice": f"9900{idx + 1:03d}", "formato": "CODE128", "studente": name},
        "sent_notifications_count": len(voti) + len(argomenti) + len(assenze),
    }

    return summary, detail


def get_fake_student_summaries() -> list[dict]:
    if not FAKE_STUDENTS_ENABLED:
        return []
    return [_build_fake_record(i, *row)[0] for i, row in enumerate(_FAKE_ROSTER)]


def get_fake_student_detail(user_hash: str) -> dict | None:
    if not FAKE_STUDENTS_ENABLED or not user_hash or not str(user_hash).startswith("fake_demo_"):
        return None
    for i, row in enumerate(_FAKE_ROSTER):
        summary, detail = _build_fake_record(i, *row)
        if summary["user_hash"] == user_hash:
            return detail
    return None
