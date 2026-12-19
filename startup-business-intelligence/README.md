# Startup BI Project â€” Project work L-31, Tema 1, Traccia 21

Prototipo di Business Intelligence per una startup digitale di servizi on-demand: dati sintetici â†’ CSV â†’ ETL e validazione â†’ data warehouse SQLite a stella â†’ query SQL â†’ dashboard Bokeh interattiva in HTML.

## 1. Avvio in pochi minuti

Prerequisito: Python 3.10â€“3.12 (verificato con Python 3.12). SQLite Ã¨ incluso in Python; l'unica libreria esterna necessaria al prototipo Ã¨ Bokeh 3.6.3. Aprire il terminale nella cartella estratta (quella che contiene questo README).

```bash
python -m pip install -r requirements.txt
python generatore_dati.py
python etl_data_warehouse.py
python analisi.py
python dashboard_app.py
python test_progetto.py
```

Su Windows, se il comando `python` non Ã¨ disponibile, usare `py`; su macOS/Linux usare `python3` se necessario. Ãˆ consigliato un ambiente virtuale (`python -m venv .venv`) ma non Ã¨ obbligatorio. Non serve installare un server SQLite.

Aprire quindi `dashboard.html` con Chrome, Edge, Firefox o Safari. Il file incorpora le librerie BokehJS, non richiede un server e funziona offline. Sono selezionabili due date (estremi inclusi), una zona e una categoria; "Azzera filtri" ripristina il trimestre. Tutti i KPI e i grafici si aggiornano; media e quota ricorrenti non definite sono visualizzate con un trattino. Il caso con zero richieste o periodo invertito mostra un messaggio esplicito.

La cartella contiene giÃ  gli output generati: per consultare la dashboard basta aprire l'HTML, senza installare nulla. I comandi sopra permettono di rigenerare l'intera pipeline. Per cambiare i CSV occorre rieseguire generatore, ETL, analisi e dashboard nell'ordine indicato. L'HTML non interroga il database in tempo reale; Ã¨ un'istantanea interattiva ricreata dall'ultimo caricamento.

## 2. File

| File | Funzione |
|---|---|
| generatore_dati.py | Dati sintetici, quattro CSV e manifest |
| dati/clienti.csv | 450 clienti fittizi |
| dati/fornitori.csv | 320 fornitori fittizi |
| dati/operatori.csv | 340 operatori fittizi |
| dati/richieste.csv | 600 richieste fittizie |
| manifest.json | Seed, periodo, conteggi e hash SHA-256 dei CSV |
| schema.sql | DDL del modello a stella e vista analitica |
| etl_data_warehouse.py | Estrazione da file, pulizia, validazione, caricamento atomico SQLite |
| startup_dw.db | Data warehouse prodotto dall'ETL |
| validation_report.txt | Esito dei controlli ETL |
| queries.sql | Interrogazioni SQL nominali e parametrizzate |
| analisi.py | Esecuzione delle query ed esportazione risultati |
| risultati.json | Risultati delle query sul trimestre completo |
| dashboard_app.py | Generazione dashboard Bokeh standalone |
| filtri.js | Callback JavaScript per aggiornare i dati lato browser |
| dashboard.html | Dashboard pronta all'uso |
| dashboard_panorama.png / dashboard_filtrata.png | Screenshot reali del prototipo completo e filtrato |
| test_progetto.py / test_report.txt | Test automatici Python e relativo esito |
| test_dashboard.py / test_dashboard_report.txt | Test facoltativo HTML su Chromium e relativo esito |
| requirements.txt | Dipendenza esterna |

## 3. Dati e scelte di modellazione

- Seed **7312026**, richieste dal **1Â° giugno al 31 agosto 2026**, 92 giorni.
- Zone: Milano, Roma, Torino, Bologna, Napoli. Categorie: Manutenzione, Pulizie, Supporto IT, Consegne.
- Tutti i nomi sono etichette inventate (per esempio Cliente_1), non persone reali. Le iscrizioni precedono le richieste. Ogni fornitore e operatore ha zona e servizio coerenti con la richiesta. I giorni feriali e le ore dalle 10 alle 18 hanno peso maggiore nel campionamento.
- Stato "Completato": servizio erogato; "In ritardo": servizio erogato tardivamente; "Annullato": non erogato, durata non disponibile, incasso zero. Gli importi sono sintetici: non si simulano imposte, rimborsi o costi.
- La granularitÃ  di `fact_richieste` Ã¨ una riga per richiesta; le chiavi esterne puntano a Cliente, Fornitore, Operatore e Tempo. Zona e categoria sono conservate anche nel fatto, per filtrare il contesto della richiesta e facilitare la lettura. La dimensione Tempo ha una riga per timestamp distinto, non necessariamente per richiesta. Gli importi sono memorizzati in centesimi interi e mostrati in euro.
- Il manifest contiene gli hash SHA-256 **dei quattro CSV**, non del DB o dell'HTML; la rigenerazione dei CSV con gli stessi parametri produce gli stessi dati. L'HTML puÃ² variare byte per byte per gli identificativi interni di Bokeh pur mantenendo gli stessi risultati.

## 4. Definizioni degli indicatori

| Indicatore | Definizione |
|---|---|
| Richieste totali | Conteggio di tutte le richieste selezionate, incluso lo stato annullato |
| Incassi totali | Somma degli importi dei servizi erogati; zero per annullamenti |
| Tempo medio | AVG della durata delle richieste erogate; SQL esclude NULL |
| Clienti attivi | Numero di clienti distinti con almeno una richiesta selezionata |
| Clienti ricorrenti | Numero di clienti distinti con almeno due richieste selezionate / clienti attivi Ã— 100 |
| Top 5 fornitori | Primi cinque per incassi positivi; paritÃ  risolta ordinando per identificativo |

La quota ricorrenti Ã¨ un indicatore semplificato entro la finestra, non la retention di coorte e non la percentuale di clienti attivi sul database anagrafico.

## 5. Query SQL e controlli

`analisi.py` carica le sezioni nominate di `queries.sql` e associa ai segnaposto i parametri. Per esempio:

```bash
python analisi.py --inizio 2026-07-01 --fine 2026-07-31 --zona Roma --categoria Pulizie
```

SQLite applica i vincoli di chiave primaria/esterna e i CHECK. L'ETL controlla gli hash degli input, i conteggi, i campi obbligatori, i duplicati, i tipi e domini, le date, l'esistenza delle chiavi referenziate, la coerenza di zona/categoria e la riconciliazione degli importi. Le righe non valide vengono rifiutate: non vengono eliminate in modo silenzioso. La validazione si conclude prima della sostituzione del DB precedente. L'esito Ã¨ registrato in `validation_report.txt`.

Il test automatico verifica anche il rifiuto di un CSV manomesso in una cartella temporanea. In aggiunta, il test facoltativo della dashboard puÃ² essere eseguito installando Playwright e Chromium:

```bash
python -m pip install playwright==1.51.0
python -m playwright install chromium
python test_dashboard.py
```

I risultati SQL sono confrontati nel browser con tutte le card e i principali grafici, anche dopo aver combinato i filtri. Playwright serve solamente al test e alla cattura degli screenshot, non al funzionamento della dashboard.

## 6. Pubblicazione su GitHub e consegna

La presente revisione Ã¨ allineata al nuovo elaborato tecnico e ai risultati riproducibili riportati nel progetto. Per pubblicarla:
1. Accedere al repository esistente `gabrielefrancesco/startup-bi-project` come titolare o collaboratore autorizzato.
2. Sostituire tutti i file precedenti con i corrispondenti aggiornati e caricare i nuovi file, conservando la cartella `dati/`. Non inserire l'intero ZIP come unico elemento: il docente deve poter visualizzare direttamente script e output.
3. Controllare che il branch principale contenga tutti i file indicati sotto la sezione 2. Non caricare ambiente virtuale, cache Python o credenziali.
4. Scaricare la versione pubblicata in una cartella nuova, seguire i comandi della sezione 1 e confrontare `risultati.json`, lo stato dei test e gli indicatori della dashboard con il testo e le figure della tesi.
5. Verificare che gli snippet commentati, gli screenshot e le osservazioni numeriche dell'elaborato coincidano con i file pubblicati.
