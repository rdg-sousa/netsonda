
"""
NETSONDA - Firmware principal
BitDogLab V6.3 / Raspberry Pi Pico W

Funcoes:
- Conexao Wi-Fi
- Testes TCP, DNS e HTTP
- Envio de medicoes por TCP e JSON
- Matriz NeoPixel 5x5
- LED RGB
- Buzzer A
- Botao A para silenciar o alarme
"""

import network
import socket
import time
import json

from machine import Pin, PWM
import neopixel

import config
import net_config


# ==================================================
# 1. COMPONENTES DA BITDOGLAB V6.3
# ==================================================

matriz = neopixel.NeoPixel(Pin(7), 25)

led_r = Pin(13, Pin.OUT)
led_g = Pin(11, Pin.OUT)
led_b = Pin(12, Pin.OUT)

botao_a = Pin(5, Pin.IN, Pin.PULL_UP)

buzzer = PWM(Pin(21))
buzzer.freq(2000)
buzzer.duty_u16(0)


# ==================================================
# 2. VARIAVEIS DO SISTEMA
# ==================================================

servidor_socket = None
estados_anteriores = {}

alarme_ativo = False
alarme_silenciado = False
botao_pressionado = False

wlan = network.WLAN(network.STA_IF)


# ==================================================
# 3. CONTROLE DO LED RGB
# ==================================================

def set_rgb(vermelho, verde, azul):
    led_r.value(vermelho)
    led_g.value(verde)
    led_b.value(azul)


# ==================================================
# 4. CONTROLE DA MATRIZ 5x5
# ==================================================

def limpar_matriz():
    for i in range(25):
        matriz[i] = (0, 0, 0)

    matriz.write()


def atualizar_matriz(resultados):

    for i in range(25):

        if i < len(resultados):

            if resultados[i]["estado"] == "ok":
                matriz[i] = (0, 20, 0)
            else:
                matriz[i] = (20, 0, 0)

        else:
            matriz[i] = (0, 0, 0)

    matriz.write()


# ==================================================
# 5. BUZZER E BOTAO A
# ==================================================

def atualizar_buzzer():

    if alarme_ativo and not alarme_silenciado:
        buzzer.duty_u16(20000)
    else:
        buzzer.duty_u16(0)


def verificar_botao():

    global botao_pressionado
    global alarme_silenciado

    if botao_a.value() == 0:

        if not botao_pressionado:

            botao_pressionado = True

            if alarme_ativo:
                alarme_silenciado = True
                buzzer.duty_u16(0)

                print("Botao A pressionado: alarme silenciado.")

            time.sleep_ms(30)

    else:
        botao_pressionado = False


# ==================================================
# 6. CONEXAO WI-FI
# ==================================================

def conectar_wifi():

    wlan.active(True)

    if not wlan.isconnected():

        print("Conectando ao Wi-Fi...")

        set_rgb(0, 0, 1)

        wlan.connect(
            net_config.WIFI_SSID,
            net_config.WIFI_PASSWORD
        )

        tentativas = 0

        while not wlan.isconnected() and tentativas < 30:

            time.sleep_ms(500)
            tentativas += 1

    if wlan.isconnected():

        print("Wi-Fi conectado!")
        print("IP da BitDogLab:", wlan.ifconfig()[0])

        return True

    set_rgb(1, 0, 0)

    raise OSError("Falha na conexao Wi-Fi.")


# ==================================================
# 7. TESTE TCP
# ==================================================

def testar_tcp(host, porta):

    conexao = None
    inicio = time.ticks_ms()

    try:

        endereco = socket.getaddrinfo(host, porta)[0][-1]

        conexao = socket.socket()
        conexao.settimeout(3)

        conexao.connect(endereco)

        latencia = time.ticks_diff(
            time.ticks_ms(),
            inicio
        )

        return True, latencia, "Porta TCP acessivel"

    except Exception as erro:

        return False, -1, str(erro)

    finally:

        if conexao:
            conexao.close()


# ==================================================
# 8. TESTE DNS
# ==================================================

def testar_dns(host):

    inicio = time.ticks_ms()

    try:

        resultado = socket.getaddrinfo(host, 80)

        latencia = time.ticks_diff(
            time.ticks_ms(),
            inicio
        )

        if resultado:
            return True, latencia, "Nome resolvido"

        return False, -1, "Nome nao encontrado"

    except Exception as erro:

        return False, -1, str(erro)


# ==================================================
# 9. TESTE HTTP
# ==================================================

def testar_http(host, porta, caminho="/"):

    conexao = None
    inicio = time.ticks_ms()

    try:

        endereco = socket.getaddrinfo(host, porta)[0][-1]

        conexao = socket.socket()
        conexao.settimeout(4)

        conexao.connect(endereco)

        requisicao = (
            "GET {} HTTP/1.0\r\n"
            "Host: {}\r\n"
            "Connection: close\r\n\r\n"
        ).format(caminho, host)

        conexao.send(requisicao.encode())

        # Le a primeira linha da resposta HTTP.
        linha = b""

        while not linha.endswith(b"\n") and len(linha) < 128:

            parte = conexao.recv(1)

            if not parte:
                break

            linha += parte

        campos = linha.decode().split()

        if len(campos) < 2:
            return False, -1, "Resposta HTTP invalida"

        codigo = int(campos[1])

        latencia = time.ticks_diff(
            time.ticks_ms(),
            inicio
        )

        if 200 <= codigo < 400:

            return True, latencia, "HTTP {}".format(codigo)

        return False, latencia, "HTTP {}".format(codigo)

    except Exception as erro:

        return False, -1, str(erro)

    finally:

        if conexao:
            conexao.close()


# ==================================================
# 10. COMUNICACAO JSON COM O SERVIDOR TCP
# ==================================================

def enviar_linha(conexao, dados):

    mensagem = (
        json.dumps(dados) + "\n"
    ).encode()

    enviado = 0

    while enviado < len(mensagem):

        quantidade = conexao.send(mensagem[enviado:])

        if not quantidade:
            raise OSError("Falha ao enviar mensagem.")

        enviado += quantidade


def receber_linha(conexao):

    dados = b""

    while not dados.endswith(b"\n"):

        parte = conexao.recv(1)

        if not parte:
            raise OSError("Servidor encerrou a conexao.")

        dados += parte

        if len(dados) > 2048:
            raise OSError("Resposta muito grande.")

    return json.loads(dados.decode().strip())


def fechar_servidor():

    global servidor_socket

    if servidor_socket:

        try:
            servidor_socket.close()
        except Exception:
            pass

    servidor_socket = None


def conectar_servidor():

    conexao = socket.socket()
    conexao.settimeout(5)

    try:

        conexao.connect((
            net_config.SERVER_IP,
            net_config.SERVER_PORT
        ))

        identificacao = {
            "evento": "identificacao",
            "sonda": net_config.DEVICE_ID,
            "token": net_config.DEVICE_TOKEN
        }

        enviar_linha(conexao, identificacao)

        resposta = receber_linha(conexao)

        if not resposta.get("ok"):
            raise OSError("Sonda nao autorizada.")

        print("BitDogLab autenticada no servidor!")

        return conexao

    except Exception:

        conexao.close()
        raise


def enviar_medicao(medicao):

    global servidor_socket

    # Tenta novamente se a conexao cair.
    for tentativa in range(2):

        try:

            if servidor_socket is None:
                servidor_socket = conectar_servidor()

            enviar_linha(servidor_socket, medicao)

            resposta = receber_linha(servidor_socket)

            if not resposta.get("ok"):
                raise OSError("Servidor recusou a medicao.")

            return True

        except Exception as erro:

            print("Falha ao enviar medicao:", erro)

            fechar_servidor()

            if tentativa == 0:
                time.sleep_ms(500)

    return False


# ==================================================
# 11. EXECUCAO DOS TESTES CONFIGURADOS
# ==================================================

def executar_teste(alvo):

    nome = alvo["nome"]
    protocolo = alvo["protocolo"]
    destino = alvo["destino"]

    if protocolo == "tcp":

        ok, latencia, detalhe = testar_tcp(
            destino,
            alvo["porta"]
        )

    elif protocolo == "dns":

        ok, latencia, detalhe = testar_dns(destino)

    elif protocolo == "http":

        ok, latencia, detalhe = testar_http(
            destino,
            alvo["porta"],
            alvo.get("caminho", "/")
        )

    else:

        ok = False
        latencia = -1
        detalhe = "Protocolo desconhecido"

    return {
        "evento": "medicao",
        "alvo": nome,
        "protocolo": protocolo,
        "destino": destino,
        "porta": alvo.get("porta"),
        "estado": "ok" if ok else "falha",
        "latencia_ms": latencia,
        "detalhe": detalhe
    }


# ==================================================
# 12. ATUALIZACAO DOS ESTADOS E ALARME
# ==================================================

def atualizar_estados(resultados):

    global alarme_ativo
    global alarme_silenciado

    nova_falha = False
    todos_ok = True

    for resultado in resultados:

        nome = resultado["alvo"]
        estado = resultado["estado"]

        anterior = estados_anteriores.get(nome)

        if anterior == "ok" and estado == "falha":
            nova_falha = True

        estados_anteriores[nome] = estado

        if estado == "falha":
            todos_ok = False

    if nova_falha:

        alarme_ativo = True
        alarme_silenciado = False

        print("ALERTA: servico passou de OK para FALHA!")

    if todos_ok:

        alarme_ativo = False
        alarme_silenciado = False

    atualizar_matriz(resultados)

    if todos_ok:
        set_rgb(0, 1, 0)
    else:
        set_rgb(1, 0, 0)

    atualizar_buzzer()


# ==================================================
# 13. ESPERA VERIFICANDO O BOTAO
# ==================================================

def esperar_intervalo(segundos):

    inicio = time.ticks_ms()
    duracao = int(segundos * 1000)

    while time.ticks_diff(
        time.ticks_ms(),
        inicio
    ) < duracao:

        verificar_botao()
        atualizar_buzzer()

        time.sleep_ms(50)


# ==================================================
# 14. LOOP PRINCIPAL
# ==================================================

def main():

    global servidor_socket

    print("===================================")
    print("NETSONDA - BITDOGLAB V6.3")
    print("===================================")

    limpar_matriz()
    set_rgb(0, 0, 1)

    # Conecta ao Wi-Fi.
    while True:

        try:
            conectar_wifi()
            break

        except Exception as erro:

            print("Erro Wi-Fi:", erro)
            time.sleep(5)

    print("\nIniciando monitoramento NetSonda...")

    for alvo in config.ALVOS:

        print(
            "- {} ({})".format(
                alvo["nome"],
                alvo["protocolo"].upper()
            )
        )

    while True:

        try:

            # Verifica o Wi-Fi.
            if not wlan.isconnected():

                print("Wi-Fi desconectado.")

                fechar_servidor()
                conectar_wifi()

            print("\nNova rodada de testes")

            resultados = []

            # Testa cada alvo.
            for alvo in config.ALVOS:

                verificar_botao()

                resultado = executar_teste(alvo)

                resultados.append(resultado)

                print(
                    "[{}] {}: {} ({} ms)".format(
                        resultado["protocolo"].upper(),
                        resultado["alvo"],
                        resultado["estado"].upper(),
                        resultado["latencia_ms"]
                    )
                )

                # Envia cada medicao ao servidor.
                enviado = enviar_medicao(resultado)

                if not enviado:

                    print(
                        "Medicao nao registrada no servidor."
                    )

            # Atualiza matriz, RGB e buzzer.
            atualizar_estados(resultados)

            print(
                "LED RGB:",
                "VERDE" if all(
                    r["estado"] == "ok" for r in resultados
                ) else "VERMELHO"
            )

            print(
                "Proxima rodada em {} segundos.".format(
                    config.INTERVALO
                )
            )

            esperar_intervalo(config.INTERVALO)

        except Exception as erro:

            print("Erro no monitoramento:", erro)

            fechar_servidor()

            set_rgb(1, 0, 0)

            time.sleep(3)


# ==================================================
# 15. INICIALIZACAO
# ==================================================

try:

    main()

except KeyboardInterrupt:

    print("\nNetSonda interrompido.")

finally:

    fechar_servidor()

    buzzer.duty_u16(0)
    limpar_matriz()
    set_rgb(0, 0, 0)
