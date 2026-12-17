
# NetSonda - Configuracao dos alvos da BitDogLab

INTERVALO = 30

ALVOS = [
    {
        "nome": "servidor-netsonda",
        "protocolo": "tcp",
        "destino": "192.168.0.4",
        "porta": 9000
    },
    {
        "nome": "web-local-tcp",
        "protocolo": "tcp",
        "destino": "192.168.0.4",
        "porta": 8080
    },
    {
        "nome": "dns-google",
        "protocolo": "dns",
        "destino": "google.com",
        "porta": None
    },
    {
        "nome": "web-local-http",
        "protocolo": "http",
        "destino": "192.168.0.4",
        "porta": 8080,
        "caminho": "/"
    }
]
