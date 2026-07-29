import sqlite3
from pathlib import Path

import pandas as pd


RAIZ = Path(__file__).resolve().parent
DADOS = RAIZ / "dados" / "car_prices_limpo.csv.zip"
BANCO = RAIZ / "dados" / "veiculos.db"

COLUNAS = [
    "fabricante",
    "modelo",
    "versao",
    "ano",
    "quilometragem_km",
    "carroceria",
    "cambio",
    "preco_usd",
]


def criar_estrutura(conexao):
    conexao.executescript(
        """
        DROP TABLE IF EXISTS veiculos;

        CREATE TABLE veiculos (
            id INTEGER PRIMARY KEY,
            fabricante TEXT NOT NULL,
            modelo TEXT NOT NULL,
            versao TEXT NOT NULL,
            ano INTEGER NOT NULL,
            quilometragem_km INTEGER NOT NULL,
            carroceria TEXT NOT NULL,
            cambio TEXT NOT NULL
                CHECK (cambio IN ('automatico', 'manual')),
            preco_usd REAL NOT NULL
        );
        """
    )


def main():
    if not DADOS.exists():
        raise FileNotFoundError(f"arquivo nao encontrado: {DADOS}")

    BANCO.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(BANCO)

    try:
        conexao.execute("PRAGMA journal_mode = OFF")
        conexao.execute("PRAGMA synchronous = OFF")
        conexao.execute("PRAGMA temp_store = MEMORY")
        criar_estrutura(conexao)

        total = 0
        for parte in pd.read_csv(DADOS, chunksize=50_000):
            parte = parte[COLUNAS].copy()
            parte.to_sql(
                "veiculos",
                conexao,
                if_exists="append",
                index=False,
                chunksize=5_000,
            )
            total += len(parte)
            print(f"{total} registros importados")

        conexao.executescript(
            """
            CREATE INDEX idx_veiculos_identificacao
            ON veiculos (
                fabricante, modelo, versao, carroceria, cambio
            );

            CREATE INDEX idx_veiculos_ano_km
            ON veiculos (ano, quilometragem_km);
            """
        )
        conexao.commit()

        importados = conexao.execute(
            "SELECT COUNT(*) FROM veiculos"
        ).fetchone()[0]
        if importados != total:
            raise RuntimeError("a contagem do banco nao confere com a leitura")

        print(f"banco criado: {BANCO}")
        print(f"registros: {importados}")
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
