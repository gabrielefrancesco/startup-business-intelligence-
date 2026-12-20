"""Crea una dashboard Bokeh standalone (HTML con risorse incorporate)."""
from datetime import date, timedelta
from pathlib import Path

from bokeh.io import save
from bokeh.layouts import column, row
from bokeh.models import ColumnDataSource, CustomJS, DatePicker, Div, Select, Button, HoverTool
from bokeh.plotting import figure
from bokeh.resources import INLINE

from analisi import calcola
from generatore_dati import INIZIO, FINE, ZONE, CATEGORIE

BASE = Path(__file__).resolve().parent
BLUE = "#2563a6"
TEAL = "#11897f"


def euro(n):
    return f"â‚¬ {n:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def kpi_card(titolo, valore, nome):
    return Div(name=nome, text=card_html(titolo, valore), sizing_mode="stretch_width",
               styles={"background-color": "#eff6fc", "border": "1px solid #d5e5f2",
                       "border-radius": "12px", "padding": "14px", "box-sizing": "border-box"})


def card_html(titolo, valore):
    return f'<div style="font-size:13px;color:#39556b">{titolo}</div><div style="font-size:24px;color:#153a55;font-weight:700;margin-top:8px">{valore}</div>'


def sorgente(righe, x, y):
    return ColumnDataSource(data={"x": [str(r[x]) for r in righe], "y": [r[y] for r in righe]})


def stile(fig):
    fig.background_fill_color = "#ffffff"
    fig.border_fill_color = "#ffffff"
    fig.outline_line_color = "#dce6ee"
    fig.title.text_color = "#163b57"
    fig.title.text_font_size = "13pt"
    fig.grid.grid_line_alpha = 0.18
    fig.axis.major_label_text_color = "#344b5c"
    fig.toolbar_location = None
    return fig


def barre(titolo, source, colore=BLUE, soldi=False):
    fig = stile(figure(title=titolo, y_range=list(reversed(source.data["x"])),
                      height=270, sizing_mode="stretch_width", min_border_left=120))
    fig.hbar(y="x", right="y", left=0, height=0.58, source=source, color=colore)
    fig.x_range.start = 0
    fig.xaxis.axis_label = "Euro" if soldi else "Richieste"
    fig.add_tools(HoverTool(tooltips=[("Voce", "@x"), ("Valore", "@y{0,0.00}" if soldi else "@y{0}")]))
    return fig


def crea_dashboard():
    # Calcolo iniziale effettuato in SQL; il dettaglio serve al filtro lato browser.
    a = calcola(dettaglio=True)
    k = a["kpi"]
    cards = {
        "richieste": kpi_card("Richieste totali", str(k["richieste"]), "kpi_richieste"),
        "incassi": kpi_card("Incassi totali", euro(k["incassi_euro"]), "kpi_incassi"),
        "tempo": kpi_card("Tempo medio di erogazione", f'{k["tempo_medio_min"]:.2f} min'.replace(".", ","), "kpi_tempo"),
        "clienti": kpi_card("Clienti attivi", str(k["clienti_attivi"]), "kpi_clienti"),
        "ricorrenti": kpi_card("Clienti ricorrenti", f'{k["quota_ricorrenti_pct"]:.2f}%'.replace(".", ","), "kpi_ricorrenti"),
    }
    start = DatePicker(title="Dal", value=INIZIO.isoformat(), min_date=INIZIO, max_date=FINE, name="dal")
    end = DatePicker(title="Al", value=FINE.isoformat(), min_date=INIZIO, max_date=FINE, name="al")
    zona = Select(title="Zona", value="Tutte", options=["Tutte"] + ZONE, name="zona")
    cat = Select(title="Categoria di servizio", value="Tutte", options=["Tutte"] + CATEGORIE, name="categoria")
    reset = Button(label="Azzera filtri", button_type="default", width=120, align="end", name="reset")
    stato_filtro = Div(text="", name="stato_filtro", sizing_mode="stretch_width", styles={"color": "#39556b"})
    righe = a["dettaglio"]
    # I valori NULL della durata sono rappresentati con -1 solo nella sorgente grafica.
    # Il callback non li include nella media, esattamente come AVG() in SQL.
    dettaglio = ColumnDataSource(data={key: [(-1 if r[key] is None else r[key]) for r in righe]
                                       for key in righe[0]}, name="dettaglio")
    conteggi = {r["data"]: r["richieste"] for r in a["andamento"]}
    giorni = [INIZIO + timedelta(days=n) for n in range((FINE - INIZIO).days + 1)]
    # Asse temporale vero, con tooltip ISO e giorni senza richieste a zero.
    epoch = date(1970, 1, 1)
    trend = ColumnDataSource(data={"x": [(g - epoch).days * 86400000 for g in giorni],
                                   "giorno": [g.isoformat() for g in giorni],
                                   "y": [conteggi.get(g.isoformat(), 0) for g in giorni]})
    grafico_trend = stile(figure(title="Andamento giornaliero delle richieste",
                          x_axis_type="datetime", height=265, sizing_mode="stretch_width"))
    grafico_trend.vbar(x="x", top="y", width=0.8 * 86400000, source=trend, color=BLUE)
    grafico_trend.y_range.start = 0
    from bokeh.models import DatetimeTickFormatter
    grafico_trend.xaxis.formatter = DatetimeTickFormatter(days="%d/%m", months="%m/%Y")
    grafico_trend.add_tools(HoverTool(tooltips=[("Data", "@giorno"), ("Richieste", "@y")]))
    src_forn = sorgente(a["top_fornitori"], "nome_fornitore", "incassi_euro")
    src_zone = sorgente(a["zone"], "zona", "richieste")
    src_cat = sorgente(a["categorie"], "categoria", "richieste")
    src_incassi = sorgente(sorted(a["zone"], key=lambda r: (-r["incassi_euro"], r["zona"])), "zona", "incassi_euro")
    src_stati = sorgente(a["stati"], "stato", "richieste")
    for name, src in [("src_forn", src_forn), ("src_zone", src_zone), ("src_cat", src_cat), ("src_incassi", src_incassi), ("src_stati", src_stati), ("trend", trend)]:
        src.name = name
    forn = barre("Primi 5 fornitori per incassi", src_forn, TEAL, True)
    zone = barre("Distribuzione richieste per zona", src_zone)
    categorie = barre("Distribuzione richieste per categoria", src_cat)
    incassi = barre("Incassi per area geografica", src_incassi, TEAL, True)
    stati = barre("Stato delle richieste", src_stati, "#647b9b")
    # File JS separato: consente di leggere e commentare la logica interattiva.
    callback = CustomJS(args=dict(start=start, end=end, zona=zona, cat=cat, stato_filtro=stato_filtro,
                                  dettaglio=dettaglio, trend=trend,
                                  src_forn=src_forn, src_zone=src_zone, src_cat=src_cat,
                                  src_incassi=src_incassi, src_stati=src_stati,
                                  forn=forn, zone=zone, categorie=categorie, grafico_incassi=incassi, stati=stati,
                                  **cards),
                        code=(BASE / "filtri.js").read_text(encoding="utf-8"))
    for controllo in (start, end, zona, cat):
        controllo.js_on_change("value", callback)
    reset.js_on_click(CustomJS(args=dict(start=start, end=end, zona=zona, cat=cat),
                              code=f"start.value='{INIZIO}'; end.value='{FINE}'; zona.value='Tutte'; cat.value='Tutte';"))
    header = Div(text="<h1 style='margin:0;color:#153a55;font-size:30px'>Dashboard startup on-demand</h1>"
                      "<p style='color:#526b7a;margin:5px 0 0'>Dati sintetici Â· Giugno â€“ agosto 2026 Â· Analisi operativa</p>",
                 sizing_mode="stretch_width")
    note = Div(text="<small>Incassi e tempi: solo servizi erogati (completati o in ritardo). "
                    "Clienti attivi: almeno una richiesta; quota ricorrenti: almeno due richieste nel periodo e nei filtri selezionati.</small>",
                sizing_mode="stretch_width", styles={"color": "#526b7a"})
    layout = column(header, row(start, end, zona, cat, reset, sizing_mode="stretch_width"),
                    stato_filtro, row(*cards.values(), sizing_mode="stretch_width"), note,
                    grafico_trend, row(forn, incassi, sizing_mode="stretch_width"),
                    row(zone, categorie, sizing_mode="stretch_width"), stati,
                    sizing_mode="stretch_width", max_width=1380,
                    styles={"padding": "24px", "box-sizing": "border-box"})
    # INLINE incorpora BokehJS, rendendo l'HTML utilizzabile senza server o connessione.
    save(layout, filename=BASE / "dashboard.html", resources=INLINE, title="Dashboard startup on-demand")
    print("Dashboard creata: dashboard.html (aprire nel browser).")


if __name__ == "__main__":
    crea_dashboard()
