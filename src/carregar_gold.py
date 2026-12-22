import hashlib
from pathlib import Path

import duckdb

from validar_arquivos import validar

PASTA_SILVER = Path("data/silver")
BANCO = Path("data/gold/combustiveis.duckdb")

TABELAS = """
CREATE TABLE IF NOT EXISTS dim_tempo (
    tempo_id INTEGER PRIMARY KEY, data DATE, ano INTEGER, mes INTEGER, trimestre INTEGER
);
CREATE TABLE IF NOT EXISTS dim_produto (
    produto_id INTEGER PRIMARY KEY, produto VARCHAR, unidade VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_local (
    local_id INTEGER PRIMARY KEY, regiao VARCHAR, uf VARCHAR, municipio VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_bandeira (
    bandeira_id INTEGER PRIMARY KEY, bandeira VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_posto (
    posto_id INTEGER PRIMARY KEY, cnpj VARCHAR, revenda VARCHAR, rua VARCHAR,
    numero VARCHAR, bairro VARCHAR, cep VARCHAR, visto_em DATE
);
CREATE TABLE IF NOT EXISTS fato_preco (
    tempo_id INTEGER, posto_id INTEGER, produto_id INTEGER, local_id INTEGER,
    bandeira_id INTEGER, valor_venda DOUBLE, arquivo_origem VARCHAR
);
CREATE TABLE IF NOT EXISTS controle_carga (
    arquivo VARCHAR PRIMARY KEY, hash VARCHAR, linhas INTEGER, carregado_em TIMESTAMP
);
"""

# em cada dimensão insiro só o que é novo, continuando a numeração,
# assim os IDs que já existem nunca mudam
DIMENSOES = """
INSERT INTO dim_tempo
SELECT DISTINCT CAST(strftime(data_coleta, '%Y%m%d') AS INTEGER), CAST(data_coleta AS DATE),
       year(data_coleta), month(data_coleta), quarter(data_coleta)
FROM novo
WHERE CAST(data_coleta AS DATE) NOT IN (SELECT data FROM dim_tempo);

INSERT INTO dim_produto
SELECT (SELECT coalesce(max(produto_id), 0) FROM dim_produto)
       + row_number() OVER (ORDER BY produto), produto, unidade
FROM (SELECT produto, unidade FROM novo EXCEPT SELECT produto, unidade FROM dim_produto);

INSERT INTO dim_local
SELECT (SELECT coalesce(max(local_id), 0) FROM dim_local)
       + row_number() OVER (ORDER BY uf, municipio), regiao, uf, municipio
FROM (SELECT regiao, uf, municipio FROM novo EXCEPT SELECT regiao, uf, municipio FROM dim_local);

INSERT INTO dim_bandeira
SELECT (SELECT coalesce(max(bandeira_id), 0) FROM dim_bandeira)
       + row_number() OVER (ORDER BY bandeira), bandeira
FROM (SELECT bandeira FROM novo EXCEPT SELECT bandeira FROM dim_bandeira);

-- do posto guardo o cadastro mais recente
CREATE OR REPLACE TEMP TABLE posto_novo AS
SELECT DISTINCT ON (cnpj) cnpj, revenda, rua, numero, bairro, cep,
       CAST(data_coleta AS DATE) AS visto_em
FROM novo
ORDER BY cnpj, data_coleta DESC;

UPDATE dim_posto p
SET revenda = n.revenda, rua = n.rua, numero = n.numero,
    bairro = n.bairro, cep = n.cep, visto_em = n.visto_em
FROM posto_novo n
WHERE p.cnpj = n.cnpj AND n.visto_em > p.visto_em;

INSERT INTO dim_posto
SELECT (SELECT coalesce(max(posto_id), 0) FROM dim_posto) + row_number() OVER (ORDER BY cnpj),
       cnpj, revenda, rua, numero, bairro, cep, visto_em
FROM posto_novo
WHERE cnpj NOT IN (SELECT cnpj FROM dim_posto);
"""

FATO = """
INSERT INTO fato_preco
SELECT t.tempo_id, p.posto_id, pr.produto_id, l.local_id, b.bandeira_id,
       n.valor_venda, n.arquivo_origem
FROM novo n
JOIN dim_tempo    t  ON t.data = CAST(n.data_coleta AS DATE)
JOIN dim_posto    p  ON p.cnpj = n.cnpj
JOIN dim_produto  pr ON pr.produto = n.produto AND pr.unidade = n.unidade
JOIN dim_local    l  ON l.regiao = n.regiao AND l.uf = n.uf AND l.municipio = n.municipio
JOIN dim_bandeira b  ON b.bandeira = n.bandeira
"""


def contar(con, tabela):
    return con.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0]


def carregar(con, caminho, hash_arquivo):
    con.execute("BEGIN")
    try:
        con.execute(
            "CREATE OR REPLACE TEMP TABLE novo AS SELECT * FROM read_parquet(?)",
            [str(caminho)],
        )
        # se o arquivo já foi carregado antes, troco as linhas dele em vez de duplicar
        con.execute(
            "DELETE FROM fato_preco WHERE arquivo_origem IN (SELECT arquivo_origem FROM novo)"
        )
        antes = contar(con, "fato_preco")
        con.execute(DIMENSOES)
        con.execute(FATO)

        linhas = contar(con, "novo")
        inseridas = contar(con, "fato_preco") - antes
        if inseridas != linhas:
            raise ValueError(f"{caminho.name}: esperava {linhas} linhas, entraram {inseridas}")

        con.execute(
            "INSERT OR REPLACE INTO controle_carga VALUES (?, ?, ?, now()::TIMESTAMP)",
            [caminho.name, hash_arquivo, linhas],
        )
        con.execute("COMMIT")
    except Exception:
        # ou entra o mês inteiro ou não entra nada
        con.execute("ROLLBACK")
        raise
    return linhas


def main():
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(BANCO))
    con.execute(TABELAS)

    carregados = dict(con.execute("SELECT arquivo, hash FROM controle_carga").fetchall())
    hashes = {
        c: hashlib.md5(c.read_bytes()).hexdigest() for c in sorted(PASTA_SILVER.glob("*.parquet"))
    }
    pendentes = {c: h for c, h in hashes.items() if carregados.get(c.name) != h}
    print(f"{len(hashes)} arquivos na silver, {len(pendentes)} para carregar")

    barrados = 0
    for caminho, hash_arquivo in pendentes.items():
        problemas = validar(caminho)
        if problemas:
            barrados += 1
            print(f"BARRADO {caminho.stem}: {problemas}")
            continue
        print(f"OK      {caminho.stem:<28} {carregar(con, caminho, hash_arquivo):>6} linhas")

    print()
    for tabela in ("fato_preco", "dim_tempo", "dim_produto", "dim_local", "dim_bandeira", "dim_posto"):
        print(f"{tabela:<13} {contar(con, tabela):>7}")
    con.close()

    if barrados:
        raise SystemExit(f"\n{barrados} arquivo(s) barrado(s) na validação.")


if __name__ == "__main__":
    main()