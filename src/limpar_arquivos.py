from pathlib import Path

import pandas as pd

PASTA_RAW = Path("data/raw")
PASTA_SILVER = Path("data/silver")

# deixo de fora Complemento (quase sempre vazio) e Valor de Compra (a ANP não preenche mais)
COLUNAS = {
    "Regiao - Sigla": "regiao",
    "Estado - Sigla": "uf",
    "Municipio": "municipio",
    "Revenda": "revenda",
    "CNPJ da Revenda": "cnpj",
    "Nome da Rua": "rua",
    "Numero Rua": "numero",
    "Bairro": "bairro",
    "Cep": "cep",
    "Produto": "produto",
    "Data da Coleta": "data_coleta",
    "Valor de Venda": "valor_venda",
    "Unidade de Medida": "unidade",
    "Bandeira": "bandeira",
}


def limpar(caminho):
    # leio tudo como texto para não perder zeros à esquerda de CNPJ e CEP
    df = pd.read_csv(
        caminho, sep=";", encoding="utf-8-sig", dtype=str, usecols=list(COLUNAS)
    )
    df = df.dropna(how="all").rename(columns=COLUNAS)

    for coluna in df.columns:
        df[coluna] = df[coluna].str.strip()

    # o que não converter vira nulo, e barro esses nulos na checagem de qualidade
    df["data_coleta"] = pd.to_datetime(
        df["data_coleta"], format="%d/%m/%Y", errors="coerce"
    )
    df["valor_venda"] = pd.to_numeric(
        df["valor_venda"].str.replace(",", ".", regex=False), errors="coerce"
    )
    df["unidade"] = df["unidade"].replace({"R$ / m3": "R$ / m³"})
    # removo só cópias idênticas: preços diferentes no mesmo dia continuam barrados na validação
    antes = len(df)
    df = df.drop_duplicates()
    if len(df) < antes:
        print(f"     {caminho.stem}: removi {antes - len(df)} cópia(s)")
    df["arquivo_origem"] = caminho.name
    return df


def precisa_limpar(bruto, limpo):
    # limpo só se ainda não existe ou se baixei uma versão mais nova do bruto
    return not limpo.exists() or bruto.stat().st_mtime > limpo.stat().st_mtime


def main():
    PASTA_SILVER.mkdir(parents=True, exist_ok=True)
    brutos = sorted(PASTA_RAW.glob("*.csv"))
    pendentes = [
        b for b in brutos
        if precisa_limpar(b, PASTA_SILVER / f"{b.stem}.parquet")
    ]
    print(f"{len(brutos)} arquivos brutos, {len(pendentes)} para limpar")

    for bruto in pendentes:
        df = limpar(bruto)
        df.to_parquet(PASTA_SILVER / f"{bruto.stem}.parquet", index=False)
        nulos = int(df[["data_coleta", "valor_venda"]].isna().sum().sum())
        print(f"OK   {bruto.stem:<28} {len(df):>6} linhas, {nulos} sem data ou preço")

    total = sum(len(pd.read_parquet(p, columns=["uf"])) for p in PASTA_SILVER.glob("*.parquet"))
    print(f"\nTotal na silver: {total} linhas")


if __name__ == "__main__":
    main()