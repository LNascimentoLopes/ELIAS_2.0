"""
╔══════════════════════════════════════════════════════════╗
║        LABORATÓRIO HTTP – FÁBRICA DE REQUISIÇÕES         ║
║                                                          ║
║  Atividade 1 – O "Custo" da Requisição (handshake)       ║
║  Atividade 6 – Timeout de API: O Código Travado          ║
╚══════════════════════════════════════════════════════════╝

Como usar:
  python laboratorio_http.py          → roda Atividade 1 (padrão)
  python laboratorio_http.py --ativ 1 → Atividade 1 (sem timeout explícito / baseline)
  python laboratorio_http.py --ativ 6 → Atividade 6 (sem timeout – simula travamento)
  python laboratorio_http.py --ativ 6 --timeout 2.0 → Atividade 6 com timeout seguro
  python laboratorio_http.py --ativ 6 --session    → Atividade 6 com Session (keep-alive)

Dependência: pip install requests
"""

import requests
import time
import sys
import argparse

# ─── Configurações globais ────────────────────────────────────────────────────
URL               = "https://httpbin.org/post"
PAYLOAD           = {"sensor": "temp", "valor": 25}
TOTAL_REQUISICOES = 100
LARGURA           = 60


# ══════════════════════════════════════════════════════════
#  UTILITÁRIOS DE EXIBIÇÃO
# ══════════════════════════════════════════════════════════

def cabecalho(titulo):
    print("=" * LARGURA)
    print(f"  {titulo}")
    print("=" * LARGURA)
    print(f"  Endpoint : {URL}")
    print(f"  Payload  : {PAYLOAD}")
    print(f"  Total    : {TOTAL_REQUISICOES} requisições")
    print("=" * LARGURA)
    print()


def relatorio(tempos, erros, tempo_total_s, timeouts_ocorridos=0):
    latencia_media  = sum(tempos) / len(tempos)
    latencia_min    = min(tempos)
    latencia_max    = max(tempos)
    variancia       = sum((t - latencia_media) ** 2 for t in tempos) / len(tempos)
    desvio_padrao   = variancia ** 0.5
    sucessos        = len(tempos) - erros

    print()
    print("=" * LARGURA)
    print("  RESULTADOS FINAIS")
    print("=" * LARGURA)
    print(f"  Requisições enviadas  : {TOTAL_REQUISICOES}")
    print(f"  Sucesso               : {sucessos}")
    print(f"  Erros (outros)        : {erros - timeouts_ocorridos}")
    print(f"  Timeouts              : {timeouts_ocorridos}")
    print(f"  Tempo total           : {tempo_total_s:.2f} s  "
          f"({tempo_total_s * 1000:.0f} ms)")
    print(f"  Latência média        : {latencia_media:.1f} ms / requisição")
    print(f"  Latência mínima       : {latencia_min:.1f} ms")
    print(f"  Latência máxima       : {latencia_max:.1f} ms")
    print(f"  Desvio padrão         : {desvio_padrao:.1f} ms")
    print("=" * LARGURA)


def progresso(i, status, duracao_ms, tempos):
    if i % 10 == 0 or i == TOTAL_REQUISICOES:
        media = sum(tempos) / len(tempos)
        print(f"  [{i:>3}/{TOTAL_REQUISICOES}] status={str(status):<8} | "
              f"última={duracao_ms:>8.1f} ms | "
              f"média={media:>8.1f} ms")


# ══════════════════════════════════════════════════════════
#  ATIVIDADE 1 – CUSTO DO HANDSHAKE (baseline)
# ══════════════════════════════════════════════════════════

def atividade_1():
    """
    Envia 100 requisições sem Session para expor o custo
    de abrir uma nova conexão TCP+TLS a cada chamada.
    """
    cabecalho("ATIVIDADE 1 – HTTP na Fábrica: Custo da Requisição")

    tempos, erros = [], 0
    inicio_total = time.perf_counter()

    for i in range(1, TOTAL_REQUISICOES + 1):
        t0 = time.perf_counter()
        try:
            r = requests.post(URL, json=PAYLOAD, timeout=10)
            r.raise_for_status()
            status = r.status_code
        except requests.exceptions.RequestException:
            status = "ERRO"
            erros += 1

        duracao_ms = (time.perf_counter() - t0) * 1000
        tempos.append(duracao_ms)
        progresso(i, status, duracao_ms, tempos)

    relatorio(tempos, erros, time.perf_counter() - inicio_total)

    # ── Reflexão pedagógica ──────────────────────────────
    print()
    print("  ANÁLISE – Por que tanta latência?")
    print()
    print("  Cada requisição HTTP percorre:")
    print("    1. DNS lookup  (resolve o endereço do servidor)")
    print("    2. TCP Handshake  (SYN → SYN-ACK → ACK)")
    print("    3. TLS Handshake  (troca de certificados / chaves)")
    print("    4. Envio do payload JSON")
    print("    5. Aguarda resposta do servidor")
    print("    6. Fecha a conexão")
    print()
    print("  Sem Session, uma NOVA conexão TCP+TLS é aberta a")
    print("  cada chamada – multiplicando o overhead em todas as")
    print("  100 peças da fábrica.")
    print()
    print("  PRÓXIMO PASSO → rode a Atividade 6 para ver o que")
    print("  acontece quando a rede começa a perder pacotes e")
    print("  não há timeout configurado.")
    print("=" * LARGURA)


# ══════════════════════════════════════════════════════════
#  ATIVIDADE 6 – TIMEOUT: O CÓDIGO TRAVADO
# ══════════════════════════════════════════════════════════

def atividade_6(timeout_seg=None, usar_session=False):
    """
    Demonstra o impacto da perda de pacotes (Clumsy Drop 10%)
    e a importância do parâmetro timeout.

    timeout_seg=None  → sem timeout (script pode travar!)
    timeout_seg=2.0   → timeout seguro recomendado
    usar_session=True → keep-alive TCP (reduz overhead de handshake)
    """
    modo = []
    if timeout_seg is None:
        modo.append("SEM TIMEOUT ⚠️  (perigo de travamento!)")
    else:
        modo.append(f"COM TIMEOUT = {timeout_seg}s ✔️")
    if usar_session:
        modo.append("Session/keep-alive ativo")

    titulo = "ATIVIDADE 6 – Timeout de API: O Código Travado"
    cabecalho(titulo)
    print(f"  Modo: {' | '.join(modo)}")
    print()

    if timeout_seg is None:
        print("  ┌─────────────────────────────────────────────────┐")
        print("  │  ⚠️   ATENÇÃO: timeout NÃO definido!             │")
        print("  │  Se o Clumsy estiver com Drop ativo, algumas     │")
        print("  │  requisições podem demorar MUITOS segundos ou    │")
        print("  │  o script pode TRAVAR indefinidamente.           │")
        print("  │  Pressione Ctrl+C para interromper se necessário.│")
        print("  └─────────────────────────────────────────────────┘")
    else:
        print("  ┌─────────────────────────────────────────────────┐")
        print(f"  │  ✔️   Timeout configurado: {timeout_seg}s por req.         │")
        print("  │  Requisições lentas serão abortadas e contadas  │")
        print("  │  como timeout – o script NÃO vai travar.        │")
        print("  └─────────────────────────────────────────────────┘")
    print()

    tempos, erros, timeouts = [], 0, 0
    inicio_total = time.perf_counter()

    # Criamos a session uma vez fora do loop (se ativada)
    session = requests.Session() if usar_session else None

    for i in range(1, TOTAL_REQUISICOES + 1):
        t0 = time.perf_counter()
        status = None
        try:
            fn = session.post if session else requests.post
            r  = fn(URL, json=PAYLOAD, timeout=timeout_seg)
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

    relatorio(tempos, erros, time.perf_counter() - inicio_total,
              timeouts_ocorridos=timeouts)

    # ── Reflexão pedagógica ──────────────────────────────
    print()
    print("  ANÁLISE – Por que o HTTP trava com perda de pacotes?")
    print()
    print("  TCP garante entrega ordenada. Ao perder um pacote:")
    print("    1. Receptor percebe o 'gap' na sequência.")
    print("    2. Envia ACK duplicado pedindo retransmissão.")
    print("    3. Emissor aguarda o RTO (Retransmission Timeout)")
    print("       que começa em ~200 ms e DOBRA a cada falha")
    print("       (backoff exponencial: 200 ms → 400 ms → 800 ms…)")
    print("    4. Com 10% de drop, várias reqs sofrem retransmissão")
    print("       → latência média explode.")
    print()
    if timeout_seg is None:
        print("  SEM timeout, o script fica preso esperando um ACK")
        print("  que talvez nunca chegue → o ERP 'congela'.")
        print()
        print("  SOLUÇÃO: adicione timeout=2.0 na requisição:")
        print("    requests.post(URL, json=PAYLOAD, timeout=2.0)")
        print()
        print("  Rode novamente com --timeout 2.0 e compare!")
    else:
        print(f"  COM timeout={timeout_seg}s, requisições lentas são")
        print("  abortadas imediatamente → sistema continua operando.")
        print()
        print("  BOAS PRÁTICAS:")
        print("    • timeout=(connect, read): ex. timeout=(2.0, 5.0)")
        print("    • registre timeouts em log para alertas")
        print("    • implemente retry com backoff exponencial")
        print("    • use Circuit Breaker em integrações críticas")
    print("=" * LARGURA)


# ══════════════════════════════════════════════════════════
#  PONTO DE ENTRADA
# ══════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Laboratório HTTP – Atividades 1 e 6"
    )
    parser.add_argument(
        "--ativ", type=int, choices=[1, 6], default=1,
        help="Qual atividade rodar: 1 ou 6 (padrão: 1)"
    )
    parser.add_argument(
        "--timeout", type=float, default=None,
        metavar="SEG",
        help="Timeout em segundos por requisição (Atividade 6). "
             "Omita para simular o script sem timeout."
    )
    parser.add_argument(
        "--session", action="store_true",
        help="Usar requests.Session() com keep-alive (Atividade 6)"
    )
    args = parser.parse_args()

    if args.ativ == 1:
        atividade_1()
    else:
        atividade_6(timeout_seg=args.timeout, usar_session=args.session)


if __name__ == "__main__":
    main()
