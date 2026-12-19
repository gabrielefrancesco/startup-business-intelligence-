-- Ogni query usa la medesima vista del data warehouse.
-- Per KPI, "attivo" = cliente con almeno una richiesta nel periodo filtrato;
-- ricorrente = almeno due richieste nel periodo, a prescindere dallo stato.
-- "In ritardo" indica un servizio erogato ma tardivo; "Annullato" non genera incassi.

-- name: kpi
WITH filtrate AS (
    SELECT * FROM v_richieste
    WHERE data BETWEEN :inizio AND :fine
      AND (:zona = 'Tutte' OR zona = :zona)
      AND (:categoria = 'Tutte' OR categoria = :categoria)
), per_cliente AS (
    SELECT id_cliente, COUNT(*) AS n FROM filtrate GROUP BY id_cliente
)
SELECT COUNT(*) AS richieste,
       COALESCE(SUM(importo_centesimi), 0) / 100.0 AS incassi_euro,
       ROUND(AVG(tempo_erogazione_min), 2) AS tempo_medio_min,
       COUNT(DISTINCT id_cliente) AS clienti_attivi,
       (SELECT COUNT(*) FROM per_cliente WHERE n >= 2) AS clienti_ricorrenti,
       (SELECT ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) /
                     NULLIF(COUNT(*), 0), 2) FROM per_cliente) AS quota_ricorrenti_pct
FROM filtrate;

-- name: andamento
SELECT data, COUNT(*) AS richieste FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY data ORDER BY data;

-- name: top_fornitori
SELECT id_fornitore, nome_fornitore, SUM(importo_centesimi) / 100.0 AS incassi_euro
FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY id_fornitore, nome_fornitore
HAVING SUM(importo_centesimi) > 0
ORDER BY SUM(importo_centesimi) DESC, id_fornitore ASC LIMIT 5;

-- name: zone
SELECT zona, COUNT(*) AS richieste, SUM(importo_centesimi) / 100.0 AS incassi_euro
FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY zona ORDER BY richieste DESC, zona;

-- name: categorie
SELECT categoria, COUNT(*) AS richieste, ROUND(AVG(tempo_erogazione_min), 2) AS tempo_medio_min
FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY categoria ORDER BY richieste DESC, categoria;

-- name: stati
SELECT stato, COUNT(*) AS richieste FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY stato ORDER BY richieste DESC, stato;

-- name: orari
SELECT ora, COUNT(*) AS richieste FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
GROUP BY ora ORDER BY ora;

-- name: dettaglio
SELECT id_richiesta, id_cliente, id_fornitore, nome_fornitore, data, ora, zona,
       categoria, stato, tempo_erogazione_min, importo_centesimi
FROM v_richieste
WHERE data BETWEEN :inizio AND :fine
  AND (:zona = 'Tutte' OR zona = :zona)
  AND (:categoria = 'Tutte' OR categoria = :categoria)
ORDER BY id_richiesta;
