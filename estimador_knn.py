# estimador k-nn por comparaveis: preco = media dos k vizinhos mais parecidos

import numpy as np

K_PADRAO = 7

# niveis de busca, do mais especifico ao mais geral
NIVEIS = [
    ["fabricante", "modelo", "versao", "carroceria", "cambio"],
    ["fabricante", "modelo", "carroceria", "cambio"],
    ["fabricante", "modelo"],
    ["fabricante"],
]


def escala_ano_km(conexao):
    # media e desvio de ano e km para padronizar a distancia
    linha = conexao.execute(
        "SELECT AVG(ano), AVG(ano*ano), "
        "AVG(quilometragem_km), AVG(quilometragem_km*quilometragem_km) "
        "FROM veiculos"
    ).fetchone()
    a_med, a_sq, k_med, k_sq = linha
    a_std = max((a_sq - a_med * a_med) ** 0.5, 1.0)
    k_std = max((k_sq - k_med * k_med) ** 0.5, 1.0)
    return a_med, a_std, k_med, k_std


def _candidatos(conexao, filtros):
    where = " AND ".join(f"{coluna} = ?" for coluna in filtros)
    consulta = (
        f"SELECT ano, quilometragem_km, preco_usd FROM veiculos WHERE {where}"
    )
    return conexao.execute(consulta, list(filtros.values())).fetchall()


def estimar(conexao, dados, escala, k=K_PADRAO):
    # devolve (preco, n_comparaveis, campos_usados)
    a_med, a_std, k_med, k_std = escala
    alvo_a = (dados["ano"] - a_med) / a_std
    alvo_k = (dados["quilometragem_km"] - k_med) / k_std

    for campos in NIVEIS:
        filtros = {coluna: dados[coluna] for coluna in campos}
        candidatos = _candidatos(conexao, filtros)
        if not candidatos:
            continue
        arr = np.asarray(candidatos, dtype=float)  # colunas: ano, km, preco
        dist = ((arr[:, 0] - a_med) / a_std - alvo_a) ** 2 + (
            (arr[:, 1] - k_med) / k_std - alvo_k
        ) ** 2
        if len(arr) > k:
            vizinhos = np.argpartition(dist, k)[:k]
            preco = float(arr[vizinhos, 2].mean())
        else:
            preco = float(arr[:, 2].mean())
        return preco, len(arr), campos

    # raro: nenhum comparavel nem por fabricante
    media = conexao.execute("SELECT AVG(preco_usd) FROM veiculos").fetchone()[0]
    return float(media), 0, []
