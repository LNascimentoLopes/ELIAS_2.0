"""
Atividade 1: HTTP na Fábrica – O "Custo" da Requisição
======================================================
Envia 100 requisições HTTP POST para um endpoint de teste
e mede a latência acumulada e média por requisição.
"""

import requests
import time

# ─── Configurações ───────────────────────────────────────────────────────────
URL = "https://httpbin.org/post"
PAYLOAD = {"sensor": "temp", "valor": 25}
TOTAL_REQUISICOES = 100

# ─── Coleta de resultados por requisição ─────────────────────────────────────
tempos_individuais = []
erros = 0

print("=" * 55)
print("  ATIVIDADE 1 – HTTP na Fábrica: Custo da Requisição")
print("=" * 55)
print(f"  Endpoint : {URL}")
print(f"  Payload  : {PAYLOAD}")
print(f"  Total    : {TOTAL_REQUISICOES} requisições")
print("=" * 55)
print()

# ─── Início da medição total ─────────────────────────────────────────────────
inicio_total = time.perf_counter()

for i in range(1, TOTAL_REQUISICOES + 1):
    inicio_req = time.perf_counter()

    try:
        resposta = requests.post(URL, json=PAYLOAD, timeout=10)
        resposta.raise_for_status()          # levanta exceção em caso de erro HTTP
        status = resposta.status_code
    except requests.exceptions.RequestException as e:
        status = "ERRO"
        erros += 1

    fim_req = time.perf_counter()
    duracao_ms = (fim_req - inicio_req) * 1000   # converte para milissegundos
    tempos_individuais.append(duracao_ms)

    # Exibe progresso a cada 10 requisições (ou na última)
    if i % 10 == 0 or i == TOTAL_REQUISICOES:
        media_parcial = sum(tempos_individuais) / len(tempos_individuais)
        print(f"  [{i:>3}/{TOTAL_REQUISICOES}] status={status} | "
              f"última={duracao_ms:>7.1f} ms | "
              f"média parcial={media_parcial:>7.1f} ms")

# ─── Fim da medição total ─────────────────────────────────────────────────────
fim_total = time.perf_counter()
tempo_total_s = fim_total - inicio_total

# ─── Análise dos resultados ───────────────────────────────────────────────────
latencia_media_ms  = sum(tempos_individuais) / len(tempos_individuais)
latencia_minima_ms = min(tempos_individuais)
latencia_maxima_ms = max(tempos_individuais)

# Desvio padrão simples
variancia = sum((t - latencia_media_ms) ** 2 for t in tempos_individuais) / len(tempos_individuais)
desvio_padrao_ms = variancia ** 0.5

print()
print("=" * 55)
print("  RESULTADOS FINAIS")
print("=" * 55)
print(f"  Requisições enviadas : {TOTAL_REQUISICOES}")
print(f"  Erros                : {erros}")
print(f"  Tempo total          : {tempo_total_s:.2f} s  ({tempo_total_s * 1000:.0f} ms)")
print(f"  Latência média       : {latencia_media_ms:.1f} ms / requisição")
print(f"  Latência mínima      : {latencia_minima_ms:.1f} ms")
print(f"  Latência máxima      : {latencia_maxima_ms:.1f} ms")
print(f"  Desvio padrão        : {desvio_padrao_ms:.1f} ms")
print("=" * 55)
print()


