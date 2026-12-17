
"""
NetSonda - Bot do Telegram
Envia alertas e consulta a API REST.
"""

import os
import asyncio
import logging
import requests

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)

# Configurações
TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()

USUARIOS_AUTORIZADOS = {
    int(uid)
    for uid in os.environ.get("TELEGRAM_USUARIOS", "").split(",")
    if uid.strip().isdigit()
}

API_BASE = os.environ.get(
    "NETSONDA_API",
    "http://127.0.0.1:5000"
).rstrip("/")

INTERVALO_ALERTAS = 5

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO
)

log = logging.getLogger("NetSondaBot")


# Verifica se o usuário está autorizado.
def usuario_autorizado(update: Update):
    usuario = update.effective_user

    if usuario and usuario.id in USUARIOS_AUTORIZADOS:
        return True

    if usuario:
        log.warning(
            "Acesso não autorizado: usuario_id=%s",
            usuario.id
        )

    return False


# Consulta a API REST do NetSonda.
def consultar_api(rota):

    resposta = requests.get(
        f"{API_BASE}{rota}",
        timeout=5
    )

    resposta.raise_for_status()

    return resposta.json()


# Comando /start.
async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not usuario_autorizado(update):
        return

    await update.message.reply_text(
        "Olá! Sou o bot do NetSonda.\n\n"
        "Estou pronto para monitorar sua rede.\n\n"
        "Comandos disponíveis:\n"
        "/status - Consultar serviços\n"
        "/historico - Consultar incidentes"
    )


# Comando /status.
async def status(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not usuario_autorizado(update):
        return

    try:

        dados = await asyncio.to_thread(
            consultar_api,
            "/api/status"
        )

        alvos = dados.get("alvos", [])

        if not alvos:
            await update.message.reply_text(
                "Nenhum alvo cadastrado no NetSonda."
            )
            return

        linhas = ["STATUS DO NETSONDA\n"]

        for alvo in alvos:

            nome = alvo["nome"]
            estado = alvo["estado_atual"]

            icone = "🟢" if estado == "ok" else "🔴"

            linhas.append(
                f"{icone} {nome}: {estado.upper()}"
            )

        await update.message.reply_text(
            "\n".join(linhas)
        )

    except requests.RequestException as erro:

        log.error("Falha ao consultar status: %s", erro)

        await update.message.reply_text(
            "Não consegui consultar o servidor NetSonda. "
            "Verifique se a API está ligada."
        )


# Comando /historico.
async def historico(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not usuario_autorizado(update):
        return

    try:

        dados = await asyncio.to_thread(
            consultar_api,
            "/api/incidentes"
        )

        incidentes = dados.get("incidentes", [])

        # Permite consultar somente um alvo.
        filtro = (
            context.args[0].lower()
            if context.args
            else None
        )

        if filtro:
            incidentes = [
                item for item in incidentes
                if filtro in item["alvo"].lower()
            ]

        if not incidentes:

            await update.message.reply_text(
                "Nenhum incidente encontrado."
            )
            return

        linhas = ["HISTÓRICO DE INCIDENTES\n"]

        for item in incidentes[:10]:

            fim = item["fim"] or "Ainda em andamento"

            duracao = item["duracao_segundos"]

            if duracao is None:
                duracao_texto = "Em andamento"
            else:
                duracao_texto = f"{duracao:.0f} segundos"

            linhas.append(
                f"\nAlvo: {item['alvo']}\n"
                f"Sonda: {item['sonda_id']}\n"
                f"Início: {item['inicio']}\n"
                f"Fim: {fim}\n"
                f"Duração: {duracao_texto}\n"
            )

        await update.message.reply_text(
            "\n".join(linhas)
        )

    except requests.RequestException as erro:

        log.error("Falha ao consultar histórico: %s", erro)

        await update.message.reply_text(
            "Não consegui consultar o histórico. "
            "Verifique se a API está ligada."
        )


# Monitoramento automático dos serviços.
async def monitorar_alertas(application):

    estados_anteriores = {}

    log.info("Monitoramento automático iniciado.")

    while True:

        try:

            dados = await asyncio.to_thread(
                consultar_api,
                "/api/status"
            )

            alvos = dados.get("alvos", [])

            for alvo in alvos:

                nome = alvo["nome"]
                estado_atual = alvo["estado_atual"]

                estado_anterior = estados_anteriores.get(nome)

                # Na primeira consulta, apenas registra os estados.
                if estado_anterior is None:
                    estados_anteriores[nome] = estado_atual
                    continue

                # Detecta queda.
                if (
                    estado_anterior == "ok"
                    and estado_atual == "falha"
                ):

                    mensagem = (
                        f"🔴 ALERTA DE QUEDA!\n\n"
                        f"Serviço: {nome}\n"
                        f"O serviço ficou indisponível."
                    )

                    for usuario_id in USUARIOS_AUTORIZADOS:
                        await application.bot.send_message(
                            chat_id=usuario_id,
                            text=mensagem
                        )

                    log.warning("Queda detectada: %s", nome)

                # Detecta recuperação.
                elif (
                    estado_anterior == "falha"
                    and estado_atual == "ok"
                ):

                    mensagem = (
                        f"🟢 SERVIÇO RECUPERADO!\n\n"
                        f"Serviço: {nome}\n"
                        f"O serviço voltou a funcionar."
                    )

                    for usuario_id in USUARIOS_AUTORIZADOS:
                        await application.bot.send_message(
                            chat_id=usuario_id,
                            text=mensagem
                        )

                    log.info("Serviço recuperado: %s", nome)

                estados_anteriores[nome] = estado_atual

        except requests.RequestException as erro:

            log.error(
                "Erro ao consultar API durante monitoramento: %s",
                erro
            )

        except Exception:

            log.exception("Erro inesperado no monitoramento.")

        await asyncio.sleep(INTERVALO_ALERTAS)


# Inicia a tarefa de monitoramento junto com o bot.
async def iniciar_monitoramento(application):

    application.create_task(
        monitorar_alertas(application)
    )


def main():

    if not TOKEN:
        raise SystemExit(
            "Configure a variável TELEGRAM_TOKEN."
        )

    if not USUARIOS_AUTORIZADOS:
        raise SystemExit(
            "Configure TELEGRAM_USUARIOS com o ID autorizado."
        )

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(iniciar_monitoramento)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("historico", historico))

    print("NETSONDA - BOT DO TELEGRAM")
    print("Bot em execução. Pressione Ctrl+C para encerrar.")

    app.run_polling()


if __name__ == "__main__":
    main()
