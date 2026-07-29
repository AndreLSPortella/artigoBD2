-- 1. Opcoes de modelos para um fabricante.
SELECT DISTINCT modelo
FROM veiculos
WHERE fabricante = ?
ORDER BY modelo;

-- 2. Quantidade e limites dos veiculos comparaveis.
SELECT
    COUNT(*) AS quantidade,
    MIN(ano) AS ano_minimo,
    MAX(ano) AS ano_maximo,
    MIN(quilometragem_km) AS km_minima,
    MAX(quilometragem_km) AS km_maxima
FROM veiculos
WHERE fabricante = ?
  AND modelo = ?
  AND versao = ?
  AND carroceria = ?
  AND cambio = ?;

-- 3. Preco medio de comparaveis por ano.
SELECT
    ano,
    COUNT(*) AS quantidade,
    ROUND(AVG(preco_usd), 2) AS preco_medio_usd
FROM veiculos
WHERE fabricante = ?
  AND modelo = ?
GROUP BY ano
ORDER BY ano;
