# NetSonda — Monitoramento Distribuído de Serviços com BitDogLab

**Instituição:** IFRN
**Curso:** CST em Redes de Computadores
**Disciplina:** Programação para Redes
**Projeto:** NetSonda
**Data:** Dezembro de 2026

**Integrantes:**
- Nome: [RODRIGO SOUSA]
- Nome: [TALITA SOUSA]

---

## 1. Visão geral

O NetSonda é um sistema de monitoramento distribuído de serviços de rede desenvolvido com a placa BitDogLab V6.3, um servidor central em Python e um bot do Telegram.

A BitDogLab executa testes de conectividade TCP, DNS e HTTP, apresenta os resultados por meio de LEDs e envia as medições ao servidor central.

O servidor armazena os dados em SQLite, registra incidentes e disponibiliza informações por meio de uma API REST.

O administrador pode consultar o estado dos serviços e receber alertas automáticos pelo Telegram.

## 2. Arquitetura

O sistema possui os seguintes componentes:

- **BitDogLab V6.3:** realiza os testes de rede e sinaliza as falhas.
- **Servidor TCP:** recebe as medições das sondas e permite conexões simultâneas.
- **SQLite:** armazena sondas, alvos, medições e incidentes.
- **API REST:** disponibiliza os dados do monitoramento.
- **Bot Telegram:** envia alertas e permite consultas.
- **Simulador:** permite testar o sistema sem depender exclusivamente da placa física.
- **Script de relatório:** gera um arquivo CSV de disponibilidade.

A placa se comunica diretamente com o servidor TCP. O bot e os demais clientes consultam as informações pela API REST.

## 3. Estrutura do projeto

```text
NetSonda/
│
├── servidor.py
├── api.py
├── bot.py
├── bitdoglab_sim.py
├── config.py
├── relatorio_24h.py
├── README.md
├── .gitignore
│
├── firmware/
│   ├── main.py
│   └── config.py
│
├── web_teste/
│
└── netsonda.db
```

O arquivo privado `net_config.py` fica armazenado na memória da BitDogLab e não deve ser publicado.

## 4. Tecnologias utilizadas

- Python 3
- MicroPython
- Raspberry Pi Pico W
- BitDogLab V6.3
- TCP e sockets
- JSON
- SQLite
- Flask
- Requests
- python-telegram-bot
- NeoPixel

## 5. Protocolo de comunicação

A comunicação entre a BitDogLab e o servidor utiliza TCP, com mensagens JSON separadas por quebra de linha (`\n`).

### 5.1 Identificação da sonda

Na primeira mensagem, a placa informa sua identificação e seu token individual.

Exemplo ilustrativo:

```json
{
  "evento": "identificacao",
  "sonda": "lab1",
  "token": "TOKEN_PRIVADO_DA_SONDA"
}
```

O servidor verifica a identificação e a autorização antes de aceitar as medições.

### 5.2 Envio de medições

Após a autenticação, a placa envia os resultados dos testes.

Exemplo:

```json
{
  "evento": "medicao",
  "alvo": "web-local-http",
  "protocolo": "http",
  "destino": "192.168.0.4",
  "porta": 8080,
  "estado": "ok",
  "latencia_ms": 12,
  "detalhe": "HTTP 200"
}
```

Cada mensagem é enviada em uma linha JSON. O servidor processa os dados e registra as medições no banco SQLite.

## 6. Testes realizados pela BitDogLab

A placa executa três tipos de testes:

**TCP:** tenta estabelecer conexão com um endereço e uma porta, medindo a latência.

**DNS:** utiliza `socket.getaddrinfo()` para verificar a resolução de nomes.

**HTTP:** realiza uma requisição GET e verifica o código de resposta.

Os testes são repetidos em um intervalo configurável, com padrão de 30 segundos.

## 7. Sinalização física

A BitDogLab utiliza os seguintes componentes:

| Componente | Função |
|---|---|
| Matriz RGB 5×5 | Verde para serviço OK e vermelho para falha |
| LED RGB | Indica o estado geral |
| Buzzer | Emite alerta quando um alvo passa de OK para falha |
| Botão A | Silencia o alarme sonoro |

A sinalização visual permite identificar rapidamente o estado dos serviços monitorados.

## 8. Servidor central e banco SQLite

O servidor TCP recebe mensagens das sondas e permite conexões simultâneas por meio de threads.

O banco SQLite possui as tabelas destinadas a:

- `sondas`: identificação das placas.
- `alvos`: serviços monitorados.
- `medicoes`: resultados dos testes.
- `incidentes`: registro de quedas e recuperações.

Quando um serviço apresenta falha, o sistema registra a abertura do incidente. Quando volta a funcionar, registra sua recuperação.

## 9. API REST

A API foi desenvolvida utilizando Flask e disponibiliza três rotas:

| Rota | Função |
|---|---|
| `GET /api/status` | Consulta o estado atual dos serviços |
| `GET /api/incidentes` | Consulta o histórico de quedas |
| `GET /api/disponibilidade?dias=7` | Consulta a disponibilidade no período solicitado |

Os resultados são disponibilizados em formato JSON.

## 10. Bot do Telegram

O bot funciona como interface de consulta e notificação para o administrador.

Funcionalidades implementadas e testadas:

- Alertas automáticos de queda.
- Alertas automáticos de recuperação.
- `/start`: apresenta as opções disponíveis.
- `/status`: consulta o estado dos serviços.
- `/historico`: apresenta o histórico de incidentes.

O bot consulta a API REST do servidor, sem acessar diretamente a BitDogLab ou o banco SQLite.

O acesso é limitado aos usuários autorizados configurados no ambiente de execução.

## 11. Relatório de disponibilidade

O script `relatorio_24h.py` consulta a API REST e gera um arquivo CSV contendo informações sobre os serviços monitorados nas últimas 24 horas.

Arquivo gerado:

```text
relatorio_24h.csv
```

A geração manual do relatório foi testada com sucesso. O agendamento automático diário ainda deve ser configurado no ambiente de execução.

## 12. Instalação e execução no Windows

### 12.1 Criar ambiente virtual

```cmd
python -m venv .venv
```

### 12.2 Instalar dependências

```cmd
.venv\Scripts\python.exe -m pip install flask requests python-telegram-bot
```

### 12.3 Configurar variáveis de ambiente

Os tokens devem ser configurados diretamente no CMD, sem serem incluídos no código ou no repositório.

Exemplo:

```cmd
set TOKEN_LAB1=TOKEN_DA_PLACA
set TOKEN_SIMULADOR=TOKEN_DO_SIMULADOR
set TELEGRAM_TOKEN=TOKEN_DO_TELEGRAM
set TELEGRAM_USUARIOS=ID_DO_USUARIO_AUTORIZADO
```

Substituir os valores ilustrativos pelas credenciais reais, mantendo-os privados.

### 12.4 Iniciar o servidor TCP

Na pasta principal do projeto:

```cmd
.venv\Scripts\python.exe servidor.py
```

O servidor utiliza a porta TCP 9000.

### 12.5 Iniciar a API REST

Em outra janela do CMD:

```cmd
cd /d "%USERPROFILE%\Documents\NetSonda"
.venv\Scripts\python.exe api.py
```

A API fica disponível em:

```text
http://127.0.0.1:5000
```

### 12.6 Iniciar o serviço web de teste

Em outra janela:

```cmd
cd /d "%USERPROFILE%\Documents\NetSonda\web_teste"
..\.venv\Scripts\python.exe -m http.server 8080 --bind 0.0.0.0
```

**Comando corrigido para execução:**

```cmd
..\.venv\Scripts\python.exe -m http.server 8080 --bind 0.0.0.0
```

O serviço utiliza a porta 8080.

### 12.7 Executar o simulador

Em outra janela:

```cmd
cd /d "%USERPROFILE%\Documents\NetSonda"
set TOKEN_SIMULADOR=TOKEN_DO_SIMULADOR
.venv\Scripts\python.exe bitdoglab_sim.py
```

### 12.8 Executar o bot

Em outra janela:

```cmd
cd /d "%USERPROFILE%\Documents\NetSonda"
set TELEGRAM_TOKEN=TOKEN_DO_TELEGRAM
set TELEGRAM_USUARIOS=ID_DO_USUARIO_AUTORIZADO
.venv\Scripts\python.exe bot.py
```

### 12.9 Gerar relatório

Com a API REST em execução:

```cmd
cd /d "%USERPROFILE%\Documents\NetSonda"
.venv\Scripts\python.exe relatorio_24h.py
```

O arquivo CSV será criado na pasta principal.

## 13. Configuração da BitDogLab

A placa utiliza MicroPython e se conecta à rede Wi-Fi por meio do arquivo privado `net_config.py`.

As configurações incluem:

- Nome da rede Wi-Fi.
- Senha da rede Wi-Fi.
- Endereço IP do servidor TCP.
- Porta do servidor.
- Identificação da sonda.
- Token individual da placa.

O firmware é armazenado na memória da Raspberry Pi Pico W utilizando o Thonny.

## 14. Testes de validação realizados

Durante o desenvolvimento foram realizados os seguintes testes:

- Conexão da BitDogLab ao Wi-Fi.
- Comunicação entre a placa e o servidor TCP.
- Autenticação da sonda física.
- Execução dos testes TCP, DNS e HTTP.
- Registro de medições e incidentes no SQLite.
- Consulta das informações pelas rotas REST.
- Testes de queda e recuperação de serviços.
- Acionamento da matriz 5×5 e do LED RGB.
- Acionamento do buzzer.
- Silenciamento do alarme pelo botão A.
- Alertas automáticos pelo Telegram.
- Comunicação simultânea da BitDogLab física e do simulador.
- Geração manual do relatório CSV de disponibilidade.

## 15. Segurança

As senhas, tokens e chaves de autenticação devem permanecer fora do repositório Git.

Cada placa utiliza uma identificação e um token próprios.

O arquivo privado `net_config.py` não deve ser publicado, pois contém credenciais de conexão.

O arquivo `.gitignore` impede o envio de arquivos privados, temporários e do banco de dados.

## 16. Uso de ferramentas de apoio

Durante o desenvolvimento foram utilizadas ferramentas de inteligência artificial como apoio à implementação, revisão, organização e compreensão do código.

Os componentes foram testados no computador, no simulador e na BitDogLab física.

## 17. Demonstração do projeto

A apresentação deverá demonstrar:

1. O funcionamento da BitDogLab física.
2. A queda de um serviço monitorado.
3. A alteração dos LEDs e o acionamento do buzzer.
4. O recebimento do alerta no Telegram.
5. O registro do incidente na API REST.
6. A recuperação do serviço e a normalização dos indicadores.

---

**Projeto acadêmico desenvolvido para a disciplina de Programação para Redes — IFRN.**
