"""Verifiche ripetibili con unittest (senza librerie aggiuntive)."""
import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from analisi import calcola
from generatore_dati import genera_dati, NUMERI, BASE, sha256
import etl_data_warehouse as etl


class TestProgetto(unittest.TestCase):
    def test_seed_e_record(self):
        dati = genera_dati()
        self.assertEqual(dati, genera_dati())
        self.assertEqual([len(x) for x in dati], list(NUMERI.values()))

    def test_hash_csv(self):
        m = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
        for nome, info in m["file"].items():
            self.assertEqual(sha256(BASE / nome), info["sha256"])
            with (BASE / nome).open(encoding="utf-8") as file:
                self.assertEqual(len(list(csv.DictReader(file))), info["record"])

    def test_schema_e_riconciliazione(self):
        with sqlite3.connect(BASE / "startup_dw.db") as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fact_richieste").fetchone()[0], 600)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM v_richieste").fetchone()[0], 600)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fact_richieste WHERE stato='Annullato' AND (importo_centesimi<>0 OR tempo_erogazione_min IS NOT NULL)").fetchone()[0], 0)
            self.assertTrue(db.execute("SELECT COUNT(DISTINCT stato) FROM fact_richieste").fetchone()[0] == 3)

    def test_kpi_e_filtri(self):
        for filtri in [{}, {"zona": "Milano"}, {"categoria": "Supporto IT"},
                       {"inizio": "2026-07-01", "fine": "2026-07-31", "zona": "Roma", "categoria": "Pulizie"},
                       {"inizio": "2026-06-01", "fine": "2026-06-01", "zona": "Milano", "categoria": "Consegne"}]:
            a = calcola(**filtri, dettaglio=True)
            righe = a["dettaglio"]
            k = a["kpi"]
            clienti = {r["id_cliente"] for r in righe}
            ric = sum(sum(r["id_cliente"] == c for r in righe) >= 2 for c in clienti)
            tempi = [r["tempo_erogazione_min"] for r in righe if r["tempo_erogazione_min"] is not None]
            self.assertEqual(k["richieste"], len(righe))
            self.assertEqual(k["incassi_euro"], sum(r["importo_centesimi"] for r in righe) / 100)
            self.assertEqual(k["clienti_attivi"], len(clienti))
            self.assertEqual(k["clienti_ricorrenti"], ric)
            self.assertAlmostEqual(k["quota_ricorrenti_pct"], 100 * ric / len(clienti), delta=.00501) if clienti else self.assertIsNone(k["quota_ricorrenti_pct"])
            self.assertAlmostEqual(k["tempo_medio_min"], sum(tempi) / len(tempi), delta=.00501) if tempi else self.assertIsNone(k["tempo_medio_min"])
            self.assertEqual(sum(r["richieste"] for r in a["zone"]), len(righe))
            self.assertEqual(sum(r["richieste"] for r in a["categorie"]), len(righe))
            self.assertEqual(sum(r["richieste"] for r in a["andamento"]), len(righe))
            self.assertEqual(sum(r["richieste"] for r in a["stati"]), len(righe))
            self.assertLessEqual(len(a["top_fornitori"]), 5)

    def test_periodo_vuoto(self):
        k = calcola(inizio="2026-09-01", fine="2026-09-01")["kpi"]
        self.assertEqual(k["richieste"], 0)
        self.assertEqual(k["incassi_euro"], 0)
        self.assertEqual(k["clienti_attivi"], 0)
        self.assertIsNone(k["tempo_medio_min"])
        self.assertIsNone(k["quota_ricorrenti_pct"])

    def test_csv_manomesso_rifiutato(self):
        # Alterazione solo in una directory temporanea, non nei file da consegnare.
        import shutil
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            shutil.copytree(BASE / "dati", base / "dati")
            shutil.copy(BASE / "manifest.json", base)
            with (base / "dati/richieste.csv").open("a") as f:
                f.write("riga non autorizzata\n")
            with patch.object(etl, "BASE", base):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    etl.prepara([])


if __name__ == "__main__":
    unittest.main(verbosity=2)
