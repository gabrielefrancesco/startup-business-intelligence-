// Applica contemporaneamente data (inclusiva), zona e categoria.
// Ricalcola tutte le aggregazioni sui medesimi record, senza richieste a un server.
const dal = String(start.value).slice(0, 10);
const al = String(end.value).slice(0, 10);
const valid = dal <= al;
const d = dettaglio.data;
const counts = new Map(), giorni = new Map(), partner = new Map();
const z = new Map(), c = new Map(), iz = new Map(), s = new Map();
let n = 0, centesimi = 0, sommaTempi = 0, nTempi = 0;
const add = (m, k, v) => m.set(k, (m.get(k) || 0) + v);

for (let i = 0; valid && i < d.id_richiesta.length; i++) {
    if (d.data[i] < dal || d.data[i] > al ||
        (zona.value !== "Tutte" && d.zona[i] !== zona.value) ||
        (cat.value !== "Tutte" && d.categoria[i] !== cat.value)) continue;
    n += 1;
    const imp = d.importo_centesimi[i];
    centesimi += imp;
    if (d.tempo_erogazione_min[i] >= 0) { sommaTempi += d.tempo_erogazione_min[i]; nTempi += 1; }
    add(counts, d.id_cliente[i], 1);
    add(giorni, d.data[i], 1);
    add(z, d.zona[i], 1);
    add(c, d.categoria[i], 1);
    add(iz, d.zona[i], imp);
    add(s, d.stato[i], 1);
    if (!partner.has(d.id_fornitore[i])) partner.set(d.id_fornitore[i], {nome: d.nome_fornitore[i], imp: 0});
    partner.get(d.id_fornitore[i]).imp += imp;
}
const fmt = new Intl.NumberFormat("it-IT", {minimumFractionDigits: 2, maximumFractionDigits: 2});
function card(t, v) {
    return '<div style="font-size:13px;color:#39556b">'+t+'</div><div style="font-size:24px;color:#153a55;font-weight:700;margin-top:8px">'+v+'</div>';
}
const ric = [...counts.values()].filter(v => v >= 2).length;
richieste.text = card("Richieste totali", n);
incassi.text = card("Incassi totali", "€ " + fmt.format(centesimi / 100));
tempo.text = card("Tempo medio di erogazione", nTempi ? fmt.format(sommaTempi / nTempi) + " min" : "—");
clienti.text = card("Clienti attivi", counts.size);
ricorrenti.text = card("Clienti ricorrenti", counts.size ? fmt.format(100 * ric / counts.size) + "%" : "—");
stato_filtro.text = !valid ? "Intervallo non valido: la data iniziale supera quella finale." : !n ? "Nessuna richiesta per i filtri selezionati." : "";

function ordina(m) { return [...m.entries()].sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0], "it")); }
function aggiorna(src, plot, righe) {
    src.data = {x: righe.map(r => r[0]), y: righe.map(r => r[1])};
    plot.y_range.factors = righe.map(r => r[0]).reverse();
    src.change.emit();
}
// L'asse giornaliero conserva l'intero trimestre; i giorni fuori filtro diventano null.
trend.data = {x: Array.from(trend.data.x), giorno: Array.from(trend.data.giorno), y: Array.from(trend.data.giorno, v => valid && v >= dal && v <= al ? (giorni.get(v) || 0) : NaN)};
trend.change.emit();

const top = [...partner.entries()].filter(x => x[1].imp > 0)
    .sort((a,b) => b[1].imp-a[1].imp || a[0]-b[0]).slice(0,5)
    .map(x => [x[1].nome, x[1].imp / 100]);
aggiorna(src_forn, forn, top);
aggiorna(src_zone, zone, ordina(z));
aggiorna(src_cat, categorie, ordina(c));
aggiorna(src_incassi, grafico_incassi, ordina(iz).map(x => [x[0], x[1]/100]));
aggiorna(src_stati, stati, ordina(s));
