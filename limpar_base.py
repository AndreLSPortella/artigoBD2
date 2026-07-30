import json
from pathlib import Path

import numpy as np
import pandas as pd


RAIZ = Path(__file__).resolve().parent
ENTRADA = RAIZ / "dados" / "car_prices.csv"
PASTA_SAIDA = RAIZ / "dados"
SAIDA_CSV = PASTA_SAIDA / "car_prices_limpo.csv"
SAIDA_ZIP = PASTA_SAIDA / "car_prices_limpo.csv.zip"
SAIDA_RELATORIO = RAIZ / "relatorio_limpeza.json"


def normalizar_carroceria(serie):
    serie = serie.astype("string").str.strip().str.lower()

    condicoes = [
        serie.str.contains("convertible", na=False),
        serie.str.contains("minivan", na=False),
        serie.str.contains("wagon", na=False),
        serie.str.contains("van", na=False),
        serie.str.contains("cab", na=False) | serie.eq("supercrew"),
        serie.str.contains(r"coupe|koup", regex=True, na=False),
        serie.str.contains("hatchback", na=False),
        serie.str.contains("sedan", na=False),
        serie.eq("suv"),
    ]
    categorias = [
        "conversivel",
        "minivan",
        "perua",
        "van",
        "picape",
        "coupe",
        "hatchback",
        "sedan",
        "suv",
    ]
    return pd.Series(
        np.select(condicoes, categorias, default=None),
        index=serie.index,
        dtype="string",
    )


PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(ENTRADA, low_memory=False, on_bad_lines="skip")
linhas_iniciais = len(df)

vin_repetido = df["vin"].notna() & df.duplicated(subset=["vin"], keep="first")
df = df.loc[~vin_repetido].copy()
removidas_vin = linhas_iniciais - len(df)

colunas_necessarias = [
    "year",
    "make",
    "model",
    "trim",
    "body",
    "transmission",
    "odometer",
    "sellingprice",
]
df = df.dropna(subset=colunas_necessarias).copy()
apos_ausentes = len(df)

for coluna in ["make", "model", "trim", "transmission"]:
    df[coluna] = df[coluna].astype("string").str.strip().str.lower()

df["body"] = normalizar_carroceria(df["body"])
df = df.dropna(subset=["body"]).copy()
apos_carroceria = len(df)

df = df[df["transmission"].isin(["automatic", "manual"])].copy()
apos_cambio = len(df)

df = df[
    df["year"].between(1990, 2015)
    & df["sellingprice"].between(500, 200_000)
    & df["odometer"].between(1, 500_000)
].copy()
apos_limites = len(df)

df["quilometragem_km"] = (df["odometer"] * 1.609344).round().astype("int64")
df["ano"] = df["year"].astype("int64")
df["preco_usd"] = df["sellingprice"].round().astype("int64")
df["cambio"] = df["transmission"].replace(
    {"automatic": "automatico", "manual": "manual"}
)

df = df.rename(
    columns={
        "make": "fabricante",
        "model": "modelo",
        "trim": "versao",
        "body": "carroceria",
    }
)

df = df[
    [
        "fabricante",
        "modelo",
        "versao",
        "ano",
        "quilometragem_km",
        "carroceria",
        "cambio",
        "preco_usd",
    ]
].reset_index(drop=True)

df.to_csv(SAIDA_CSV, index=False, encoding="utf-8")
df.to_csv(
    SAIDA_ZIP,
    index=False,
    encoding="utf-8",
    compression={"method": "zip", "archive_name": "car_prices_limpo.csv"},
)

relatorio = {
    "arquivo_origem": "car_prices.csv",
    "linhas_iniciais": linhas_iniciais,
    "linhas_finais": len(df),
    "percentual_mantido": round(len(df) / linhas_iniciais * 100, 2),
    "removidas_por_vin_repetido": removidas_vin,
    "linhas_apos_remover_ausentes": apos_ausentes,
    "linhas_apos_normalizar_carroceria": apos_carroceria,
    "linhas_apos_validar_cambio": apos_cambio,
    "linhas_apos_aplicar_limites": apos_limites,
    "colunas_finais": list(df.columns),
    "ausentes_finais": {
        coluna: int(df[coluna].isna().sum()) for coluna in df.columns
    },
    "duplicadas_finais": int(df.duplicated().sum()),
    "categorias_carroceria": {
        str(chave): int(valor)
        for chave, valor in df["carroceria"].value_counts().to_dict().items()
    },
    "categorias_cambio": {
        str(chave): int(valor)
        for chave, valor in df["cambio"].value_counts().to_dict().items()
    },
    "limites": {
        "ano_minimo": int(df["ano"].min()),
        "ano_maximo": int(df["ano"].max()),
        "quilometragem_minima_km": int(df["quilometragem_km"].min()),
        "quilometragem_maxima_km": int(df["quilometragem_km"].max()),
        "preco_minimo_usd": int(df["preco_usd"].min()),
        "preco_maximo_usd": int(df["preco_usd"].max()),
    },
}

SAIDA_RELATORIO.write_text(
    json.dumps(relatorio, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(json.dumps(relatorio, ensure_ascii=False, indent=2))
