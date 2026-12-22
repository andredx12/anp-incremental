# ANP Incremental

[![Pipeline ANP](https://github.com/andredx12/anp-incremental/actions/workflows/pipeline.yml/badge.svg)](https://github.com/andredx12/anp-incremental/actions/workflows/pipeline.yml)

Pipeline de dados que acompanha os preços de combustíveis publicados pela ANP. Toda semana ele verifica se saiu arquivo novo, baixa só o que falta, valida e carrega em um banco DuckDB com modelo estrela.

**792.191 preços · 8.434 postos · 417 municípios · 27 UFs · janeiro a novembro de 2026**

O banco pronto está na [Release "Dados atualizados"](https://github.com/andredx12/anp-incremental/releases/tag/dados).

Este projeto continua o [Brazil Fuel Data Pipeline](https://github.com/andredx12/brazil-fuel-data-pipeline), que cobre 2024 e 2025 em uma carga única.

## Como funciona

```mermaid
flowchart LR
    A[Página da ANP] -->|lista os links| B[raw<br/>CSV]
    B -->|limpa e tipa| C[silver<br/>Parquet]
    C -->|valida com pandera| D{Passou?}
    D -->|sim| E[gold<br/>DuckDB]
    D -->|não| F[Arquivo barrado<br/>e execução com erro]
```

| Etapa | Script | Como evita trabalho repetido |
|---|---|---|
| Listagem | `listar_arquivos.py` | Lê os links direto da página, sem nome fixo no código |
| Download | `baixar_arquivos.py` | Guarda o que já baixou e baixa de novo só se a URL mudar |
| Limpeza | `limpar_arquivos.py` | Processa só os arquivos brutos novos ou atualizados |
| Validação | `validar_arquivos.py` | Roda só nos arquivos que ainda vão entrar no banco |
| Carga | `carregar_gold.py` | Compara o hash do arquivo e troca o mês em vez de duplicar |

O `pipeline.py` roda tudo em sequência. O `inspecionar_arquivos.py` é de apoio: usei para conhecer os arquivos antes de escrever a limpeza.

## Decisões do projeto

**Ler a página em vez de montar a URL.** A ANP muda o nome dos arquivos ao longo do ano. Em 2026 encontrei `02-cados-abertos-preco-gasolina-etanol.csv` (com erro de digitação), arquivos sem extensão em abril e pelo menos quatro padrões de nome. Montar a URL na mão quebraria.

**Carga em transação.** Cada arquivo entra inteiro ou não entra. Se a quantidade de linhas inseridas não bater com a do arquivo, desfaço a carga.

**IDs estáveis.** As dimensões recebem só os registros novos e continuam a numeração, então os IDs que já existem não mudam.

**Verificação semanal.** A ANP não tem dia fixo de publicação. Quando não há nada novo, a execução não baixa nem carrega arquivos.

## Qualidade dos dados

Cada arquivo passa por estas regras antes de entrar no banco:

- campos obrigatórios sem nulos;
- preço entre R$ 2 e R$ 15;
- data dentro do mês do arquivo;
- CNPJ no formato correto;
- região, UF e produto conhecidos;
- unidade correta para cada produto;
- no máximo um preço por posto, produto e dia.

**O que a validação encontrou:** 6 coletas duplicadas em 792.197 linhas, todas em fevereiro. Investiguei e eram de um único posto em Santa Maria, com as coletas de dois dias gravadas duas vezes e com o mesmo preço. Passei a remover cópias idênticas na limpeza. Se o preço for diferente, o arquivo continua barrado, porque aí não dá para saber qual é o certo.

## O que os dados mostram em 2026

**1. O diesel disparou em março.** O S10 foi de R$ 6,15 para R$ 7,08 em um mês (+15%) e chegou a R$ 7,47 em abril. De janeiro a novembro subiu 18%, contra menos de 3% da gasolina comum.

| Preço médio | Jan | Fev | Mar | Abr | Jul | Nov |
|---|---:|---:|---:|---:|---:|---:|
| Diesel S10 | 6,16 | 6,15 | 7,08 | 7,47 | 7,00 | 7,28 |
| Gasolina | 6,33 | 6,31 | 6,60 | 6,76 | 6,62 | 6,50 |
| Etanol | 4,71 | 4,77 | 4,86 | 4,87 | 4,34 | 4,46 |

**2. O etanol ficou abaixo de 70% do preço da gasolina em 7 UFs:** MT, SP, MS, PR, GO, MG e DF. O DF está bem no limite (69,97%). Em 2025, no projeto anterior, eram 4.

**3. Roraima teve a gasolina mais cara e Minas Gerais a mais barata.** A média foi de R$ 7,50 contra R$ 6,33, diferença de R$ 1,17 por litro.

As médias são simples, por coleta. A pesquisa da ANP é uma amostra de postos e não considera o volume vendido.

## Modelo de dados

```mermaid
erDiagram
    dim_tempo ||--o{ fato_preco : tempo_id
    dim_posto ||--o{ fato_preco : posto_id
    dim_produto ||--o{ fato_preco : produto_id
    dim_local ||--o{ fato_preco : local_id
    dim_bandeira ||--o{ fato_preco : bandeira_id
```

Cada linha da `fato_preco` é uma coleta de preço. A tabela `controle_carga` registra o hash e a quantidade de linhas de cada arquivo carregado.

## Como rodar

Precisa de Python 3.11 ou mais novo.

```bash
git clone https://github.com/andredx12/anp-incremental.git
cd anp-incremental
python -m pip install -r requirements.txt
python src/pipeline.py
```

A primeira execução baixa cerca de 135 MB. As próximas baixam só o que for novo.

Para consultar o banco:

```python
import duckdb

con = duckdb.connect("data/gold/combustiveis.duckdb", read_only=True)
print(con.sql("""
    SELECT t.mes, round(avg(f.valor_venda), 2) AS preco_medio
    FROM fato_preco f
    JOIN dim_tempo   t USING (tempo_id)
    JOIN dim_produto p USING (produto_id)
    WHERE p.produto = 'DIESEL S10'
    GROUP BY t.mes
    ORDER BY t.mes
"""))
```

## Tecnologias

Python, pandas, pandera, Parquet, DuckDB, SQL e GitHub Actions.

## Fonte

[Série Histórica de Preços de Combustíveis, ANP](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis)

## Autor

**André Quintino**, estudante de Engenharia de Software na UMC.

[LinkedIn](https://www.linkedin.com/in/andre-quintino-dev) · [GitHub](https://github.com/andredx12) · [Kaggle](https://www.kaggle.com/andeklekkdk)
