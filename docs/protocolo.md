# Protocolo de Comunicação — NetSonda

As mensagens trocadas entre a sonda (placa ou simulador) e o servidor TCP
são objetos JSON, sempre um por linha (terminados com `\n`).

## 1. Autenticação (Sonda -> Servidor)
Enviada assim que a conexão TCP é aberta:
`{"tipo": "auth", "sonda": "lab1", "token": "segredo1"}`

## 2. Resposta da autenticação (Servidor -> Sonda)
Se o token for válido:
`{"tipo": "auth_ok", "intervalo": 30}`

Se o token for inválido (o servidor encerra a conexão):
`{"tipo": "erro", "mensagem": "Token invalido"}`

## 3. Envio de medição (Sonda -> Servidor)
Enviada após cada teste de rede:
`{"tipo": "medicao", "sonda": "lab1", "alvo": "web_lab", "tipo_teste": "http", "destino": "127.0.0.1:8080", "ok": true, "latencia_ms": 14.2, "detalhe": "HTTP 200"}`

## 4. Confirmação (Servidor -> Sonda)
`{"tipo": "ack", "status": "ok"}`