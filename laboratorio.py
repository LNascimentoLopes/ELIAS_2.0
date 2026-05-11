"""
╔══════════════════════════════════════════════════════════════╗
║         LABORATÓRIO DE REDES – FÁBRICA DE MENSAGENS          ║
║                                                              ║
║  Atividade 1 – HTTP: O "Custo" da Requisição (handshake)     ║
║  Atividade 2 – MQTT: A Eficiência da Conexão Persistente     ║
║  Atividade 6 – Timeout de API: O Código Travado              ║
╚══════════════════════════════════════════════════════════════╝

Como usar:
  python laboratorio.py --ativ 1               → HTTP sem Session (baseline)
  python laboratorio.py --ativ 2               → MQTT (conexão persistente)
  python laboratorio.py --ativ 6               → HTTP sem timeout (⚠ pode travar)
  python laboratorio.py --ativ 6 --timeout 2.0 → HTTP com timeout seguro
  python laboratorio.py --ativ 6 --session     → HTTP com Session keep-alive
  python laboratorio.py --comparar             → roda Ativ. 1 e 2 e compara

Dependências:
  pip install requests paho-mqtt
"""

import argparse
import json
import time
import threading
import requests
import paho.mqtt.client as mqtt

# ─── Configurações globais ────────────────────────────────────────────────────
HTTP_URL          = "https://httpbin.org/post"
MQTT_BROKER       = "test.mosquitto.org"
MQTT_PORT         = 1883
MQTT_TOPIC        = "laboratorio/fabrica/sensor"
PAYLOAD_DICT      = {"sensor": "temp", "valor": 25}
PAYLOAD_JSON      = json.dumps(PAYLOAD_DICT)
TOTAL_MENSAGENS   = 100
LARGURA           = 62


# ══════════════════════════════════════════════════════════════
#  UTILITÁRIOS DE EXIBIÇÃO
# ══════════════════════════════════════════════════════════════

def linha(char="="):
    print(char * LARGURA)


def cabecalho(titulo, extras=None):
    linha()
    print(f"  {titulo}")
    linha()
    if extras:
        for k, v in extras.items():
            print(f"  {k:<12}: {v}")
        linha()
    print()


def progresso(i, status, duracao_ms, tempos):
    if i % 10 == 0 or i == TOTAL_MENSAGENS:
        media = sum(tempos) / len(tempos)
        print(f"  [{i:>3}/{TOTAL_MENSAGENS}] status={str(status):<8} | "
              f"última={duracao_ms:>8.2f} ms | "
              f"média={media:>8.2f} ms")


def relatorio(tempos, tempo_total_s, erros=0, timeouts=0, label=""):
    n              = len(tempos)
    media          = sum(tempos) / n
    minimo         = min(tempos)
    maximo         = max(tempos)
    variancia      = sum((t - media) ** 2 for t in tempos) / n
    desvio         = variancia ** 0.5
    sucessos       = n - erros

    print()
    linha()
    print(f"  RESULTADOS{(' – ' + label) if label else ''}")
    linha()
    print(f"  Mensagens enviadas : {TOTAL_MENSAGENS}")
    print(f"  Sucesso            : {sucessos}")
    print(f"  Erros              : {erros - timeouts}")
    print(f"  Timeouts           : {timeouts}")
    print(f"  Tempo total        : {tempo_total_s:.3f} s  "
          f"({tempo_total_s * 1000:.0f} ms)")
    print(f"  Latência média     : {media:.2f} ms / mensagem")
    print(f"  Latência mínima    : {minimo:.2f} ms")
    print(f"  Latência máxima    : {maximo:.2f} ms")
    print(f"  Desvio padrão      : {desvio:.2f} ms")
    linha()

    return {
        "total_s": tempo_total_s,
        "media_ms": media,
        "min_ms": minimo,
        "max_ms": maximo,
        "erros": erros,
    }


# ══════════════════════════════════════════════════════════════
#  ATIVIDADE 1 – HTTP: CUSTO DO HANDSHAKE (baseline)
# ══════════════════════════════════════════════════════════════

def atividade_1(silencioso=False):
    """
    Envia 100 POST HTTP sem Session.
    Cada requisição abre e fecha uma nova conexão TCP+TLS.
    Retorna dict com métricas para uso no modo --comparar.
    """
    if not silencioso:
        cabecalho(
            "ATIVIDADE 1 – HTTP: O Custo da Requisição",
            {"Endpoint": HTTP_URL, "Payload": PAYLOAD_DICT,
             "Total": f"{TOTAL_MENSAGENS} requisições"}
        )

    tempos, erros = [], 0
    inicio_total = time.perf_counter()

    for i in range(1, TOTAL_MENSAGENS + 1):
        t0 = time.perf_counter()
        try:
            r = requests.post(HTTP_URL, json=PAYLOAD_DICT, timeout=10)
            r.raise_for_status()
            status = r.status_code
        except requests.exceptions.RequestException:
            status = "ERRO"
            erros += 1

        duracao_ms = (time.perf_counter() - t0) * 1000
        tempos.append(duracao_ms)
        if not silencioso:
            progresso(i, status, duracao_ms, tempos)

    metricas = relatorio(
        tempos, time.perf_counter() - inicio_total, erros,
        label="HTTP sem Session"
    )

    if not silencioso:
        print()
        print("  ANÁLISE – Por que tanta latência?")
        print()
        print("  Cada requisição HTTP percorre:")
        print("    1. DNS lookup         (resolve o endereço)")
        print("    2. TCP Handshake      (SYN → SYN-ACK → ACK)")
        print("    3. TLS Handshake      (certificados / chaves)")
        print("    4. Envio do payload JSON")
        print("    5. Aguarda resposta do servidor")
        print("    6. Fecha a conexão")
        print()
        print("  Sem Session, uma NOVA conexão abre a cada chamada.")
        print("  São 100 handshakes completos para 100 peças!")
        print()
        print("  PRÓXIMO PASSO → rode --ativ 2 (MQTT) e compare!")
        linha()

    return metricas


# ══════════════════════════════════════════════════════════════
#  ATIVIDADE 2 – MQTT: CONEXÃO PERSISTENTE
# ══════════════════════════════════════════════════════════════

def atividade_2(silencioso=False):
    """
    Envia 100 mensagens MQTT sobre uma única conexão persistente.
    Conecta ao broker uma vez, publica dentro do loop, desconecta.
    Retorna dict com métricas para uso no modo --comparar.
    """
    if not silencioso:
        cabecalho(
            "ATIVIDADE 2 – MQTT: Conexão Persistente",
            {"Broker": f"{MQTT_BROKER}:{MQTT_PORT}",
             "Tópico": MQTT_TOPIC,
             "Payload": PAYLOAD_JSON,
             "Total": f"{TOTAL_MENSAGENS} mensagens"}
        )

    # ── Callbacks MQTT ───────────────────────────────────────
    conectado      = threading.Event()
    erros_mqtt     = []

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            conectado.set()
        else:
            erros_mqtt.append(f"Falha na conexão: código {rc}")

    def on_disconnect(client, userdata, rc):
        pass  # desconexão esperada ao final

    # ── Cria cliente e conecta UMA vez ───────────────────────
    client = mqtt.Client(
        client_id="lab_fabrica_001",
        protocol=mqtt.MQTTv311
    )
    client.on_connect    = on_connect
    client.on_disconnect = on_disconnect

    print("  Conectando ao broker MQTT... ", end="", flush=True)
    t_conn = time.perf_counter()
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    except Exception as e:
        print(f"\n  ERRO ao conectar: {e}")
        return None

    client.loop_start()                      # thread de rede em background

    if not conectado.wait(timeout=10):
        print("TIMEOUT!\n  Broker indisponível. Verifique conexão.")
        client.loop_stop()
        return None

    t_conn_ms = (time.perf_counter() - t_conn) * 1000
    print(f"OK  ({t_conn_ms:.0f} ms)")
    print()

    # ── Loop de publicação ───────────────────────────────────
    tempos, erros = [], 0
    inicio_total  = time.perf_counter()

    for i in range(1, TOTAL_MENSAGENS + 1):
        t0 = time.perf_counter()
        result = client.publish(MQTT_TOPIC, PAYLOAD_JSON, qos=0)

        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            status = "OK"
        else:
            status = f"ERR{result.rc}"
            erros += 1

        duracao_ms = (time.perf_counter() - t0) * 1000
        tempos.append(duracao_ms)
        if not silencioso:
            progresso(i, status, duracao_ms, tempos)

    # ── Encerra conexão ──────────────────────────────────────
    client.loop_stop()
    client.disconnect()

    metricas = relatorio(
        tempos, time.perf_counter() - inicio_total, erros,
        label="MQTT (QoS 0, conexão persistente)"
    )

    if not silencioso:
        print()
        print("  ANÁLISE – Por que o MQTT foi muito mais rápido?")
        print()
        print("  O MQTT abre a conexão TCP UMA única vez.")
        print("  Dentro do laço, cada publish() apenas envia")
        print("  um pequeno frame binário (cabeçalho de 2 bytes!)")
        print("  sem repetir handshake algum.")
        print()
        print("  Comparação de overhead por mensagem:")
        print()
        print("    HTTP (sem Session)")
        print("    ┌──────────────────────────────────┐")
        print("    │ DNS + TCP hs + TLS hs + JSON     │  ~100–300 ms")
        print("    └──────────────────────────────────┘")
        print()
        print("    MQTT (conexão aberta)")
        print("    ┌──────────────────────────────────┐")
        print("    │ frame PUBLISH binário            │  ~0.01–1 ms")
        print("    └──────────────────────────────────┘")
        print()
        print("  Ideal para IoT: mensagens pequenas e frequentes,")
        print("  sensores, telemetria industrial, SCADA.")
        print()
        print("  PRÓXIMO PASSO → rode --ativ 6 para ver o que")
        print("  acontece quando a rede piora e não há timeout.")
        linha()

    return metricas


# ══════════════════════════════════════════════════════════════
#  COMPARAÇÃO DIRETA – ATIV. 1 vs ATIV. 2
# ══════════════════════════════════════════════════════════════

def comparar():
    linha()
    print("  MODO COMPARAÇÃO – HTTP vs MQTT (100 mensagens cada)")
    linha()
    print()
    print("  [1/2] Rodando HTTP...")
    print()
    m_http = atividade_1(silencioso=True)
    print()
    print("  [2/2] Rodando MQTT...")
    print()
    m_mqtt = atividade_2(silencioso=True)

    if m_http is None or m_mqtt is None:
        print("  Comparação incompleta (erro em uma das atividades).")
        return

    ganho_total = m_http["total_s"] / m_mqtt["total_s"]
    ganho_media = m_http["media_ms"] / m_mqtt["media_ms"]

    print()
    linha("═")
    print("  COMPARAÇÃO FINAL – HTTP  vs  MQTT")
    linha("═")
    print(f"  {'Métrica':<26} {'HTTP':>10}   {'MQTT':>10}   {'Ganho':>8}")
    linha("-")
    print(f"  {'Tempo total (s)':<26} "
          f"{m_http['total_s']:>10.3f}   "
          f"{m_mqtt['total_s']:>10.3f}   "
          f"{ganho_total:>7.1f}x")
    print(f"  {'Latência média (ms)':<26} "
          f"{m_http['media_ms']:>10.2f}   "
          f"{m_mqtt['media_ms']:>10.2f}   "
          f"{ganho_media:>7.1f}x")
    print(f"  {'Latência mínima (ms)':<26} "
          f"{m_http['min_ms']:>10.2f}   "
          f"{m_mqtt['min_ms']:>10.2f}")
    print(f"  {'Latência máxima (ms)':<26} "
          f"{m_http['max_ms']:>10.2f}   "
          f"{m_mqtt['max_ms']:>10.2f}")
    linha("═")
    print()
    print(f"  O MQTT foi ≈ {ganho_total:.1f}x mais rápido no total.")
    print()
    print("  Por quê?")
    print("   HTTP → 100 handshakes TCP+TLS completos")
    print("   MQTT → 1 handshake TCP + 100 frames binários leves")
    print()
    print("  Isso explica a adoção massiva do MQTT em fábricas,")
    print("  sensores IoT e integrações industriais (IIoT/SCADA).")
    linha("═")


# ══════════════════════════════════════════════════════════════
#  ATIVIDADE 6 – TIMEOUT: O CÓDIGO TRAVADO
# ══════════════════════════════════════════════════════════════

def atividade_6(timeout_seg=None, usar_session=False):
    """
    Demonstra o impacto da perda de pacotes (Clumsy Drop 10%)
    e a importância de timeout nas requisições HTTP.
    """
    modo = []
    if timeout_seg is None:
        modo.append("SEM TIMEOUT ⚠️  (perigo de travamento!)")
    else:
        modo.append(f"COM TIMEOUT = {timeout_seg}s ✔️")
    if usar_session:
        modo.append("Session/keep-alive ativo")

    cabecalho(
        "ATIVIDADE 6 – Timeout de API: O Código Travado",
        {"Endpoint": HTTP_URL, "Payload": PAYLOAD_DICT,
         "Total": f"{TOTAL_MENSAGENS} requisições",
         "Modo": " | ".join(modo)}
    )

    if timeout_seg is None:
        print("  ┌──────────────────────────────────────────────────┐")
        print("  │  ⚠️   ATENÇÃO: timeout NÃO definido!              │")
        print("  │  Com Clumsy Drop ativo, algumas requisições       │")
        print("  │  podem demorar MUITOS segundos ou o script        │")
        print("  │  pode TRAVAR indefinidamente.                     │")
        print("  │  Pressione Ctrl+C para interromper se necessário. │")
        print("  └──────────────────────────────────────────────────┘")
    else:
        print("  ┌──────────────────────────────────────────────────┐")
        print(f"  │  ✔️   Timeout configurado: {timeout_seg}s por requisição.   │")
        print("  │  Requisições lentas serão abortadas → script      │")
        print("  │  continua operando sem travar.                    │")
        print("  └──────────────────────────────────────────────────┘")
    print()

    tempos, erros, timeouts = [], 0, 0
    session = requests.Session() if usar_session else None
    inicio_total = time.perf_counter()

    for i in range(1, TOTAL_MENSAGENS + 1):
        t0 = time.perf_counter()
        try:
            fn = session.post if session else requests.post
            r  = fn(HTTP_URL, json=PAYLOAD_DICT, timeout=timeout_seg)
            r.raise_for_status()
            status = r.status_code

        except requests.exceptions.Timeout:
            status = "TIMEOUT"
            erros += 1
            timeouts += 1

        except requests.exceptions.ConnectionError:
            status = "CONN_ERR"
            erros += 1

        except requests.exceptions.RequestException:
            status = "ERRO"
            erros += 1

        duracao_ms = (time.perf_counter() - t0) * 1000
        tempos.append(duracao_ms)
        progresso(i, status, duracao_ms, tempos)

    if session:
        session.close()

    relatorio(tempos, time.perf_counter() - inicio_total,
              erros, timeouts, label="HTTP – Atividade 6")

    print()
    print("  ANÁLISE – Por que o HTTP trava com perda de pacotes?")
    print()
    print("  TCP garante entrega ordenada. Ao perder um pacote:")
    print("    1. Receptor percebe o 'gap' na sequência.")
    print("    2. Envia ACK duplicado pedindo retransmissão.")
    print("    3. Emissor aguarda o RTO (Retransmission Timeout):")
    print("       ~200 ms → 400 ms → 800 ms… (backoff exponencial)")
    print("    4. Com 10% drop, várias reqs sofrem retransmissão")
    print("       → latência explode.")
    print()

    if timeout_seg is None:
        print("  SEM timeout → script fica preso aguardando ACK que")
        print("  talvez nunca chegue. O ERP 'congela'.")
        print()
        print("  SOLUÇÃO:")
        print("    requests.post(URL, json=PAYLOAD, timeout=2.0)")
        print()
        print("  Rode novamente com --timeout 2.0 e compare!")
    else:
        print(f"  COM timeout={timeout_seg}s → requisições lentas são")
        print("  abortadas; sistema continua respondendo.")
        print()
        print("  BOAS PRÁTICAS:")
        print("    • timeout=(connect, read)  ex: (2.0, 5.0)")
        print("    • registre timeouts em log para alertas")
        print("    • retry com backoff exponencial")
        print("    • Circuit Breaker em integrações críticas")
    linha()


# ══════════════════════════════════════════════════════════════
#  PONTO DE ENTRADA
# ══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Laboratório de Redes – Atividades 1, 2 e 6",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python laboratorio.py --ativ 1
  python laboratorio.py --ativ 2
  python laboratorio.py --ativ 6
  python laboratorio.py --ativ 6 --timeout 2.0
  python laboratorio.py --ativ 6 --timeout 2.0 --session
  python laboratorio.py --comparar
        """
    )
    parser.add_argument(
        "--ativ", type=int, choices=[1, 2, 6],
        help="Atividade a executar: 1, 2 ou 6"
    )
    parser.add_argument(
        "--comparar", action="store_true",
        help="Roda Atividade 1 e 2 em sequência e exibe comparação"
    )
    parser.add_argument(
        "--timeout", type=float, default=None, metavar="SEG",
        help="Timeout em segundos por requisição (Atividade 6)"
    )
    parser.add_argument(
        "--session", action="store_true",
        help="Usar requests.Session() com keep-alive (Atividade 6)"
    )
    args = parser.parse_args()

    if args.comparar:
        comparar()
    elif args.ativ == 1:
        atividade_1()
    elif args.ativ == 2:
        atividade_2()
    elif args.ativ == 6:
        atividade_6(timeout_seg=args.timeout, usar_session=args.session)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
