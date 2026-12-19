-- Granularità: una riga di fact_richieste per una richiesta.
CREATE TABLE dim_cliente (
    id_cliente INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    zona TEXT NOT NULL,
    data_registrazione TEXT NOT NULL
);
CREATE TABLE dim_fornitore (
    id_fornitore INTEGER PRIMARY KEY,
    nome_fornitore TEXT NOT NULL,
    categoria TEXT NOT NULL,
    zona TEXT NOT NULL
);
CREATE TABLE dim_operatore (
    id_operatore INTEGER PRIMARY KEY,
    nome_operatore TEXT NOT NULL,
    zona TEXT NOT NULL,
    tipo_attivita TEXT NOT NULL,
    livello TEXT NOT NULL
);
CREATE TABLE dim_tempo (
    id_tempo INTEGER PRIMARY KEY,
    data_ora TEXT NOT NULL UNIQUE,
    data TEXT NOT NULL,
    ora INTEGER NOT NULL CHECK(ora BETWEEN 0 AND 23),
    mese TEXT NOT NULL
);
CREATE TABLE fact_richieste (
    id_richiesta INTEGER PRIMARY KEY,
    id_cliente INTEGER NOT NULL REFERENCES dim_cliente(id_cliente),
    id_fornitore INTEGER NOT NULL REFERENCES dim_fornitore(id_fornitore),
    id_operatore INTEGER NOT NULL REFERENCES dim_operatore(id_operatore),
    id_tempo INTEGER NOT NULL REFERENCES dim_tempo(id_tempo),
    zona TEXT NOT NULL,
    categoria TEXT NOT NULL,
    stato TEXT NOT NULL CHECK(stato IN ('Completato', 'Annullato', 'In ritardo')),
    tempo_erogazione_min INTEGER,
    importo_centesimi INTEGER NOT NULL CHECK(importo_centesimi >= 0),
    CHECK((stato = 'Annullato' AND importo_centesimi = 0 AND tempo_erogazione_min IS NULL)
       OR (stato <> 'Annullato' AND tempo_erogazione_min IS NOT NULL AND tempo_erogazione_min > 0 AND importo_centesimi > 0))
);
CREATE INDEX idx_fact_tempo ON fact_richieste(id_tempo);
CREATE INDEX idx_fact_cliente ON fact_richieste(id_cliente);
CREATE INDEX idx_fact_zona_categoria ON fact_richieste(zona, categoria);
-- Vista di lettura: rende esplicito il join tra la tabella dei fatti e le dimensioni.
CREATE VIEW v_richieste AS
SELECT f.id_richiesta, f.id_cliente, f.id_fornitore, f.id_operatore,
       t.data, t.data_ora, t.ora, t.mese, f.zona, f.categoria, f.stato,
       f.tempo_erogazione_min, f.importo_centesimi,
       f.importo_centesimi / 100.0 AS importo, fo.nome_fornitore
FROM fact_richieste f
JOIN dim_tempo t ON t.id_tempo = f.id_tempo
JOIN dim_cliente c ON c.id_cliente = f.id_cliente
JOIN dim_fornitore fo ON fo.id_fornitore = f.id_fornitore
JOIN dim_operatore o ON o.id_operatore = f.id_operatore;
