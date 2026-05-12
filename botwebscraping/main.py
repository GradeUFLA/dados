import os
import json
import time
import random
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

from utils.helpers import extrair_valor_por_label, extrair_creditos_totais
from scraper.cursos import obter_lista_cursos
from scraper.matrizes import selecionar_curso_e_listar_matrizes
from scraper.disciplinas import extrair_disciplinas_da_matriz

def iniciar_driver():
    navegador = webdriver.Chrome()
    navegador.maximize_window()
    return navegador, WebDriverWait(navegador, 15)

navegador, wait = iniciar_driver()
url_inicial = "https://sig.ufla.br/modulos/publico/matrizes_curriculares/index.php"

dados_cursos = []
dados_matrizes = []
disciplinas_unicas = {}

try:
    navegador.get(url_inicial)
    cursos = obter_lista_cursos(navegador, wait)
    total_cursos = len(cursos)
    print(f"=== Iniciando extração de {total_cursos} cursos ===\n")

    for i, curso in enumerate(cursos[:5], start=1): #limitado em 5 para teste, so apagar para pegar todos os cursos
        #controle de erros por curso, se um falhar, o bot pula para o prox
        try:
            print(f"[{i}/{total_cursos}] Processando: {curso['nome']} (ID: {curso['id']})...")
            
            navegador.get(url_inicial)
            matrizes = selecionar_curso_e_listar_matrizes(navegador, wait, curso["id"])

            if not matrizes:
                print(f"    ! Nenhuma matriz encontrada para este curso.")
                continue

            for matriz in matrizes:
                url_matriz = f"{url_inicial}?cod_matriz_curricular={matriz['cod_matriz']}&op=abrir"
                navegador.get(url_matriz)

                #espera a matriz abrir
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']")))
                import random

                time.sleep(random.uniform(0.5, 1.5))

                #extracao das disciplinas
                lista_discip = extrair_disciplinas_da_matriz(navegador.page_source)
                for d in lista_discip:
                    if d["codigo"] not in disciplinas_unicas:
                        disciplinas_unicas[d["codigo"]] = d

                #extracao da matriz/curso 
                soup = BeautifulSoup(navegador.page_source, "html.parser")
                link_fechar = soup.select_one(f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']")
                li_atual = link_fechar.find_parent("li") if link_fechar else None

                if li_atual:
                    f1 = li_atual.select_one("fieldset#drag_fieldset1")
                    f2 = li_atual.select_one("fieldset#drag_fieldset2")

                    codigo_curso_real = extrair_valor_por_label(f1, "Código")
                    num_semestres = extrair_valor_por_label(f1, "Quantidade de Períodos")
                    creditos = extrair_creditos_totais(f2)

                    dados_cursos.append({
                        "id": curso["id"],
                        "nome": curso["nome"],
                        "codigo": codigo_curso_real,
                        "creditos_totais": creditos,
                        "num_semestres": num_semestres,
                    })

                    dados_matrizes.append({
                        "codigo": matriz["codigo_matriz"],
                        "ano": matriz["codigo_matriz"][:4] if matriz["codigo_matriz"] else None,
                        "id_curso": curso["id"]
                    })
            
            print(f"    ✓ Sucesso!")

        except Exception as e:
            print(f"    X Erro ao processar curso {curso['nome']}: {str(e)[:100]}...")
            continue

finally:
    navegador.quit()

#salvar em json
print("\n=== Finalizando e salvando arquivos ===")
pasta_data = "data"
if not os.path.exists(pasta_data): os.makedirs(pasta_data)

try:
    with open(os.path.join(pasta_data, "curso.json"), "w", encoding="utf-8") as f:
        json.dump(dados_cursos, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "matriz_curricular.json"), "w", encoding="utf-8") as f:
        json.dump(dados_matrizes, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "disciplinas.json"), "w", encoding="utf-8") as f:
        json.dump(list(disciplinas_unicas.values()), f, ensure_ascii=False, indent=4)

    print(f"Deu certo!")
except Exception as e:
    print(f"Erro ao salvar arquivos JSON: {e}")