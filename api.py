
"""
NetSonda - API REST
Consulta status, incidentes e disponibilidade.
"""

import sqlite3
from pathlib import Path
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

BANCO = Path(__file__).with_name("netsonda.db")


def conectar_banco():
    conexao = sqlite3.connect(BANCO, timeout=10)
    conexao.row_factory = sqlite3.Row
    return conexao


@app.route("/api/status", methods=["GET"])
def status():
    if not BANCO.exists():
        return jsonify({"erro": "Banco não encontrado."}), 503

    conexao = conectar_banco()

    try:
        registros = conexao.execute("""
            SELECT nome, protocolo, destino, porta,
                   estado_atual, ultima_medicao
            FROM alvos
            ORDER BY nome
        """).fetchall()

        return jsonify({
            "total": len(registros),
            "alvos": [dict(r) for r in registros]
        })

    finally:
        conexao.close()


@app.route("/api/incidentes", methods=["GET"])
def incidentes():
    if not BANCO.exists():
        return jsonify({"erro": "Banco não encontrado."}), 503

    conexao = conectar_banco()

    try:
        registros = conexao.execute("""
            SELECT i.id, a.nome AS alvo, i.sonda_id,
                   i.inicio, i.fim, i.duracao_segundos
            FROM incidentes i
            INNER JOIN alvos a ON a.id = i.alvo_id
            ORDER BY i.inicio DESC
        """).fetchall()

        return jsonify({
            "total": len(registros),
            "incidentes": [dict(r) for r in registros]
        })

    finally:
        conexao.close()


def calcular_tempo_fora(intervalos):
    if not intervalos:
        return 0.0

    intervalos.sort(key=lambda item: item[0])

    inicio_atual, fim_atual = intervalos[0]
    total = 0.0

    for inicio, fim in intervalos[1:]:
        if inicio <= fim_atual:
            fim_atual = max(fim_atual, fim)
        else:
            total += (fim_atual - inicio_atual).total_seconds()
            inicio_atual = inicio
            fim_atual = fim

    total += (fim_atual - inicio_atual).total_seconds()

    return total


@app.route("/api/disponibilidade", methods=["GET"])
def disponibilidade():

    if not BANCO.exists():
        return jsonify({"erro": "Banco não encontrado."}), 503

    try:
        dias = int(request.args.get("dias", "7"))
    except ValueError:
        return jsonify({
            "erro": "O parâmetro dias deve ser um número inteiro."
        }), 400

    if dias < 1 or dias > 365:
        return jsonify({
            "erro": "Informe um período entre 1 e 365 dias."
        }), 400

    agora = datetime.now(timezone.utc)
    inicio_periodo = agora - timedelta(days=dias)

    conexao = conectar_banco()

    try:
        alvos = conexao.execute("""
            SELECT id, nome, estado_atual
            FROM alvos
            ORDER BY nome
        """).fetchall()

        resultados = []

        for alvo in alvos:

            # Descobre quando começou o monitoramento deste alvo.
            primeira = conexao.execute("""
                SELECT MIN(momento)
                FROM medicoes
                WHERE alvo_id = ?
            """, (alvo["id"],)).fetchone()[0]

            if primeira is None:
                resultados.append({
                    "alvo": alvo["nome"],
                    "estado_atual": alvo["estado_atual"],
                    "disponibilidade_percentual": None,
                    "situacao_calculo": "sem_medicoes"
                })
                continue

            primeira_medicao = datetime.fromisoformat(primeira)

            # Usa o início solicitado ou o início real do monitoramento,
            # considerando sempre a data mais recente.
            inicio_monitoramento = max(
                inicio_periodo,
                primeira_medicao
            )

            tempo_monitorado = (
                agora - inicio_monitoramento
            ).total_seconds()

            if tempo_monitorado <= 0:
                resultados.append({
                    "alvo": alvo["nome"],
                    "estado_atual": alvo["estado_atual"],
                    "disponibilidade_percentual": None,
                    "situacao_calculo": "periodo_insuficiente"
                })
                continue

            # Busca os incidentes que cruzam o período monitorado.
            registros = conexao.execute("""
                SELECT inicio, fim
                FROM incidentes
                WHERE alvo_id = ?
                  AND inicio < ?
                  AND (fim IS NULL OR fim > ?)
            """, (
                alvo["id"],
                agora.isoformat(),
                inicio_monitoramento.isoformat()
            )).fetchall()

            intervalos = []

            for registro in registros:

                inicio = datetime.fromisoformat(registro["inicio"])

                if registro["fim"]:
                    fim = datetime.fromisoformat(registro["fim"])
                else:
                    fim = agora

                inicio = max(inicio, inicio_monitoramento)
                fim = min(fim, agora)

                if fim > inicio:
                    intervalos.append((inicio, fim))

            tempo_fora = calcular_tempo_fora(intervalos)

            # Impede que o tempo fora ultrapasse o tempo monitorado.
            tempo_fora = min(tempo_fora, tempo_monitorado)

            percentual_fora = (
                tempo_fora / tempo_monitorado
            ) * 100

            percentual_disponivel = max(
                0,
                100 - percentual_fora
            )

            resultados.append({
                "alvo": alvo["nome"],
                "estado_atual": alvo["estado_atual"],
                "inicio_monitoramento": inicio_monitoramento.isoformat(),
                "tempo_monitorado_segundos": round(
                    tempo_monitorado, 2
                ),
                "tempo_fora_segundos": round(tempo_fora, 2),
                "disponibilidade_percentual": round(
                    percentual_disponivel, 2
                )
            })

        return jsonify({
            "periodo_solicitado_dias": dias,
            "resultados": resultados
        })

    finally:
        conexao.close()


if __name__ == "__main__":

    print("NETSONDA - API REST")
    print("Endereço: http://127.0.0.1:5000")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True
    )
