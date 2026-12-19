"""Legge, pulisce, valida e carica i CSV nello schema a stella SQLite."""
import csv
import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from generatore_dati import CAMPI, NUMERI, ZONE, CATEGORIE, STATI, SEED, INIZIO, FINE, sha256

BASE = Path(__file__).resolve().parent
DB = BASE / "startup_dw.db"
REPORT = BASE / "validation_report.txt"


def verifica(condizione, messaggio):
    if not condizione:
        raise ValueError(messaggio)


def canonico(valore, ammessi):
    # Normalizza spazi e maiuscole, rifiutando valori fuori dominio.
    chiave = " ".join(valore.split()).casefold()
    mappa = {v.casefold(): v for v in ammessi}
    verifica(chiave in mappa, f"Valore fuori dominio: {valore!r}")
    return mappa[chiave]


def id_positivo(valore):
    numero = int(valore)
    verifica(numero > 0, f"Identificativo non positivo: {valore}")
    return numero


def leggi_csv(nome):
    path = BASE / "dati" / f"{nome}.csv"
    with path.open(encoding="utf-8-sig", newline="") as file:
        lettore = csv.DictReader(file)
        verifica(lettore.fieldnames == CAMPI[nome], f"Intestazione non attesa: {nome}")
        righe = []
        for n, riga in enumerate(lettore, 2):
            verifica(None not in riga and None not in riga.values(), f"Riga malformata: {nome} {n}")
            righe.append({k: v.strip() for k, v in riga.items()})
    return righe


def prepara(report):
    manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
    verifica(manifest["seed"] == SEED and manifest["periodo"] == [INIZIO.isoformat(), FINE.isoformat()], "Parametri manifest diversi dal generatore")
    verifica(set(manifest["file"]) == {f"dati/{n}.csv" for n in NUMERI}, "Elenco CSV nel manifest non corretto")
    clienti, fornitori, operatori, richieste = {}, {}, {}, []
    tabelle = {}
    for nome, atteso in NUMERI.items():
        relativo = f"dati/{nome}.csv"
        info = manifest["file"][relativo]
        verifica(sha256(BASE / relativo) == info["sha256"], f"SHA-256 non corrispondente: {relativo}")
        righe = leggi_csv(nome)
        verifica(len(righe) == info["record"] == atteso, f"Conteggio non coerente: {nome}")
        tabelle[nome] = righe
        report.append(f"OK {relativo}: {len(righe)} record; SHA-256 verificato.")

    for r in tabelle["clienti"]:
        i = id_positivo(r["id_cliente"])
        verifica(i not in clienti and bool(r["nome"]), f"Cliente duplicato o nome mancante: {i}")
        iscrizione = date.fromisoformat(r["data_registrazione"])
        clienti[i] = (i, r["nome"], canonico(r["zona"], ZONE), iscrizione.isoformat())
    for r in tabelle["fornitori"]:
        i = id_positivo(r["id_fornitore"])
        verifica(i not in fornitori and bool(r["nome_fornitore"]), f"Fornitore duplicato o nome mancante: {i}")
        fornitori[i] = (i, r["nome_fornitore"], canonico(r["categoria"], CATEGORIE), canonico(r["zona"], ZONE))
    for r in tabelle["operatori"]:
        i = id_positivo(r["id_operatore"])
        verifica(i not in operatori and bool(r["nome_operatore"]), f"Operatore duplicato o nome mancante: {i}")
        operatori[i] = (i, r["nome_operatore"], canonico(r["zona"], ZONE),
                        canonico(r["tipo_attivita"], CATEGORIE), canonico(r["livello"], ["Junior", "Senior", "Expert"]))

    ids = set()
    for r in tabelle["richieste"]:
        i, ic, iff, io = [id_positivo(r[k]) for k in ("id_richiesta", "id_cliente", "id_fornitore", "id_operatore")]
        verifica(i not in ids, f"Richiesta duplicata: {i}")
        ids.add(i)
        verifica(ic in clienti and iff in fornitori and io in operatori, f"Chiave esterna assente: richiesta {i}")
        ts = datetime.fromisoformat(r["data_ora"])
        verifica(ts.tzinfo is None and INIZIO <= ts.date() <= FINE, f"Data non valida: {i}")
        verifica(date.fromisoformat(clienti[ic][3]) <= ts.date(), f"Richiesta precedente all'iscrizione: {i}")
        zona, categoria, stato = canonico(r["zona"], ZONE), canonico(r["categoria"], CATEGORIE), canonico(r["stato"], STATI)
        verifica(clienti[ic][2] == fornitori[iff][3] == operatori[io][2] == zona
                 and fornitori[iff][2] == operatori[io][3] == categoria, f"Zona o categoria incoerente: {i}")
        # Decimal evita arrotondamenti binari; il warehouse memorizza centesimi interi.
        importo = Decimal(r["importo"].replace(",", "."))
        verifica(importo.is_finite() and importo >= 0 and importo == importo.quantize(Decimal("0.01")), f"Importo non valido: {i}")
        durata = int(r["tempo_erogazione_min"]) if r["tempo_erogazione_min"] else None
        verifica((stato == "Annullato" and importo == 0 and durata is None)
                 or (stato != "Annullato" and importo > 0 and durata is not None and durata > 0),
                 f"Importo/durata incompatibili con lo stato: {i}")
        richieste.append((i, ic, iff, io, ts, zona, categoria, stato, durata, int(importo * 100)))

    report.extend(["OK identificativi positivi e univoci; campi obbligatori valorizzati.",
                   "OK tipi, date e domini normalizzati; tutte le richieste nel periodo.",
                   "OK chiavi esterne, iscrizioni e coerenza territoriale/categoria.",
                   "OK importi, durate e stato; annullate senza incasso né tempo osservato."])
    return clienti, fornitori, operatori, richieste


def crea_e_popola_dw():
    report = ["REPORT DI VALIDAZIONE ETL", f"Seed: {SEED}; periodo: {INIZIO} – {FINE}"]
    tmp = BASE / "startup_dw.tmp.db"
    try:
        # Validazione prima del caricamento; in caso di errore il DB precedente resta intatto.
        clienti, fornitori, operatori, richieste = prepara(report)
        tmp.unlink(missing_ok=True)
        conn = sqlite3.connect(tmp)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))
            with conn:
                conn.executemany("INSERT INTO dim_cliente VALUES (?, ?, ?, ?)", clienti.values())
                conn.executemany("INSERT INTO dim_fornitore VALUES (?, ?, ?, ?)", fornitori.values())
                conn.executemany("INSERT INTO dim_operatore VALUES (?, ?, ?, ?, ?)", operatori.values())
                # Una sola riga temporale per timestamp distinto, riusata nei fatti.
                tempi = {ts: n for n, ts in enumerate(sorted({r[4] for r in richieste}), 1)}
                conn.executemany("INSERT INTO dim_tempo VALUES (?, ?, ?, ?, ?)",
                    [(n, ts.isoformat(sep=" "), ts.date().isoformat(), ts.hour, ts.strftime("%Y-%m"))
                     for ts, n in tempi.items()])
                conn.executemany("INSERT INTO fact_richieste VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(i, ic, iff, io, tempi[ts], z, cat, st, dur, imp)
                     for i, ic, iff, io, ts, z, cat, st, dur, imp in richieste])
                for tab, atteso in [("dim_cliente", len(clienti)), ("dim_fornitore", len(fornitori)),
                                    ("dim_operatore", len(operatori)), ("dim_tempo", len(tempi)), ("fact_richieste", len(richieste))]:
                    n = conn.execute(f"SELECT COUNT(*) FROM {tab}").fetchone()[0]
                    verifica(n == atteso, f"Conteggio errato in {tab}")
                    report.append(f"OK {tab}: {n} righe caricate.")
                verifica(not conn.execute("PRAGMA foreign_key_check").fetchall(), "Violazione chiavi esterne SQLite")
                verifica(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Database non integro")
                verifica(conn.execute("SELECT COUNT(*) FROM v_richieste").fetchone()[0] == len(richieste), "Join incompleto")
                # Riconciliazione della misura monetaria tra sorgenti e warehouse.
                verifica(conn.execute("SELECT SUM(importo_centesimi) FROM fact_richieste").fetchone()[0]
                         == sum(r[-1] for r in richieste), "Importi non riconciliati")
        finally:
            conn.close()
        tmp.replace(DB)
        report.extend(["OK PRAGMA foreign_key_check; integrity_check; join e importi riconciliati.", "ESITO: SUPERATO"])
    except Exception as errore:
        tmp.unlink(missing_ok=True)
        report.extend([f"ERRORE: {errore}", "ESITO: NON SUPERATO"])
        raise
    finally:
        REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
        print("\n".join(report))


if __name__ == "__main__":
    crea_e_popola_dw()
