# avalia o k-nn em um conjunto de teste separado (80% referencia, 20% teste)

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from estimador_knn import K_PADRAO, NIVEIS

RAIZ = Path(__file__).resolve().parent
BANCO = RAIZ / "dados" / "veiculos.db"
METRICAS = RAIZ / "metricas_modelo.json"
EXEMPLOS = RAIZ / "resultados" / "previsoes_exemplo.csv"
RESULTADOS = RAIZ / "resultados"

CATEG = ["fabricante", "modelo", "versao", "carroceria", "cambio"]
COLS = CATEG + ["ano", "quilometragem_km"]
ALVO = "preco_usd"


def carregar():
    con = sqlite3.connect(BANCO)
    df = pd.read_sql(f"SELECT {', '.join(COLS + [ALVO])} FROM veiculos", con)
    con.close()
    return df


def dividir(df):
    rng = np.random.RandomState(42)
    ordem = rng.permutation(len(df))
    corte = int(len(df) * 0.8)
    treino = df.iloc[ordem[:corte]].reset_index(drop=True)
    teste = df.iloc[ordem[corte:]].reset_index(drop=True)
    return treino, teste


def indexar(treino):
    a_med, a_std = treino.ano.mean(), treino.ano.std()
    k_med, k_std = treino.quilometragem_km.mean(), treino.quilometragem_km.std()
    treino = treino.assign(
        _a=(treino.ano - a_med) / a_std,
        _k=(treino.quilometragem_km - k_med) / k_std,
    )
    niveis = []
    for campos in NIVEIS:
        grupos = {}
        for chave, sub in treino.groupby(campos):
            chave = chave if isinstance(chave, tuple) else (chave,)
            grupos[chave] = (sub._a.values, sub._k.values, sub[ALVO].values)
        niveis.append((campos, grupos))
    return niveis, (a_med, a_std, k_med, k_std)


def estimar_linha(valores, indice, escala, k=K_PADRAO):
    # devolve (preco_estimado, nivel_de_busca); nivel 0 = combinacao completa
    a_med, a_std, k_med, k_std = escala
    ci = {c: i for i, c in enumerate(COLS)}
    alvo_a = (valores[ci["ano"]] - a_med) / a_std
    alvo_k = (valores[ci["quilometragem_km"]] - k_med) / k_std
    for nivel, (campos, grupos) in enumerate(indice):
        chave = tuple(valores[ci[c]] for c in campos)
        grupo = grupos.get(chave)
        if grupo is None:
            continue
        aa, ka, pa = grupo
        dist = (aa - alvo_a) ** 2 + (ka - alvo_k) ** 2
        if len(pa) > k:
            return float(pa[np.argpartition(dist, k)[:k]].mean()), nivel
        return float(pa.mean()), nivel
    return None, len(indice)


def metricas(real, pred):
    ae = np.abs(pred - real)
    pe = ae / real
    r2 = 1 - ((real - pred) ** 2).sum() / ((real - real.mean()) ** 2).sum()
    return {
        "mae_usd": round(float(ae.mean()), 2),
        "erro_mediano_usd": round(float(np.median(ae)), 2),
        "rmse_usd": round(float((((pred - real) ** 2).mean()) ** 0.5), 2),
        "r2": round(float(r2), 4),
        "erro_percentual_mediano": round(float(np.median(pe) * 100), 2),
        "previsoes_ate_10_porcento": round(float((pe <= 0.10).mean() * 100), 2),
        "previsoes_ate_20_porcento": round(float((pe <= 0.20).mean() * 100), 2),
    }


def erros_por_faixa(teste, pred):
    real = teste[ALVO].values.astype(float)
    bins = [499, 2000, 5000, 10000, 20000, 50000, np.inf]
    rotulos = [
        "US$ 500-1.999", "US$ 2.000-4.999", "US$ 5.000-9.999",
        "US$ 10.000-19.999", "US$ 20.000-49.999", "US$ 50.000 ou mais",
    ]
    faixa = pd.cut(real, bins=bins, labels=rotulos)
    tab = pd.DataFrame({"faixa": faixa, "ae": np.abs(pred - real),
                        "assinado": pred - real, "pe": np.abs(pred - real) / real})
    linhas = []
    for f, g in tab.groupby("faixa", observed=True):
        linhas.append({
            "faixa_preco": f, "registros": int(len(g)),
            "mae_usd": round(g.ae.mean(), 2),
            "erro_percentual_mediano": round(g.pe.median() * 100, 2),
            "erro_assinado_medio_usd": round(g.assinado.mean(), 2),
            "percentual_superestimado": round((g.assinado > 0).mean() * 100, 2),
        })
    return pd.DataFrame(linhas)


def main():
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    df = carregar()
    treino, teste = dividir(df)
    indice, escala = indexar(treino)

    valores = teste[COLS].values
    resultado = [estimar_linha(v, indice, escala) for v in valores]
    pred = np.array([r[0] for r in resultado])
    nivel = np.array([r[1] for r in resultado])
    real = teste[ALVO].values.astype(float)

    relatorio = {
        "algoritmo": "k-NN (k vizinhos mais proximos) por comparaveis",
        "k": K_PADRAO,
        "distancia": "ano e quilometragem padronizados; categoricos por igualdade",
        "registros_totais": int(len(df)),
        "registros_referencia": int(len(treino)),
        "registros_teste": int(len(teste)),
        "atributos": COLS,
        "alvo": ALVO,
        "metricas_teste": metricas(real, pred),
        "mae_baseline_usd": round(float(np.abs(treino[ALVO].median() - real).mean()), 2),
        "busca_por_nivel": {
            "combinacao_completa": int((nivel == 0).sum()),
            "com_relaxamento": int((nivel > 0).sum()),
            "percentual_combinacao_completa": round(float((nivel == 0).mean() * 100), 2),
        },
    }
    METRICAS.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")

    erros_por_faixa(teste, pred).to_csv(RESULTADOS / "erros_por_faixa.csv", index=False)

    amostra = teste.copy()
    amostra["preco_estimado_usd"] = np.rint(pred).astype("int64")
    amostra["erro_absoluto_usd"] = np.abs(amostra[ALVO] - amostra["preco_estimado_usd"])
    amostra["erro_percentual"] = (amostra["erro_absoluto_usd"] / amostra[ALVO] * 100).round(2)
    colunas = COLS + [ALVO, "preco_estimado_usd", "erro_absoluto_usd", "erro_percentual"]
    extremos = pd.concat([
        amostra.nsmallest(5, ALVO), amostra.nlargest(10, "erro_percentual"),
        amostra.nlargest(10, ALVO),
    ]).drop_duplicates().sort_values([ALVO, "erro_percentual"], ascending=[True, False])
    extremos[colunas].to_csv(RESULTADOS / "previsoes_extremos.csv", index=False)
    amostra.sample(n=min(20, len(amostra)), random_state=42)[colunas].to_csv(EXEMPLOS, index=False)

    print(json.dumps(relatorio, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
