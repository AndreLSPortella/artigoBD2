import sqlite3
from difflib import get_close_matches
from pathlib import Path

from estimador_knn import escala_ano_km, estimar, NIVEIS

RAIZ = Path(__file__).resolve().parent
BANCO = RAIZ / "dados" / "veiculos.db"

COLUNAS_CATEGORICAS = {"fabricante", "modelo", "versao", "carroceria", "cambio"}


def normalizar(texto):
    return texto.strip().lower()


def selecionar_opcao(rotulo, sugestoes, dominio):
    # sugestoes: opcoes contextuais (coerentes com as escolhas anteriores)
    # dominio: todos os valores validos do campo; aceita qualquer um deles
    sugestoes = sorted(set(sugestoes))
    dominio = set(dominio)

    while True:
        if sugestoes and len(sugestoes) <= 15:
            print(f"opcoes: {', '.join(sugestoes)}")

        entrada = normalizar(
            input(f"{rotulo} (digite ? para listar ou sair para encerrar): ")
        )

        if entrada == "sair":
            raise SystemExit

        if entrada == "?":
            print(", ".join(sugestoes))
            continue

        if not entrada:
            continue

        if entrada in dominio:
            return entrada

        # aceita qualquer valor: mostra parecidos como referencia e relaxa a busca
        parecidos = [o for o in sugestoes if entrada in o][:5]
        if not parecidos:
            parecidos = get_close_matches(entrada, sugestoes, n=3, cutoff=0.5)
        if parecidos:
            print(f"'{entrada}' nao consta (parecidos: {', '.join(parecidos)}); usando assim mesmo, a busca sera relaxada.")
        else:
            print(f"'{entrada}' nao consta na base; usando assim mesmo, a busca sera relaxada.")
        return entrada


def ler_inteiro(rotulo, ref_min, ref_max):
    # os limites servem de referencia, nao de trava:
    # aceita valores fora da faixa observada, avisando que e extrapolacao
    while True:
        entrada = normalizar(input(f"{rotulo} [referencia: {ref_min} a {ref_max}]: "))

        if entrada == "sair":
            raise SystemExit

        try:
            valor = int(entrada.replace(".", "").replace(",", ""))
        except ValueError:
            print("digite apenas um numero inteiro.")
            continue

        if valor <= 0:
            print("digite um numero positivo.")
            continue

        if valor < ref_min or valor > ref_max:
            print("aviso: fora da faixa observada; estimativa por extrapolacao (menos apoio).")

        return valor


def formatar_dolar(valor):
    return f"US$ {valor:,.0f}".replace(",", ".")


def construir_filtro(filtros):
    if not filtros:
        return "", []
    clausulas = [f"{coluna} = ?" for coluna in filtros]
    return " WHERE " + " AND ".join(clausulas), list(filtros.values())


def buscar_opcoes(conexao, coluna, filtros=None):
    if coluna not in COLUNAS_CATEGORICAS:
        raise ValueError("coluna de consulta nao permitida")

    filtros = filtros or {}
    if not set(filtros).issubset(COLUNAS_CATEGORICAS):
        raise ValueError("filtro de consulta nao permitido")

    where, valores = construir_filtro(filtros)
    consulta = f"SELECT DISTINCT {coluna} FROM veiculos{where} ORDER BY {coluna}"
    return [linha[0] for linha in conexao.execute(consulta, valores)]


def limites_relaxados(conexao, categoricos):
    # limites de ano/km no nivel mais especifico que tenha registros,
    # seguindo a mesma ordem de relaxamento do estimador
    for campos in NIVEIS:
        filtros = {c: categoricos[c] for c in campos}
        where = " AND ".join(f"{c} = ?" for c in filtros)
        linha = conexao.execute(
            "SELECT MIN(ano), MAX(ano), MIN(quilometragem_km), MAX(quilometragem_km), COUNT(*)"
            f" FROM veiculos WHERE {where}",
            list(filtros.values()),
        ).fetchone()
        if linha[4]:
            return campos, linha[0], linha[1], linha[2], linha[3]
    linha = conexao.execute(
        "SELECT MIN(ano), MAX(ano), MIN(quilometragem_km), MAX(quilometragem_km) FROM veiculos"
    ).fetchone()
    return [], linha[0], linha[1], linha[2], linha[3]


def opcoes_contextuais(conexao, coluna, filtros):
    # sugestoes coerentes com o que ja foi escolhido;
    # se o filtro ficar vazio, relaxa tirando a escolha mais recente
    chaves = list(filtros)
    while True:
        opcoes = buscar_opcoes(conexao, coluna, {c: filtros[c] for c in chaves})
        if opcoes or not chaves:
            return opcoes
        chaves = chaves[:-1]


def realizar_previsao(conexao, escala):
    categoricos = {}
    for coluna in ("fabricante", "modelo", "versao", "carroceria", "cambio"):
        # aceita qualquer valor do campo; sugere so o que faz sentido no contexto
        sugestoes = opcoes_contextuais(conexao, coluna, categoricos)
        dominio = buscar_opcoes(conexao, coluna)
        categoricos[coluna] = selecionar_opcao(coluna, sugestoes, dominio)

    campos_ref, ano_min, ano_max, km_min, km_max = limites_relaxados(conexao, categoricos)
    if len(campos_ref) < 5:
        base = ", ".join(campos_ref) or "media geral"
        print(f"combinacao exata sem registros; comparaveis obtidos por {base}.")

    ano = ler_inteiro("ano", int(ano_min), int(ano_max))
    quilometragem = ler_inteiro("quilometragem em km", int(km_min), int(km_max))

    dados = {**categoricos, "ano": ano, "quilometragem_km": quilometragem}
    preco, quantidade, campos = estimar(conexao, dados, escala)

    print()
    print("=" * 52)
    print(f"preco estimado: {formatar_dolar(preco)}")
    print(f"media dos {min(quantidade, 7)} veiculos comparaveis mais parecidos")
    print(f"comparaveis encontrados no SQLite: {quantidade}")
    if len(campos) < 5:
        print("aviso: estimativa relaxada; baseada em uma combinacao menos especifica.")
    elif quantidade < 10:
        print("aviso: existem poucos veiculos comparaveis na base.")
    print("=" * 52)
    print("estimativa academica baseada em leiloes dos EUA de 2014 e 2015.")


def main():
    if not BANCO.exists():
        print("erro: o banco SQLite dados/veiculos.db nao foi encontrado.")
        return

    print("carregando banco SQLite...")
    conexao = sqlite3.connect(BANCO)
    conexao.row_factory = sqlite3.Row
    escala = escala_ano_km(conexao)

    print()
    print("estimativa de precos de veiculos usados (k vizinhos mais proximos)")
    print("as opcoes apresentadas sao consultadas no banco SQLite.")
    print()

    try:
        while True:
            try:
                realizar_previsao(conexao, escala)
            except (EOFError, KeyboardInterrupt, SystemExit):
                print()
                break

            continuar = normalizar(input("\ndeseja realizar outra previsao? [s/n]: "))
            if continuar != "s":
                break
            print()
    finally:
        conexao.close()

    print("aplicacao encerrada.")


if __name__ == "__main__":
    main()
