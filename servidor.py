
"""
NetSonda - Servidor TCP central
Recebe medições das sondas por mensagens JSON.
"""

import json
import os
import socket
import sqlite3
import threading
import secrets
from pathlib import Path
from datetime import datetime, timezone

HOST = "0.0.0.0"
PORTA = 9000

BANCO = Path(__file__).with_name("netsonda.db")


# Tokens das sondas: ficam nas variáveis de ambiente,
# nunca diretamente neste código.
TOKENS_DISPOSITIVOS = {
    "lab1": os.environ.get("TOKEN_LAB1", ""),
    "simulador": os.environ.get("TOKEN_SIMULADOR", ""),
}


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conectar_banco():
    conexao = sqlite3.connect(BANCO, timeout=10)
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def preparar_banco():
    conexao = conectar_banco()

    try:
        conexao.executescript("""
            CREATE TABLE IF NOT EXISTS sondas (
                id TEXT PRIMARY KEY,
                ultima_conexao TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alvos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE,
                protocolo TEXT NOT NULL,
                destino TEXT NOT NULL,
                porta INTEGER,
                estado_atual TEXT NOT NULL DEFAULT 'desconhecido',
                ultima_medicao TEXT
            );

            CREATE TABLE IF NOT EXISTS medicoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sonda_id TEXT NOT NULL,
                alvo_id INTEGER NOT NULL,
                momento TEXT NOT NULL,
                estado TEXT NOT NULL,
                latencia_ms REAL,
                detalhe TEXT,
                FOREIGN KEY (sonda_id) REFERENCES sondas(id),
                FOREIGN KEY (alvo_id) REFERENCES alvos(id)
            );

            CREATE TABLE IF NOT EXISTS incidentes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alvo_id INTEGER NOT NULL,
                sonda_id TEXT NOT NULL,
                inicio TEXT NOT NULL,
                fim TEXT,
                duracao_segundos REAL,
                FOREIGN KEY (alvo_id) REFERENCES alvos(id),
                FOREIGN KEY (sonda_id) REFERENCES sondas(id)
            );
        """)

        conexao.commit()
        print("Banco SQLite preparado com sucesso.")

    finally:
        conexao.close()


def registrar_medicao(sonda_id, dados):
    nome = dados["alvo"]
    protocolo = dados["protocolo"]
    destino = dados["destino"]
    porta = dados.get("porta")
    estado = dados["estado"]
    latencia = dados.get("latencia_ms")
    detalhe = dados.get("detalhe", "")

    if protocolo not in ("tcp", "dns", "http"):
        raise ValueError("Protocolo inválido.")

    if estado not in ("ok", "falha"):
        raise ValueError("Estado inválido.")

    momento = agora()
    conexao = conectar_banco()

    try:
        conexao.execute(
            """
            INSERT INTO sondas (id, ultima_conexao)
            VALUES (?, ?)
            ON CONFLICT(id)
            DO UPDATE SET ultima_conexao = excluded.ultima_conexao
            """,
            (sonda_id, momento)
        )

        alvo = conexao.execute(
            "SELECT id, estado_atual FROM alvos WHERE nome = ?",
            (nome,)
        ).fetchone()

        if alvo is None:
            cursor = conexao.execute(
                """
                INSERT INTO alvos
                (nome, protocolo, destino, porta, estado_atual, ultima_medicao)
                VALUES (?, ?, ?, ?, 'desconhecido', ?)
                """,
                (nome, protocolo, destino, porta, momento)
            )

            alvo_id = cursor.lastrowid
            estado_anterior = "desconhecido"

        else:
            alvo_id, estado_anterior = alvo

            conexao.execute(
                """
                UPDATE alvos
                SET protocolo = ?, destino = ?, porta = ?
                WHERE id = ?
                """,
                (protocolo, destino, porta, alvo_id)
            )

        conexao.execute(
            """
            INSERT INTO medicoes
            (sonda_id, alvo_id, momento, estado, latencia_ms, detalhe)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sonda_id, alvo_id, momento, estado, latencia, detalhe)
        )

        # Abre um incidente quando o alvo passa a falhar.
        if estado == "falha" and estado_anterior != "falha":
            conexao.execute(
                """
                INSERT INTO incidentes (alvo_id, sonda_id, inicio)
                VALUES (?, ?, ?)
                """,
                (alvo_id, sonda_id, momento)
            )

            print(f"ALERTA: {nome} ficou fora do ar!")

        # Fecha o incidente quando o alvo volta a funcionar.
        elif estado == "ok" and estado_anterior == "falha":
            incidente = conexao.execute(
                """
                SELECT id, inicio FROM incidentes
                WHERE alvo_id = ? AND fim IS NULL
                ORDER BY id DESC LIMIT 1
                """,
                (alvo_id,)
            ).fetchone()

            if incidente:
                inicio = datetime.fromisoformat(incidente[1])
                fim = datetime.fromisoformat(momento)
                duracao = (fim - inicio).total_seconds()

                conexao.execute(
                    """
                    UPDATE incidentes
                    SET fim = ?, duracao_segundos = ?
                    WHERE id = ?
                    """,
                    (momento, duracao, incidente[0])
                )

                print(f"RECUPERADO: {nome} voltou a funcionar.")

        conexao.execute(
            """
            UPDATE alvos
            SET estado_atual = ?, ultima_medicao = ?
            WHERE id = ?
            """,
            (estado, momento, alvo_id)
        )

        conexao.commit()

    finally:
        conexao.close()


def enviar_json(arquivo, dados):
    mensagem = json.dumps(dados, ensure_ascii=False) + "\n"
    arquivo.write(mensagem.encode("utf-8"))
    arquivo.flush()


def atender_cliente(cliente, endereco):
    print(f"Nova conexão: {endereco}")

    with cliente:
        with cliente.makefile("rwb") as arquivo:

            # A primeira mensagem identifica e autentica a sonda.
            linha = arquivo.readline()

            if not linha:
                return

            try:
                identificacao = json.loads(linha.decode("utf-8"))
                sonda_id = identificacao["sonda"]
                token = identificacao["token"]

                token_correto = TOKENS_DISPOSITIVOS.get(sonda_id, "")

                if not token_correto or not secrets.compare_digest(
                    token, token_correto
                ):
                    enviar_json(arquivo, {
                        "ok": False,
                        "erro": "Sonda não autorizada."
                    })

                    print(f"Acesso negado: {endereco}")
                    return

                if identificacao.get("evento") != "identificacao":
                    raise ValueError(
                        "Primeiro evento deve ser identificacao."
                    )

                enviar_json(arquivo, {
                    "ok": True,
                    "mensagem": "Sonda autenticada."
                })

                print(f"Sonda autorizada: {sonda_id}")

            except (
                ValueError,
                KeyError,
                TypeError,
                json.JSONDecodeError
            ):
                enviar_json(arquivo, {
                    "ok": False,
                    "erro": "Identificação inválida."
                })
                return

            # Depois da identificação, recebe várias medições.
            while True:
                linha = arquivo.readline()

                if not linha:
                    break

                try:
                    dados = json.loads(linha.decode("utf-8"))

                    if dados.get("evento") != "medicao":
                        raise ValueError("Evento desconhecido.")

                    registrar_medicao(sonda_id, dados)

                    enviar_json(arquivo, {
                        "ok": True,
                        "mensagem": "Medição registrada."
                    })

                except (
                    ValueError,
                    KeyError,
                    TypeError,
                    json.JSONDecodeError,
                    sqlite3.Error
                ) as erro:

                    enviar_json(arquivo, {
                        "ok": False,
                        "erro": str(erro)
                    })


def iniciar_servidor():
    preparar_banco()

    servidor = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    servidor.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    servidor.bind((HOST, PORTA))
    servidor.listen(10)

    print("=" * 45)
    print("NETSONDA - SERVIDOR TCP")
    print(f"Escutando na porta {PORTA}")
    print("Aguardando conexões das sondas...")
    print("=" * 45)

    try:
        while True:
            cliente, endereco = servidor.accept()

            # Cada conexão recebe sua própria thread.
            thread = threading.Thread(
                target=atender_cliente,
                args=(cliente, endereco),
                daemon=True
            )

            thread.start()

    except KeyboardInterrupt:
        print("\nServidor encerrado.")

    finally:
        servidor.close()


if __name__ == "__main__":
    iniciar_servidor()
