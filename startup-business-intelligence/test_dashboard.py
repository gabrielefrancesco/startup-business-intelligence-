"""Test opzionale dell'HTML in Chromium, con Playwright.
Installare: python -m pip install playwright==1.51.0
Poi: python -m playwright install chromium
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
from analisi import calcola
from generatore_dati import INIZIO, FINE

BASE = Path(__file__).resolve().parent


def verifica(page, filtri):
    a = calcola(**filtri)
    k = a["kpi"]
    actual = page.evaluate("""() => {
        const doc = Bokeh.documents[0];
        return Object.fromEntries(["richieste", "incassi", "tempo", "clienti", "ricorrenti"]
          .map(k => [k, doc.get_model_by_name("kpi_"+k).text.split(">")[3].split("<")[0]]))
    }""")
    # Legge il contenuto effettivo delle card, non valori precalcolati nel file.
    from dashboard_app import euro
    fmt = lambda x: f"{x:.2f}".replace(".", ",")
    assert actual == {"richieste": str(k["richieste"]), "incassi": euro(k["incassi_euro"]),
                      "tempo": fmt(k["tempo_medio_min"]) + " min" if k["tempo_medio_min"] is not None else "—",
                      "clienti": str(k["clienti_attivi"]),
                      "ricorrenti": fmt(k["quota_ricorrenti_pct"]) + "%" if k["quota_ricorrenti_pct"] is not None else "—"}, (actual, k)
    for name, result, x, y in [("src_forn", "top_fornitori", "nome_fornitore", "incassi_euro"),
                              ("src_zone", "zone", "zona", "richieste"),
                              ("src_cat", "categorie", "categoria", "richieste"),
                              ("src_incassi", "zone", "zona", "incassi_euro"),
                              ("src_stati", "stati", "stato", "richieste")]:
        values = page.evaluate("(name) => {const ds=Bokeh.documents[0].get_model_by_name(name).data;return [Array.from(ds.x), Array.from(ds.y)]}", name)
        assert dict(zip(*values)) == {r[x]: r[y] for r in a[result]}, (name, values)
    print("OK dashboard = SQL:", filtri or "periodo completo")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1400, "height": 1150}, offline=True)
        errori = []
        page.on("pageerror", lambda e: errori.append(str(e)))
        page.goto((BASE / "dashboard.html").as_uri())
        page.wait_for_function("() => typeof Bokeh !== 'undefined' && Bokeh.documents.length > 0 && Bokeh.documents[0].is_idle")
        verifica(page, {})
        page.screenshot(path=BASE / "dashboard_panorama.png", full_page=True)
        # Interazione con i selettori visibili; modifica del modello dei calendari.
        page.locator("select:visible").nth(0).select_option("Roma")
        page.locator("select:visible").nth(1).select_option("Pulizie")
        page.evaluate("""() => {
            const d=Bokeh.documents[0];
            d.get_model_by_name("dal").value="2026-07-01";
            d.get_model_by_name("al").value="2026-07-31";
        }""")
        page.wait_for_function("() => Bokeh.documents[0].is_idle")
        verifica(page, {"inizio": "2026-07-01", "fine": "2026-07-31", "zona": "Roma", "categoria": "Pulizie"})
        page.screenshot(path=BASE / "dashboard_filtrata.png", full_page=True)
        page.get_by_role("button", name="Azzera filtri").click()
        page.wait_for_function("() => Bokeh.documents[0].is_idle")
        verifica(page, {})
        page.evaluate("""() => {
            const d=Bokeh.documents[0];
            d.get_model_by_name("dal").value="2026-08-03";
            d.get_model_by_name("al").value="2026-07-01";
        }""")
        page.wait_for_function("() => Bokeh.documents[0].get_model_by_name('stato_filtro').text.includes('non valido')")
        assert not errori, errori
        browser.close()
        print("OK reset, periodo non valido, HTML offline e nessun errore JavaScript.")
