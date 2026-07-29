# Estimativa de preços de veículos usados

Aplicação de aprendizado de máquina supervisionado que estima o preço de um
veículo usado pela regra dos k vizinhos mais próximos (k = 7): a média dos
preços das vendas mais parecidas, consultadas em um banco SQLite. Os dados vêm
de leilões nos Estados Unidos (2014–2015).

## Requisitos

- Python 3.11 ou mais recente.

## Como executar

Na pasta do projeto:

```bash
pip install -r requirements.txt
python aplicacao.py
```

No Windows, use `py` no lugar de `python`.

A aplicação pede fabricante, modelo, versão, carroceria, câmbio, ano e
quilometragem, e devolve o preço estimado. Digite `?` para listar as opções de
um campo ou `sair` para encerrar. O banco `dados/veiculos.db` já acompanha o
repositório.

## Avaliação

Para reproduzir as métricas no conjunto de teste (80% referência / 20% teste):

```bash
python avaliar_knn.py
```

## Arquivos

- `aplicacao.py` — interface de terminal que estima o preço.
- `estimador_knn.py` — regra dos k vizinhos mais próximos.
- `avaliar_knn.py` — avaliação no conjunto de teste.
- `limpar_base.py` / `criar_banco_sqlite.py` — reconstroem o banco a partir da
  base pública original (`car_prices.csv`, não incluída).
- `consultas_exemplo.sql` — consultas SQL usadas pela aplicação.
- `dados/veiculos.db` — banco com 470.726 registros.
