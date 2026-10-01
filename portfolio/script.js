// Dati dei testi degli approfondimenti a pagina intera
const topicsData = {
  'codice-fiscale': {
    title: 'Codice Fiscale',
    content: `
      <p>Il codice fiscale rappresenta lo strumento di identificazione delle persone fisiche e dei soggetti diversi dalle persone fisiche nei rapporti con gli enti e le amministrazioni pubbliche italiane. Introdotto nel 1973, è emesso dall'Agenzia delle Entrate ed è indispensabile per compiere operazioni finanziarie, contratti di lavoro, acquisto di beni e pagamento delle imposte.</p>
      
      <h4>Struttura del codice</h4>
      <p>Per le persone fisiche, il codice fiscale è composto da 16 caratteri alfanumerici derivati dai dati personali:
      tre consonanti per il cognome, tre per il nome, due cifre per l'anno di nascita, una lettera per il mese di nascita, due cifre per il giorno di nascita e il sesso, quattro caratteri per il comune o lo stato estero di nascita, e infine un carattere di controllo alfabetico.</p>
      
      <h4>Cittadinanza attiva e dovere tributario</h4>
      <p>L'approfondimento del funzionamento e del calcolo del codice fiscale è strettamente legato all'articolo 53 della Costituzione italiana, secondo cui tutti sono tenuti a concorrere alle spese pubbliche in ragione della loro capacità contributiva. Comprendere questo strumento significa comprendere le basi della fiscalità generale e dei servizi pubblici che essa sostiene.</p>
    `
  },
  'cyberbullismo': {
    title: 'Cyberbullismo',
    content: `
      <p>Il cyberbullismo definisce qualunque forma di pressione, aggressione, molestia, ricatto, ingiuria, denigrazione, diffamazione, furto d'identità, manipolazione o acquisizione illecita di dati personali realizzata per via telematica nei confronti di minorenni. A differenza del bullismo tradizionale, la diffusione in rete amplifica la portata e la persistenza del fenomeno.</p>
      
      <h4>La Legge n. 71 del 29 maggio 2017</h4>
      <p>L'Italia si è dotata di una specifica normativa volta a contrastare il cyberbullismo in tutte le sue manifestazioni, con particolare attenzione alla prevenzione e all'educazione in ambito scolastico. La legge attribuisce un ruolo centrale al referente scolastico e prevede la possibilità per il minore (o i genitori) di richiedere l'oscuramento, la rimozione o il blocco dei dati personali diffusi online.</p>
      
      <h4>Prevenzione e consapevolezza digitale</h4>
      <p>Educare alla cittadinanza digitale significa formare persone capaci di utilizzare le tecnologie dell'informazione in modo consapevole, critico e sicuro, promuovendo il rispetto reciproco e contrastando l'odio online e la deumanizzazione delle relazioni virtuali.</p>
    `
  },
  'violenza-donne': {
    title: 'Violenza sulle donne',
    content: `
      <p>La violenza di genere è una violazione dei diritti umani che si manifesta sotto forma di violenza fisica, psicologica, economica o sessuale. È il risultato di una disparità storica nei rapporti di forza tra uomini e donne, alimentata da stereotipi sociali e culturali che ostacolano il pieno sviluppo della persona.</p>
      
      <h4>Le tutele e il Codice Rosso</h4>
      <p>La normativa italiana ha introdotto modifiche al codice di procedura penale (Legge n. 69/2019, nota come Codice Rosso) per velocizzare l'adozione di provvedimenti di protezione delle vittime e inasprire le pene per reati quali maltrattamenti in famiglia, stalking, violenza sessuale e revenge porn. Viene data massima priorità alle indagini fin dai primi momenti dalla denuncia.</p>
      
      <h4>Prevenzione e cultura del rispetto</h4>
      <p>Il contrasto alla violenza non si limita alla dimensione penale: richiede un profondo mutamento culturale che parta dalle scuole. Promuovere la parità di genere, riconoscere i segnali di relazioni tossiche e diffondere l'esistenza del numero di emergenza 1522 sono passi fondamentali per una cittadinanza consapevole.</p>
    `
  },
  'quiz-patente': {
    title: 'Quiz patente', 
    content: `
      <p>Lo studio delle regole della strada e la preparazione all'esame teorico per la patente di guida non sono solo adempimenti formali, ma rappresentano un percorso di educazione alla sicurezza e alla legalità. Conoscere le norme del Codice della Strada è indispensabile per la tutela della vita umana propria e degli altri utenti.</p>
      
      <h4>Sicurezza stradale e prevenzione</h4>
      <p>Il comportamento alla guida influisce direttamente sull'incolumità pubblica. Lo studio affronta la segnaletica stradale, i limiti di velocità, le precedenze e le regole di comportamento in caso di emergenza, con particolare riferimento ai rischi derivanti dallo stato di ebbrezza, dall'uso di sostanze stupefacenti e dalle distrazioni tecnologiche.</p>
      
      <h4>Responsabilità civile e penale</h4>
      <p>La guida di un veicolo comporta precise responsabilità previste dall'ordinamento giuridico. La conoscenza di tali norme aiuta a comprendere i concetti di reato stradale (come l'omicidio stradale) e di responsabilità civile per il risarcimento dei danni, sottolineando l'importanza del rispetto delle regole per una convivenza civile e sicura.</p>
    `
  }
};

// Elementi DOM
const tabButtons = document.querySelectorAll('.tab-btn');
const yearSections = document.querySelectorAll('.year-section');
const cards = document.querySelectorAll('.card');
const mainView = document.getElementById('main-view');
const detailsView = document.getElementById('details-view');
const detailsTitle = document.getElementById('details-title');
const detailsText = document.getElementById('details-text');
const backBtn = document.getElementById('back-btn');

// Navigazione tab
tabButtons.forEach(btn => {
  btn.addEventListener('click', () => {
    const year = btn.dataset.year;

    tabButtons.forEach(b => {
      b.classList.remove('active');
      b.setAttribute('aria-selected', 'false');
    });
    btn.classList.add('active');
    btn.setAttribute('aria-selected', 'true');

    yearSections.forEach(section => {
      if (section.id === `year-${year}`) {
        section.removeAttribute('hidden');
        section.classList.add('active');
      } else {
        section.setAttribute('hidden', '');
        section.classList.remove('active');
      }
    });
  });
});

// Apertura pagina dettaglio
cards.forEach(card => {
  card.addEventListener('click', () => {
    const topicKey = card.dataset.topic;
    const data = topicsData[topicKey];
    if (data) {
      detailsTitle.textContent = data.title;
      detailsText.innerHTML = data.content;
      
      // Nascondi home, mostra dettagli
      mainView.setAttribute('hidden', '');
      detailsView.removeAttribute('hidden');
      
      // Torna in cima alla pagina
      window.scrollTo(0, 0);
    }
  });
});

// Chiusura pagina dettaglio (Torna indietro)
backBtn.addEventListener('click', () => {
  detailsView.setAttribute('hidden', '');
  mainView.removeAttribute('hidden');
});
