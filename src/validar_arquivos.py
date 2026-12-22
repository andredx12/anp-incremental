from pathlib import Path

import pandas as pd
import pandera.pandas as pa

PASTA_SILVER = Path("data/silver")

REGIOES = ["N", "NE", "CO", "SE", "S"]
UFS = [
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
    "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
]
UNIDADES = {
    "GASOLINA": "R$ / litro",
    "GASOLINA ADITIVADA": "R$ / litro",
    "ETANOL": "R$ / litro",
    "DIESEL": "R$ / litro",
    "DIESEL S10": "R$ / litro",
    "GNV": "R$ / m³",
}
# faixa larga de propósito: quero pegar erro de digitação, não preço caro
PRECO_MIN, PRECO_MAX = 2, 15


def criar_schema(periodo):
    """Monta as regras de um mês, no formato AAAA-MM."""
    return pa.DataFrameSchema(
        {
            "regiao": pa.Column(str, pa.Check.isin(REGIOES, error="região desconhecida")),
            "uf": pa.Column(str, pa.Check.isin(UFS, error="UF desconhecida")),
            "municipio": pa.Column(str),
            "revenda": pa.Column(str),
            "cnpj": pa.Column(
                str,
                pa.Check.str_matches(
                    r"^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$", error="CNPJ fora do formato"
                ),
            ),
            "produto": pa.Column(
                str, pa.Check.isin(list(UNIDADES), error="produto desconhecido")
            ),
            "data_coleta": pa.Column(
                "datetime64[us]",
                pa.Check(
                    lambda s: s.dt.strftime("%Y-%m") == periodo,
                    error="data fora do mês do arquivo",
                ),
            ),
            "valor_venda": pa.Column(
                float, pa.Check.in_range(PRECO_MIN, PRECO_MAX, error="preço fora da faixa")
            ),
            "bandeira": pa.Column(str),
        },
        checks=[
            pa.Check(
                lambda df: df["produto"].map(UNIDADES) == df["unidade"],
                error="unidade errada para o produto",
            ),
            # o mesmo posto não deveria ter dois preços do mesmo produto no mesmo dia
            pa.Check(
                lambda df: ~df.duplicated(["cnpj", "produto", "data_coleta"]),
                error="coleta duplicada",
            ),
        ],
    )


def validar(caminho):
    """Retorna os problemas do arquivo: quantas linhas quebram cada regra."""
    df = pd.read_parquet(caminho)
    if df.empty:
        return {"arquivo sem linhas": 1}
    try:
        # com lazy=True junto todos os problemas em vez de parar no primeiro
        criar_schema(caminho.name[:7]).validate(df, lazy=True)
    except pa.errors.SchemaErrors as erro:
        falhas = erro.failure_cases
        regra = falhas["check"].astype(str).where(
            falhas["check"] != "not_nullable", "nulo em " + falhas["column"].astype(str)
        )
        # conto por linha, porque uma regra da tabela aponta várias colunas da mesma linha
        return falhas.assign(regra=regra).groupby("regra")["index"].nunique().to_dict()
    return {}


def main():
    arquivos = sorted(PASTA_SILVER.glob("*.parquet"))
    if not arquivos:
        raise SystemExit("Nenhum arquivo na silver, rode a limpeza antes.")

    reprovados = 0
    for caminho in arquivos:
        problemas = validar(caminho)
        if not problemas:
            print(f"OK        {caminho.stem}")
            continue
        reprovados += 1
        print(f"REPROVADO {caminho.stem}")
        for regra, linhas in problemas.items():
            print(f"          {regra}: {linhas} linha(s)")

    print(f"\n{len(arquivos) - reprovados} aprovados, {reprovados} reprovados")
    if reprovados:
        raise SystemExit(1)


if __name__ == "__main__":
    main()