
"""
NetSonda - Simulador da BitDogLab
Simula os testes de rede, LEDs, buzzer e botão.
Comunica-se com o servidor usando TCP e JSON.
"""

import json
import os
import socket
import time
import threading

import requests

from config import ALVOS, INTERVALO


SERVIDOR = "127.0.0.1"
PORTA_SERVIDOR = 9000
SONDA_ID = "simulador"

TOKEN = os.environ.get("TOKEN_SIMULADOR", "")


ICONES = {
    "ok": "🟢",
    "falha": "🔴",
    "desconhecido": "⚫"
}


class BitDogLabSimulada:

    def __init__(self):
        self.ligada = True
        self.silenciar = False
        self.falhas_forcadas = set()
        self.estados_anteriores = {}

    def testar_alvo(self, alvo):

        nome = alvo["nome"]
        protocolo = alvo["protocolo"]
        destino = alvo["destino"]
        porta = alvo.get("porta")

        inicio = time.perf_counter()

        try:

            if nome in self.falhas_forcadas:
                raise ConnectionError("Falha simulada pelo usuário.")

            if protocolo == "tcp":

                with socket.create_connection(
                    (destino, int(porta)),
                    timeout=3
                ):
                    detalhe = f"Porta {porta} acessível"

            elif protocolo == "dns":

                socket.getaddrinfo(destino, None)
                detalhe = "Nome resolvido com sucesso"

            elif protocolo == "http":

                resposta = requests.get(
                    destino,
                    timeout=3
                )

                if resposta.status_code >= 400:
                    raise ConnectionError(
                        f"HTTP {resposta.status_code}"
                    )

                detalhe = f"HTTP {resposta.status_code}"

            else:
                raise ValueError("Protocolo desconhecido.")

            estado = "ok"

        except (OSError, requests.RequestException, ValueError) as erro:

            estado = "falha"
            detalhe = str(erro)[:150]

        latencia = round(
            (time.perf_counter() - inicio) * 1000,
            2
        )

        return {
            "evento": "medicao",
            "alvo": nome,
            "protocolo": protocolo,
            "destino": destino,
            "porta": porta,
            "estado": estado,
            "latencia_ms": latencia,
            "detalhe": detalhe
        }

    def mostrar_estado(self, medicoes):

        falhas = []

        print("\n========== RESULTADO DOS TESTES ==========")

        for medicao in medicoes:

            nome = medicao["alvo"]
            estado = medicao["estado"]
            icone = ICONES[estado]

            print(
                f"{icone} {nome}: {estado.upper()} "
                f"({medicao['latencia_ms']} ms)"
            )

            estado_anterior = self.estados_anteriores.get(nome)

            if estado == "falha":
                falhas.append(nome)

                if estado_anterior == "ok":

                    if not self.silenciar:
                        print("   BUZZER: BIP! Serviço caiu.")

            self.estados_anteriores[nome] = estado

        print("------------------------------------------")

        if falhas:
            print("LED RGB: 🔴 VERMELHO - Existe falha")
            print("Matriz 5x5: 🔴 Alvos com falha destacados")
        else:
            print("LED RGB: 🟢 VERDE - Todos os alvos OK")
            print("Matriz 5x5: 🟢 Todos os alvos funcionando")
            self.silenciar = False

        print("==========================================\n")

    def ler_comandos(self):

        print("Comandos disponíveis:")
        print("botao              - silencia o alarme")
        print("falhar NOME        - simula falha de um alvo")
        print("normal NOME        - restaura um alvo")
        print("sair               - encerra o simulador\n")

        while self.ligada:

            try:
                opcao = input().strip().lower()

                if opcao == "botao":

                    self.silenciar = True
                    print("Botão A pressionado: alarme silenciado.")

                elif opcao.startswith("falhar "):

                    nome = opcao.split(" ", 1)[1]
                    self.falhas_forcadas.add(nome)

                    print(f"Falha simulada em: {nome}")

                elif opcao.startswith("normal "):

                    nome = opcao.split(" ", 1)[1]
                    self.falhas_forcadas.discard(nome)

                    print(f"Alvo restaurado: {nome}")

                elif opcao == "sair":

                    self.ligada = False
                    print("Encerrando simulador.")
                    break

                else:

                    print("Comando não reconhecido.")

            except EOFError:
                self.ligada = False
                break


def enviar_json(arquivo, dados):

    mensagem = json.dumps(
        dados,
        ensure_ascii=False
    ) + "\n"

    arquivo.write(mensagem.encode("utf-8"))
    arquivo.flush()


def receber_json(arquivo):

    linha = arquivo.readline()

    if not linha:
        raise ConnectionError("Servidor encerrou a conexão.")

    return json.loads(linha.decode("utf-8"))


def executar_simulador():

    if not TOKEN:
        raise SystemExit(
            "Configure TOKEN_SIMULADOR antes de executar."
        )

    placa = BitDogLabSimulada()

    threading.Thread(
        target=placa.ler_comandos,
        daemon=True
    ).start()

    print("NETSONDA - BITDOGLAB SIMULADA")
    print(f"Servidor: {SERVIDOR}:{PORTA_SERVIDOR}")
    print(f"Intervalo: {INTERVALO} segundos")

    while placa.ligada:

        try:

            print("\nConectando ao servidor...")

            with socket.create_connection(
                (SERVIDOR, PORTA_SERVIDOR),
                timeout=5
            ) as conexao:

                with conexao.makefile("rwb") as arquivo:

                    enviar_json(arquivo, {
                        "evento": "identificacao",
                        "sonda": SONDA_ID,
                        "token": TOKEN
                    })

                    resposta = receber_json(arquivo)

                    if not resposta.get("ok"):
                        raise ConnectionError(
                            resposta.get("erro", "Falha na identificação.")
                        )

                    print("Simulador autenticado no servidor!")

                    while placa.ligada:

                        medicoes = []

                        for alvo in ALVOS:

                            if not placa.ligada:
                                break

                            medicao = placa.testar_alvo(alvo)

                            enviar_json(arquivo, medicao)

                            confirmacao = receber_json(arquivo)

                            if not confirmacao.get("ok"):
                                print(
                                    "Erro ao registrar medição:",
                                    confirmacao.get("erro")
                                )

                            medicoes.append(medicao)

                        placa.mostrar_estado(medicoes)

                        for segundo in range(INTERVALO):

                            if not placa.ligada:
                                break

                            time.sleep(1)

        except (
            OSError,
            ConnectionError,
            ValueError,
            requests.RequestException
        ) as erro:

            print("Falha na conexão:", erro)
            print("Tentando novamente em 5 segundos...")

            for segundo in range(5):

                if not placa.ligada:
                    break

                time.sleep(1)


if __name__ == "__main__":

    try:
        executar_simulador()

    except KeyboardInterrupt:
        print("\nSimulador encerrado.")
