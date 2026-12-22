import json
from pathlib import Path

import requests

from listar_arquivos import listar_arquivos

PASTA_RAW = Path("data/raw")
CONTROLE = Path("data/controle.json")


def ler_controle():
    if CONTROLE.exists():
        return json.loads(CONTROLE.read_text(encoding="utf-8"))
    return {}


def salvar_controle(controle):
    CONTROLE.write_text(json.dumps(controle, indent=2), encoding="utf-8")


def nome_local(arquivo):
    # padronizo o nome, já que a ANP muda o dela quase todo mês
    return f"{arquivo['periodo']}_{arquivo['produto']}.csv"


def filtrar_novos(arquivos, controle):
    # comparo a URL também: se a ANP trocar o link do mês, baixo de novo
    return [
        a for a in arquivos
        if controle.get(nome_local(a)) != a["url"]
        or not (PASTA_RAW / nome_local(a)).exists()
    ]


def baixar(arquivo):
    resposta = requests.get(arquivo["url"], timeout=180)
    resposta.raise_for_status()
    conteudo = resposta.content

    # não salvo página de erro (HTML), zip/xlsx ou arquivo vazio como se fosse CSV
    if not conteudo.strip() or conteudo.lstrip().startswith((b"<", b"PK")):
        raise ValueError("o conteúdo não parece um CSV")

    (PASTA_RAW / nome_local(arquivo)).write_bytes(conteudo)
    return len(conteudo) / 1e6


def main():
    PASTA_RAW.mkdir(parents=True, exist_ok=True)
    controle = ler_controle()
    arquivos = listar_arquivos()
    novos = filtrar_novos(arquivos, controle)
    print(f"{len(arquivos)} arquivos na ANP, {len(novos)} para baixar")

    falhas = 0
    for arquivo in novos:
        nome = nome_local(arquivo)
        try:
            tamanho = baixar(arquivo)
        except (requests.RequestException, ValueError) as erro:
            falhas += 1
            print(f"ERRO {nome}: {erro}")
            continue

        # anoto a cada download, assim não perco nada se cair no meio
        controle[nome] = arquivo["url"]
        salvar_controle(controle)
        print(f"OK   {nome} ({tamanho:.1f} MB)")

    if falhas:
        raise SystemExit(f"\n{falhas} arquivo(s) falharam, rode de novo para tentar só esses.")
    print("\nTudo em dia.")


if __name__ == "__main__":
    main()