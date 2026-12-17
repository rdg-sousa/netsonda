
import csv
import requests
from pathlib import Path
from datetime import datetime

API_URL = "http://127.0.0.1:5000/api/disponibilidade?dias=1"

ARQUIVO = Path(__file__).with_name("relatorio_24h.csv")


def gerar_relatorio():

    print("NETSONDA - RELATORIO DE 24 HORAS")

    try:
        resposta = requests.get(API_URL, timeout=10)
        resposta.raise_for_status()
        dados = resposta.json()

    except requests.RequestException as erro:
        print("Erro ao consultar a API:", erro)
        return

    resultados = dados.get("resultados", [])

    if not resultados:
        print("Nenhum resultado encontrado.")
        return

    colunas = [
        "gerado_em",
        "alvo",
        "estado_atual",
        "inicio_monitoramento",
        "tempo_monitorado_segundos",
        "tempo_fora_segundos",
        "disponibilidade_percentual"
    ]

    try:
        with open(
            ARQUIVO,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as arquivo:

            escritor = csv.DictWriter(
                arquivo,
                fieldnames=colunas,
                delimiter=";"
            )

            escritor.writeheader()

            for item in resultados:

                linha = {
                    "gerado_em": datetime.now().astimezone().isoformat(),
                    "alvo": item.get("alvo", ""),
                    "estado_atual": item.get("estado_atual", ""),
                    "inicio_monitoramento": item.get(
                        "inicio_monitoramento", ""
                    ),
                    "tempo_monitorado_segundos": item.get(
                        "tempo_monitorado_segundos", ""
                    ),
                    "tempo_fora_segundos": item.get(
                        "tempo_fora_segundos", ""
                    ),
                    "disponibilidade_percentual": item.get(
                        "disponibilidade_percentual", ""
                    )
                }

                escritor.writerow(linha)

        print("Relatorio criado com sucesso!")
        print("Arquivo:", ARQUIVO)

        for item in resultados:
            print(
                item["alvo"],
                "- Disponibilidade:",
                item.get("disponibilidade_percentual", "Sem dados")
            )

    except OSError as erro:
        print("Erro ao salvar CSV:", erro)


if __name__ == "__main__":
    gerar_relatorio()
