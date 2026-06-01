import os
import json
import time
import random
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from scraper.turmas import extrair_nome_turma, extrair_nome_professor, normalizar_url
from scraper.horarios import extrair_horarios

#args para rodar headless e economizar tempo
chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")
chrome_options.add_argument("--disable-gpu") #opcional, mas bom para evitar bugs antigos
prefs = {"profile.managed_default_content_settings.images": 2} #desativa completamente o carregamento de imagens para economizar banda e tempo
chrome_options.add_experimental_option("prefs", prefs)
chrome_options.add_argument("--disable-extensions") #desativa recursos pesados do chrome que nao usaremos no Scraping
chrome_options.add_argument("--blink-settings=imagesEnabled=false")

def iniciar_driver():
    navegador = webdriver.Chrome(options=chrome_options)
    navegador.maximize_window()
    return navegador, WebDriverWait(navegador, 15)


tempo_inicio = time.time()

#carrega os dados dos arquivos json anteriores
with open("data/disciplinas.json", "r", encoding="utf-8") as f:
    lista_disciplinas = json.load(f)

with open("data/disciplina_matriz.json", "r", encoding="utf-8") as f:
    lista_disciplina_matriz = json.load(f)

#mapa para descobrir o codigo da disciplina a partir do disciplina_id
mapa_id_para_codigo = {d["id"]: d["codigo"] for d in lista_disciplinas}

navegador, wait = iniciar_driver()
url_horarios = "https://sig.ufla.br/modulos/publico/horario_disciplina/horario_disciplina.php"

dados_turmas = []
dados_horarios = []
id_turma_contador = 1
id_horario_contador = 1

#cache para evita buscas repetidas no sig
disciplinas_consultadas = set()
cache_turmas_por_disciplina = {}

try:
    for idx_dm, dm in enumerate(lista_disciplina_matriz[:5], start=1):
        id_busca_disciplina = dm["disciplina_id"]
        codigo_disciplina = mapa_id_para_codigo.get(id_busca_disciplina)

        if not codigo_disciplina:
            print(f"Aviso: Código não encontrado para disciplina_id {id_busca_disciplina}")
            continue

        print("\n==================================================")
        print(f"Processando Relação Disciplina-Matriz [{idx_dm}")
        print(f"Código Disciplina: {codigo_disciplina} | ID Relação: {dm['id']}")
        print("==================================================")

        #se ja foi buscada, reaproveita o cache corrigindo a fk
        if codigo_disciplina in disciplinas_consultadas:
            print(f"   -> [Cache] {codigo_disciplina} já foi consultada no SIG. Replicando dados para esta matriz...")
            
            for oferta_cache in cache_turmas_por_disciplina[codigo_disciplina]:
                turma_id_atual = id_turma_contador
                
                #slva a turma herdando tudo do cache, alterando apenas o id relacional da vez
                dados_turmas.append({
                    "id": turma_id_atual,
                    "professor": oferta_cache["professor"],
                    "periodo_letivo": oferta_cache["periodo_letivo"],
                    "nome_turma": oferta_cache["nome_turma"],
                    "disciplina_matriz_id": dm["id"],
                })
                
                #recreia os registros de horário apontando para a nova turma gerada
                for h in oferta_cache["horarios"]:
                    dados_horarios.append({
                        "id": id_horario_contador,
                        "turma_id": turma_id_atual,
                        "dia": h["dia"],
                        "hora_inicio": h["hora_inicio"],
                        "hora_fim": h["hora_fim"],
                        "sala": h["sala"]
                    })
                    id_horario_contador += 1
                    
                id_turma_contador += 1
            continue

        #se nao foi buscada, armazena na cache
        disciplinas_consultadas.add(codigo_disciplina)
        cache_turmas_por_disciplina[codigo_disciplina] = []

        navegador.get(url_horarios)

        select_elemento = wait.until(
            EC.presence_of_element_located((By.ID, "cod_periodo_letivo"))
        )
        objeto_select = Select(select_elemento)

        opcoes_periodo = []
        for opcao in objeto_select.options:
            value = opcao.get_attribute("value")
            texto = opcao.text.strip()
            if value and texto:
                opcoes_periodo.append({"value": value, "texto": texto})

        for i, periodo in enumerate(opcoes_periodo, start=1):
            print(f" Período [{i}/{len(opcoes_periodo)}]: {periodo['texto']}...")

            navegador.get(url_horarios)

            input_codigo = wait.until(
                EC.presence_of_element_located((By.ID, "codigo_disciplina"))
            )
            input_codigo.clear()
            input_codigo.send_keys(codigo_disciplina)

            select_elemento = wait.until(
                EC.presence_of_element_located((By.ID, "cod_periodo_letivo"))
            )
            objeto_select = Select(select_elemento)
            objeto_select.select_by_value(periodo["value"])

            time.sleep(random.uniform(0.3, 0.7))

            botao_consultar = wait.until(
                EC.element_to_be_clickable((By.ID, "enviar"))
            )
            botao_consultar.click()

            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            time.sleep(random.uniform(0.5, 1.0))

            soup_busca = BeautifulSoup(navegador.page_source, "html.parser")
            texto_pagina = soup_busca.get_text(" ", strip=True)

            if "Nenhuma oferta de disciplina" in texto_pagina:
                print("   -> Nenhuma turma encontrada.")
                continue

            links_ofertas = []
            for link in soup_busca.select("a[href*='cod_oferta_disciplina'][href*='op=abrir']"):
                href = link.get("href")
                if not href:
                    continue
                classes = link.get("class") or []
                if "ajuda" in classes:
                    continue
                titulo = link.get("title") or link.get_text(" ", strip=True)
                if not titulo:
                    continue
                links_ofertas.append({
                    "url": normalizar_url(url_horarios, href),
                    "nome_turma": extrair_nome_turma(link),
                })

            if not links_ofertas:
                print("   -> Nenhum link de oferta encontrado.")
                continue

            for oferta in links_ofertas:
                url_oferta = oferta["url"]
                nome_turma = oferta["nome_turma"]

                navegador.get(url_oferta)

                try:
                    wait.until(
                        lambda driver: (
                            "Docente Principal:" in driver.page_source
                            or "Turma:" in driver.page_source
                            or "horario_oferta" in driver.page_source
                            or "class=\"horario\"" in driver.page_source
                        )
                    )
                except Exception:
                    pass

                time.sleep(random.uniform(0.5, 1.0))

                soup_detalhes = BeautifulSoup(navegador.page_source, "html.parser")
                nome_professor = extrair_nome_professor(soup_detalhes)

                turma_id_atual = id_turma_contador

                #salvando na lista final
                dados_turmas.append({
                    "id": turma_id_atual,
                    "professor": nome_professor,
                    "periodo_letivo": periodo["texto"],
                    "codigo_turma": nome_turma,
                    "disciplina_matriz_id": dm["id"],
                })

                #extrai os horarios reais
                horarios_turma, id_horario_contador = extrair_horarios(
                    soup_detalhes, turma_id_atual, id_horario_contador
                )
                dados_horarios.extend(horarios_turma)

                #salva uma copia estruturada no cache interno associada a este codigo de disciplina
                cache_turmas_por_disciplina[codigo_disciplina].append({
                    "professor": nome_professor,
                    "periodo_letivo": periodo["texto"],
                    "codigo_turma": nome_turma,
                    "horarios": horarios_turma  #guarda os objetos brutos de horário para clonagem posterior
                })

                print(
                    f"   -> Turma {nome_turma} extraída do SIG. "
                    f"Professor: {nome_professor} | "
                    f"Horários: {len(horarios_turma)}"
                )

                id_turma_contador += 1

except Exception as e:
    print(f"Ocorreu um erro durante a extração: {e}")

finally:
    navegador.quit()

#salva em json
pasta_data = "data"
if not os.path.exists(pasta_data):
    os.makedirs(pasta_data)

try:
    caminho_turma = os.path.join(pasta_data, "turma.json")
    with open(caminho_turma, "w", encoding="utf-8") as f:
        json.dump(dados_turmas, f, ensure_ascii=False, indent=4)
    print(f"\nArquivo {caminho_turma} gravado com {len(dados_turmas)} registros.")

    caminho_horario = os.path.join(pasta_data, "horario.json")
    with open(caminho_horario, "w", encoding="utf-8") as f:
        json.dump(dados_horarios, f, ensure_ascii=False, indent=4)
    print(f"Arquivo {caminho_horario} gravado com {len(dados_horarios)} registros.")

except Exception as e:
    print(f"Erro ao salvar arquivo JSON: {e}")

#calculo de tempo
tempo_fim = time.time()
tempo_total_segundos = tempo_fim - tempo_inicio

minutos = int(tempo_total_segundos // 60)
segundos = int(tempo_total_segundos % 60)

print("\n" + "="*40)
print("       RELATÓRIO DE EXECUÇÃO")
print("="*40)
print(f"Tempo total: {minutos} min e {segundos} seg")
print(f"Total de turmas salvas: {len(dados_turmas)}")
print(f"Total de registros de horários: {len(dados_horarios)}")
print("="*40 + "\n")