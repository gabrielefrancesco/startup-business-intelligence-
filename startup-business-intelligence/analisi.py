"""Esegue le interrogazioni SQL parametrizzate; esporta i risultati riproducibili."""
import argparse
import json
import re
import sqlite3
from pathlib import Path
from generatore_dati import INIZIO, FINE, ZONE, CATEGORIE

BASE = Path(__file__).resolve().parent
DB = BASE / "startup_dw.db"


def query_sql():
    blocchi = re.split(r"^-- name: (\w+)\s*$", (BASE / "queries.sql").read_text(encoding="utf-8"), flags=re.M)
    return dict(zip(blocchi[1::2], blocchi[2::2]))


def calcola(inizio=INIZIO.isoformat(), fine=FINE.isoformat(), zona="Tutte", categoria="Tutte", dettaglio=False):
    if not DB.exists():
        raise FileNotFoundError("Eseguire prima generatore_dati.py ed etl_data_warehouse.py.")
    if inizio > fine:
        raise ValueError("Periodo non valido: la data iniziale supera quella finale.")
    filtri = dict(inizio=inizio, fine=fine, zona=zona, categoria=categoria)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        # Parametri associati da sqlite3, non interpolati nella stringa SQL.
        risultati = {nome: [dict(r) for r in conn.execute(sql, filtri)]
                     for nome, sql in query_sql().items() if dettaglio or nome != "dettaglio"}
    finally:
        conn.close()
    risultati["kpi"] = risultati["kpi"][0]
    return risultati


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inizio", default=INIZIO.isoformat())
    parser.add_argument("--fine", default=FINE.isoformat())
    parser.add_argument("--zona", choices=["Tutte"] + ZONE, default="Tutte")
    parser.add_argument("--categoria", choices=["Tutte"] + CATEGORIE, default="Tutte")
    args = parser.parse_args()
    risultati = calcola(**vars(args))
    output = {"filtri": vars(args), **risultati}
    testo = json.dumps(output, indent=2, ensure_ascii=False) + "\n"
    if vars(args) == dict(inizio=INIZIO.isoformat(), fine=FINE.isoformat(), zona="Tutte", categoria="Tutte"):
        (BASE / "risultati.json").write_text(testo, encoding="utf-8")
    print(testo)
