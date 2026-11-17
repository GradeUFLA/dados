import os
import json
import time
import random
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from scraper.turmas import extrair_nome_turma, extrair_nome_professor, normalizar_url
from scraper.horarios import extrair_horarios


URL_HORARIOS = "https://sig.ufla.br/modulos/publico/horario_disciplina/horario_disciplina.php"
PASTA_DATA = "data"
MAX_WORKERS = 4         
PAUSA_REQ = 0.6          # pausa base entre requisições
CHECKPOINT_CADA = 100    # salva progresso a cada N códigos processados
TIMEOUT_HTTP = 30
MAX_RETRIES = 5
BACKOFF_INICIAL = 1.5  
BACKOFF_FATOR = 2.0

CHECKPOINT_PATH = os.path.join(PASTA_DATA, "_checkpoint_ofertas.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

def pausa():
    time.sleep(PAUSA_REQ + random.uniform(0, 0.5))

def requisicao_com_retry(sessao, metodo, url, **kwargs):
    kwargs.setdefault("timeout", TIMEOUT_HTTP)
    delay = BACKOFF_INICIAL
    for tentativa in range(1, MAX_RETRIES + 1):
        try:
            resp = sessao.request(metodo, url, **kwargs)
            resp.raise_for_status()
            return resp
        except requests.exceptions.RequestException as e:
            if tentativa == MAX_RETRIES:
                print(f"   FALHA definitiva ({metodo} {url}): {e}")
                return None
            espera = delay + random.uniform(0, 1.0)
            time.sleep(espera)
            delay *= BACKOFF_FATOR
    return None

#carregar dados e pre agrupar
with open(os.path.join(PASTA_DATA, "disciplinas.json"), "r", encoding="utf-8") as f:
    lista_disciplinas = json.load(f)

with open(os.path.join(PASTA_DATA, "disciplina_matriz.json"), "r", encoding="utf-8") as f:
    lista_disciplina_matriz = json.load(f)

mapa_id_para_codigo = {d["id"]: d["codigo"] for d in lista_disciplinas}

#código -> lista de disciplina_matriz que apontam para ele
codigo_para_dms = defaultdict(list)
for dm in lista_disciplina_matriz:
    codigo = mapa_id_para_codigo.get(dm["disciplina_id"])
    if codigo:
        codigo_para_dms[codigo].append(dm)

codigos_unicos = sorted(codigo_para_dms.keys())
print(f"Disciplinas-matriz: {len(lista_disciplina_matriz)} | Códigos únicos a consultar: {len(codigos_unicos)}")


#descobrir periodos letivos
def carregar_periodos(sessao):
    resp = requisicao_com_retry(sessao, "GET", URL_HORARIOS)
    if resp is None:
        return []
    soup = BeautifulSoup(resp.text, "html.parser")
    select = soup.find(id="cod_periodo_letivo")
    periodos = []
    if select:
        for opt in select.find_all("option"):
            value = (opt.get("value") or "").strip()
            texto = opt.get_text(strip=True)
            if value and texto:
                periodos.append({"value": value, "texto": texto})
    return periodos

#processar 1 codigo
def processar_codigo(codigo, periodos):
    sessao = requests.Session()
    sessao.headers.update(HEADERS)
    ofertas = []
    cod_ofertas_vistos = set()   # <<< dedupe global por código

    for periodo in periodos:
        resp = requisicao_com_retry(
            sessao, "POST", URL_HORARIOS,
            data={
                "codigo_disciplina": codigo,
                "cod_periodo_letivo": periodo["value"],
                "enviar": "Consultar",
            },
        )
        pausa()
        if resp is None:
            continue

        soup_busca = BeautifulSoup(resp.text, "html.parser")
        if "Nenhuma oferta de disciplina" in soup_busca.get_text(" ", strip=True):
            continue

        links = []
        vistos_nesta_pagina = set()   # <<< dedupe por página
        for link in soup_busca.select("a[href*='cod_oferta_disciplina'][href*='op=abrir']"):
            href = link.get("href")
            if not href or "ajuda" in (link.get("class") or []):
                continue
            qs = parse_qs(urlparse(href).query)
            cod_oferta = (qs.get("cod_oferta_disciplina") or [None])[0]
            if not cod_oferta:
                continue
            if cod_oferta in vistos_nesta_pagina or cod_oferta in cod_ofertas_vistos:
                continue
            vistos_nesta_pagina.add(cod_oferta)

            links.append({
                "url": normalizar_url(URL_HORARIOS, href),
                "codigo_turma": extrair_nome_turma(link),
                "cod_oferta": cod_oferta,
            })

        print(f"[{codigo}] {periodo['texto']}: {len(links)} oferta(s) única(s)")

        for oferta in links:
            r_det = requisicao_com_retry(sessao, "GET", oferta["url"])
            pausa()
            if r_det is None:
                continue
            try:
                soup_det = BeautifulSoup(r_det.text, "html.parser")
                nome_professor = extrair_nome_professor(soup_det, cod_oferta=oferta["cod_oferta"])
                registros, _ = extrair_horarios(soup_det, 0, 1, cod_oferta=oferta["cod_oferta"])
                horarios = [
                    {"dia": h["dia"], "hora_inicio": h["hora_inicio"],
                     "hora_fim": h["hora_fim"], "sala": h["sala"]}
                    for h in registros
                ]
                cod_ofertas_vistos.add(oferta["cod_oferta"])   # <<< marca como já coletada
                ofertas.append({
                    "professor": nome_professor,
                    "periodo_letivo": periodo["texto"],
                    "codigo_turma": oferta["codigo_turma"],
                    "cod_oferta": oferta["cod_oferta"],        # <<< guarde para auditoria
                    "horarios": horarios,
                })
            except Exception as e:
                print(f"   [{codigo}] erro parse oferta {oferta['codigo_turma']}: {e}")
                continue

    return codigo, ofertas

#periodos atuais do SIG (o checkpoint só vale para esta mesma lista)
sessao_init = requests.Session()
sessao_init.headers.update(HEADERS)
periodos = carregar_periodos(sessao_init)
print(f"Períodos letivos: {len(periodos)}")
if not periodos:
    raise SystemExit("ERRO: não foi possível carregar os períodos letivos do SIG.")
textos_periodos = sorted(p["texto"] for p in periodos)

#resumo via checkpoint
cache_por_codigo = {}
if os.path.exists(CHECKPOINT_PATH):
    with open(CHECKPOINT_PATH, "r", encoding="utf-8") as f:
        salvo = json.load(f)
    # Formato antigo (só o cache) ou períodos diferentes: o SIG mudou, recomeça a coleta.
    if isinstance(salvo, dict) and salvo.get("periodos") == textos_periodos:
        cache_por_codigo = salvo.get("cache", {})
        print(f"Checkpoint encontrado: {len(cache_por_codigo)} códigos já processados.")
    else:
        print("Checkpoint de outra lista de períodos: ignorado, coletando tudo de novo.")

codigos_pendentes = [c for c in codigos_unicos if c not in cache_por_codigo]

lock = threading.Lock()

def salvar_checkpoint():
    os.makedirs(PASTA_DATA, exist_ok=True)
    tmp = CHECKPOINT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"periodos": textos_periodos, "cache": cache_por_codigo}, f, ensure_ascii=False)
    os.replace(tmp, CHECKPOINT_PATH)

#execucao paralela
tempo_inicio = time.time()

processados = 0
with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
    futuros = {
        executor.submit(processar_codigo, codigo, periodos): codigo
        for codigo in codigos_pendentes
    }
    for futuro in as_completed(futuros):
        codigo = futuros[futuro]
        try:
            cod, ofertas = futuro.result()
        except Exception as e:
            print(f"Falha no código {codigo}: {e}")
            cod, ofertas = codigo, []

        with lock:
            cache_por_codigo[cod] = ofertas
            processados += 1
            print(f"[{processados}/{len(codigos_pendentes)}] {cod}: {len(ofertas)} oferta(s)")
            if processados % CHECKPOINT_CADA == 0:
                salvar_checkpoint()
                print(f"   -> checkpoint salvo ({len(cache_por_codigo)} códigos)")

#salva o checkpoint final independente da quantidade se o processo terminar
salvar_checkpoint()

#fanout + atribuicao de ids
dados_turmas = []
dados_horarios = []
id_turma = 1
id_horario = 1

for codigo, ofertas in cache_por_codigo.items():
    dms = codigo_para_dms.get(codigo, [])
    dms = codigo_para_dms.get(codigo, []) or [{"id": None}]
    print(f"[FANOUT] {codigo}: {len(ofertas)} oferta(s) × {len(dms)} matriz(es) "
          f"= {len(ofertas) * len(dms)} turma(s)")
    if not dms:
        # ainda assim grava as ofertas sem vínculo de matriz (opcional)
        dms = [{"id": None}]

    for dm in dms:  # <-- FANOUT: replica para cada disciplina_matriz
        disciplina_matriz_id = dm["id"]

        for oferta in ofertas:
            turma_id_atual = id_turma
            dados_turmas.append({
                "id": turma_id_atual,
                "professor": oferta["professor"],
                "periodo_letivo": oferta["periodo_letivo"],
                "codigo_turma": oferta["codigo_turma"],
                "disciplina_matriz_id": disciplina_matriz_id,
            })

            for h in oferta["horarios"]:
                dados_horarios.append({
                    "id": id_horario,
                    "turma_id": turma_id_atual,
                    "dia": h["dia"],
                    "hora_inicio": h["hora_inicio"],
                    "hora_fim": h["hora_fim"],
                    "sala": h["sala"],
                })
                id_horario += 1

            id_turma += 1

os.makedirs(PASTA_DATA, exist_ok=True)
with open(os.path.join(PASTA_DATA, "turma.json"), "w", encoding="utf-8") as f:
    json.dump(dados_turmas, f, ensure_ascii=False, indent=4)
with open(os.path.join(PASTA_DATA, "horario.json"), "w", encoding="utf-8") as f:
    json.dump(dados_horarios, f, ensure_ascii=False, indent=4)

tempo_total = time.time() - tempo_inicio
print(f"\nturma.json: {len(dados_turmas)} | horario.json: {len(dados_horarios)}")
print(f"Tempo: {int(tempo_total // 60)} min {int(tempo_total % 60)} seg")