"""Genera quattro CSV sintetici, riproducibili e privi di dati personali."""
import csv
import hashlib
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATI = BASE / "dati"
SEED = 7312026
INIZIO = date(2026, 6, 1)
FINE = date(2026, 8, 31)
ZONE = ["Milano", "Roma", "Torino", "Bologna", "Napoli"]
CATEGORIE = ["Manutenzione", "Pulizie", "Supporto IT", "Consegne"]
STATI = ["Completato", "Annullato", "In ritardo"]
NUMERI = {"clienti": 450, "fornitori": 320, "operatori": 340, "richieste": 600}
CAMPI = {
    "clienti": ["id_cliente", "nome", "zona", "data_registrazione"],
    "fornitori": ["id_fornitore", "nome_fornitore", "categoria", "zona"],
    "operatori": ["id_operatore", "nome_operatore", "zona", "tipo_attivita", "livello"],
    "richieste": ["id_richiesta", "id_cliente", "id_fornitore", "id_operatore",
                 "data_ora", "zona", "categoria", "stato", "tempo_erogazione_min", "importo"],
}


def genera_dati():
    # Una sola sorgente pseudocasuale locale rende replicabile l'intero campione.
    rng = random.Random(SEED)
    clienti, fornitori, operatori, richieste = [], [], [], []
    for i in range(1, NUMERI["clienti"] + 1):
        clienti.append({
            "id_cliente": i, "nome": f"Cliente_{i}", "zona": rng.choice(ZONE),
            "data_registrazione": (date(2025, 1, 1) + timedelta(days=rng.randint(0, 515))).isoformat(),
        })
    # Ciclo delle combinazioni: almeno un partner e un operatore per zona/categoria.
    for i in range(1, NUMERI["fornitori"] + 1):
        zona, categoria = ZONE[(i - 1) % len(ZONE)], CATEGORIE[((i - 1) // len(ZONE)) % len(CATEGORIE)]
        fornitori.append({"id_fornitore": i, "nome_fornitore": f"Fornitore_{i}",
                          "categoria": categoria, "zona": zona})
    for i in range(1, NUMERI["operatori"] + 1):
        zona, categoria = ZONE[(i - 1) % len(ZONE)], CATEGORIE[((i - 1) // len(ZONE)) % len(CATEGORIE)]
        operatori.append({"id_operatore": i, "nome_operatore": f"Operatore_{i}", "zona": zona,
                          "tipo_attivita": categoria, "livello": rng.choice(["Junior", "Senior", "Expert"])})
    giorni = [INIZIO + timedelta(days=i) for i in range((FINE - INIZIO).days + 1)]
    pesi_giorni = [1.4 if d.weekday() < 5 else 0.8 for d in giorni]
    ore = list(range(8, 23))
    pesi_ore = [2 if 10 <= h <= 18 else 0.6 for h in ore]
    tempi = {"Manutenzione": 45, "Pulizie": 60, "Supporto IT": 30, "Consegne": 20}
    tariffe = {"Manutenzione": (65, 200), "Pulizie": (50, 180), "Supporto IT": (40, 150), "Consegne": (10, 65)}
    for i in range(1, NUMERI["richieste"] + 1):
        c = rng.choice(clienti)
        zona, categoria = c["zona"], rng.choice(CATEGORIE)
        # Integrità semantica: servizio, operatore e fornitore operano nella stessa area.
        f = rng.choice([f for f in fornitori if f["zona"] == zona and f["categoria"] == categoria])
        o = rng.choice([o for o in operatori if o["zona"] == zona and o["tipo_attivita"] == categoria])
        giorno = rng.choices(giorni, weights=pesi_giorni)[0]
        ora = rng.choices(ore, weights=pesi_ore)[0]
        ts = datetime.combine(giorno, datetime.min.time()).replace(hour=ora, minute=rng.randrange(60))
        stato = rng.choices(STATI, weights=[70, 13, 17] if zona in {"Roma", "Napoli"} else [84, 8, 8])[0]
        # Le richieste annullate non producono ricavi né una durata osservata.
        if stato == "Annullato":
            durata, importo = "", "0.00"
        else:
            durata = max(10, round(rng.gauss(tempi[categoria] + (20 if stato == "In ritardo" else 0), 12)))
            minimo, massimo = tariffe[categoria]
            importo = f"{rng.randint(minimo * 100, massimo * 100) / 100:.2f}"
        richieste.append({
            "id_richiesta": i, "id_cliente": c["id_cliente"], "id_fornitore": f["id_fornitore"],
            "id_operatore": o["id_operatore"], "data_ora": ts.isoformat(sep=" "),
            "zona": zona, "categoria": categoria, "stato": stato,
            "tempo_erogazione_min": durata, "importo": importo,
        })
    return clienti, fornitori, operatori, richieste


def sha256(percorso):
    return hashlib.sha256(percorso.read_bytes()).hexdigest()


def esporta_csv():
    DATI.mkdir(exist_ok=True)
    file_manifest = {}
    for nome, righe in zip(CAMPI, genera_dati()):
        percorso = DATI / f"{nome}.csv"
        # UTF-8 e LF rendono stabili i byte anche su sistemi operativi diversi.
        with percorso.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=CAMPI[nome], lineterminator="\n")
            writer.writeheader()
            writer.writerows(righe)
        file_manifest[f"dati/{nome}.csv"] = {"record": len(righe), "sha256": sha256(percorso)}
        print(f"{nome}: {len(righe)} record")
    manifest = {"seed": SEED, "periodo": [INIZIO.isoformat(), FINE.isoformat()], "file": file_manifest}
    (BASE / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Creati quattro CSV e manifest.json.")


if __name__ == "__main__":
    esporta_csv()
