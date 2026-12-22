import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

PAGINA_ANP = (
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/"
    "serie-historica-de-precos-de-combustiveis"
)
PRODUTOS = ["gasolina-etanol", "diesel-gnv"]
ANO_INICIAL = 2026  # 2024 e 2025 já estão no brazil-fuel-data-pipeline


def extrair_arquivos(html):
    """Retorna os arquivos mensais encontrados no HTML da página."""
    arquivos = {}
    for link in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        url = urljoin(PAGINA_ANP, link["href"].strip())

        # os mensais ficam em /dsan/<ano>/<nome do arquivo>
        partes = re.search(r"/dsan/(\d{4})/([^/?#]+)", url)
        if not partes:
            continue
        ano, nome = int(partes[1]), partes[2].lower()
        produto = next((p for p in PRODUTOS if p in nome), None)
        if ano < ANO_INICIAL or produto is None:
            continue

        # o mês vem no começo do nome (2026) ou no fim (padrão de 2025)
        mes = re.match(r"(\d{2})-", nome) or re.search(r"-(\d{2})(?:\.csv)?$", nome)
        if not mes or not 1 <= int(mes[1]) <= 12:
            print(f"AVISO: não identifiquei o mês de {url}")
            continue

        periodo = f"{ano}-{mes[1]}"
        arquivos[(periodo, produto)] = url

    return [
        {"periodo": periodo, "produto": produto, "url": url}
        for (periodo, produto), url in sorted(arquivos.items())
    ]


def listar_arquivos():
    resposta = requests.get(PAGINA_ANP, timeout=60)
    resposta.raise_for_status()
    arquivos = extrair_arquivos(resposta.text)
    if not arquivos:
        raise RuntimeError("Nenhum arquivo mensal encontrado, a página pode ter mudado.")
    return arquivos


if __name__ == "__main__":
    arquivos = listar_arquivos()
    for a in arquivos:
        print(a["periodo"], a["produto"], a["url"].split("/")[-1])
    print(f"\nTotal: {len(arquivos)} arquivos")