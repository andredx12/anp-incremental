import csv
import re
from collections import Counter
from pathlib import Path

PASTA_RAW = Path("data/raw")


def ler_texto(caminho):
    conteudo = caminho.read_bytes()
    # tento os encodings na ordem, porque latin-1 aceita qualquer coisa
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return conteudo.decode(encoding), encoding
        except UnicodeDecodeError:
            continue


def formato(valor):
    # troco cada dígito por 9 para comparar só o formato: 05/11/2026 -> 99/99/9999
    return re.sub(r"\d", "9", valor.strip()) or "(vazio)"


def inspecionar(caminho):
    texto, encoding = ler_texto(caminho)
    cabecalho = texto.split("\n", 1)[0]
    separador = max(";,\t", key=cabecalho.count)
    linhas = csv.reader(texto.splitlines(), delimiter=separador)
    colunas = tuple(c.strip() for c in next(linhas))

    resumo = {"linhas": 0, "vazias": 0, "tortas": 0}
    contagens = {c: Counter() for c in ("data", "preco", "produto", "unidade")}
    nomes = {
        "data": "Data da Coleta",
        "preco": "Valor de Venda",
        "produto": "Produto",
        "unidade": "Unidade de Medida",
    }
    for linha in linhas:
        if not any(v.strip() for v in linha):
            resumo["vazias"] += 1
            continue
        resumo["linhas"] += 1
        if len(linha) != len(colunas):
            resumo["tortas"] += 1
            continue
        registro = dict(zip(colunas, linha))
        for chave, coluna in nomes.items():
            valor = registro.get(coluna, "(sem coluna)")
            if chave in ("data", "preco"):
                valor = formato(valor)
            contagens[chave][valor.strip()] += 1

    return (encoding, separador, colunas), resumo, contagens


def main():
    estruturas = {}
    totais = {c: Counter() for c in ("data", "preco", "produto", "unidade")}

    for caminho in sorted(PASTA_RAW.glob("*.csv")):
        estrutura, resumo, contagens = inspecionar(caminho)
        estruturas.setdefault(estrutura, []).append(caminho.name)
        for chave in totais:
            totais[chave].update(contagens[chave])
        print(f"{caminho.name:<32} {resumo['linhas']:>7} linhas  "
              f"{resumo['vazias']:>5} vazias  {resumo['tortas']:>5} tortas")

    print(f"\n{len(estruturas)} estrutura(s) diferente(s):")
    for (encoding, separador, colunas), arquivos in estruturas.items():
        print(f"\n- {len(arquivos)} arquivo(s), {encoding}, separador {separador!r}")
        print(f"  colunas: {', '.join(colunas)}")
        print(f"  arquivos: {', '.join(arquivos)}")

    for chave, contagem in totais.items():
        print(f"\n{chave}:")
        for valor, total in contagem.most_common(15):
            print(f"  {valor:<25} {total:>8}")


if __name__ == "__main__":
    main()