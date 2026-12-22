import time

import baixar_arquivos
import carregar_gold
import limpar_arquivos

# a validação roda dentro da carga, assim um mês ruim não trava os outros
ETAPAS = [
    ("Download", baixar_arquivos.main),
    ("Limpeza", limpar_arquivos.main),
    ("Validação e carga", carregar_gold.main),
]


def main():
    inicio = time.perf_counter()
    for numero, (nome, executar) in enumerate(ETAPAS, start=1):
        print(f"\n=== {numero}/{len(ETAPAS)} {nome} ===", flush=True)
        # se uma etapa falhar, o erro sobe e as próximas não rodam
        executar()
    print(f"\nPipeline concluído em {time.perf_counter() - inicio:.1f}s")


if __name__ == "__main__":
    main()