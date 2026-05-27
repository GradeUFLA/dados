import os
import json
import time
import random
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

from utils.helpers import extrair_valor_por_label, extrair_creditos_totais, converter_horas_para_creditos
from scraper.cursos import obter_lista_cursos
from scraper.matrizes import selecionar_curso_e_listar_matrizes
from scraper.disciplinas import extrair_disciplinas_da_matriz

def iniciar_driver():
    navegador = webdriver.Chrome()
    navegador.maximize_window()
    return navegador, WebDriverWait(navegador, 15)

navegador, wait = iniciar_driver()
url_inicial = "https://sig.ufla.br/modulos/publico/matrizes_curriculares/index.php"
tempo_inicio = time.time()

dados_cursos = []
dados_matrizes = []
disciplinas_unicas = {}
dados_relacoes = []
dados_pre_requisitos = []

id_matriz_curricular_contador = 1
id_disciplina_contador = 1
id_relacao_contador = 1
id_pre_requisito_contador = 1


try:
    navegador.get(url_inicial)
    cursos = obter_lista_cursos(navegador, wait)
    total_cursos = len(cursos)
    print(f"Iniciando extração de {total_cursos} cursos \n")

    for i, curso in enumerate(cursos[:5], start=1): #limitado em 5 para teste, so apagar para pegar todos os cursos
        #controle de erros por curso, se um falhar, o bot pula para o prox
        try:
            print(f"[{i}/{total_cursos}] Processando: {curso['nome']} (ID: {curso['id']})...")
            
            navegador.get(url_inicial)
            matrizes = selecionar_curso_e_listar_matrizes(navegador, wait, curso["id"])

            if not matrizes:
                print(f"! Nenhuma matriz encontrada para este curso.")
                continue

            for matriz in matrizes:
                url_matriz = f"{url_inicial}?cod_matriz_curricular={matriz['cod_matriz']}&op=abrir"
                navegador.get(url_matriz)

                #espera a matriz abrir
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']")))
                
                time.sleep(random.uniform(0.5, 1.5))

                #id matriz
                matriz_id = id_matriz_curricular_contador

                #geracao da disciplina_matriz
                lista_discip = extrair_disciplinas_da_matriz(navegador.page_source)

                # 1ª passada: cria/atualiza disciplinas e relações disciplina_matriz desta matriz
                relacao_por_codigo = {}  # codigo_disciplina -> id da linha disciplina_matriz
                buffer_requisitos = []   # guarda requisitos brutos p/ resolver na 2ª passada

                for d in lista_discip:
                    if d["codigo"] not in disciplinas_unicas:
                        # salva sem o campo "requisitos" e sem "semestre" (são por matriz)
                        disciplinas_unicas[d["codigo"]] = {
                            "id": id_disciplina_contador,
                            "codigo": d["codigo"],
                            "nome": d["nome"],
                            "creditos": d["creditos"],
                            "tipo": d["tipo"],
                        }
                        id_disciplina_contador += 1

                    id_disciplina_vinculada = disciplinas_unicas[d["codigo"]]["id"]

                    dados_relacoes.append({
                        "id": id_relacao_contador,
                        "disciplina_id": id_disciplina_vinculada,
                        "matriz_id": matriz_id,
                        "progresso_necessario": d.get("progresso_necessario"),
                        "semestre_sugerido": d.get("semestre"),
                        "subgrupo": d.get("subgrupo"),
                    })
                    relacao_por_codigo[d["codigo"]] = id_relacao_contador
                    buffer_requisitos.append((id_relacao_contador, d["requisitos"]))
                    id_relacao_contador += 1

                #dicionario para converter o tipo na inicial 
                traducao_tipo = {
                    "forte": "F",
                    "minimo": "M",
                    "corequisito": "C"
                    }

                # 2ª passada: resolver os codigos de requisito para ids de disciplina_matriz
                for id_rel, reqs in buffer_requisitos:
                    for tipo_req, codigos in reqs.items():
                        for cod_req in codigos:
                            id_rel_req = relacao_por_codigo.get(cod_req)
                            if id_rel_req is None:
                                continue
                            #recupera as iniciais
                            #se por acaso vier algo diferente, usa a própria string como fallback
                            tipo_abreviado = traducao_tipo.get(tipo_req, tipo_req)
                                    
                            dados_pre_requisitos.append({
                                "id": id_pre_requisito_contador,
                                "matriz_disciplina_id": id_rel,
                                "requisito_matriz_disciplina_id": id_rel_req,
                                "tipo": tipo_abreviado,
                                })
                            id_pre_requisito_contador += 1

                #extracao matriz/curso
                soup = BeautifulSoup(navegador.page_source, "html.parser")
                link_fechar = soup.select_one(f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']")
                li_atual = link_fechar.find_parent("li") if link_fechar else None

                if li_atual:
                    f1 = li_atual.select_one("fieldset#drag_fieldset1")
                    f2 = li_atual.select_one("fieldset#drag_fieldset2")

                    codigo_curso_real = extrair_valor_por_label(f1, "Código")
                    num_semestres = extrair_valor_por_label(f1, "Quantidade de Períodos")
                    creditos = converter_horas_para_creditos(extrair_creditos_totais(f2))

                    dados_cursos.append({
                        "id": curso["id"],
                        "nome": curso["nome"],
                        "codigo": codigo_curso_real,
                        "creditos_totais": creditos,
                        "num_semestres": num_semestres,
                    })

                #adiciona a matriz mesmo que o bloco acima falhe, garantindo consistência
                dados_matrizes.append({
                    "id": matriz_id,
                    "codigo": matriz["codigo_matriz"],
                    "ano": matriz["codigo_matriz"][:4] if matriz["codigo_matriz"] else None,
                    "curso_id": curso["id"]
                })
                
                id_matriz_curricular_contador += 1
            
            print(f"    ✓ Sucesso!")

        except Exception as e:
            print(f"    X Erro ao processar curso {curso['nome']}: {str(e)[:100]}...")
            continue

finally:
    navegador.quit()

#salvar em json
pasta_data = "data"
if not os.path.exists(pasta_data): os.makedirs(pasta_data)

try:
    with open(os.path.join(pasta_data, "curso.json"), "w", encoding="utf-8") as f:
        json.dump(dados_cursos, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "matriz_curricular.json"), "w", encoding="utf-8") as f:
        json.dump(dados_matrizes, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "disciplinas.json"), "w", encoding="utf-8") as f:
        json.dump(list(disciplinas_unicas.values()), f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "disciplina_matriz.json"), "w", encoding="utf-8") as f:
        json.dump(dados_relacoes, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "pre_requisito.json"), "w", encoding="utf-8") as f:
        json.dump(dados_pre_requisitos, f, ensure_ascii=False, indent=4)

    with open(os.path.join(pasta_data, "pre_requisito.json"), "w", encoding="utf-8") as f:
        json.dump(dados_pre_requisitos, f, ensure_ascii=False, indent=4)

    print(f"Deu certo! Arquivos salvos.")
    
    #calculo de tempo de execução do bot
    tempo_fim = time.time()
    tempo_total_segundos = tempo_fim - tempo_inicio
    
    #converte segundos totais para min e seg
    minutos = int(tempo_total_segundos // 60)
    segundos = int(tempo_total_segundos % 60)
    
    print("\n" + "="*40)
    print("       RELATÓRIO DE EXECUÇÃO")
    print("="*40)
    print(f"Tempo total: {minutos} min e {segundos} seg")
    print(f"Cursos processados com sucesso: {len(dados_cursos)}")
    print(f"Total de disciplinas únicas: {len(disciplinas_unicas)}")
    print("="*40 + "\n")

except Exception as e:
    print(f"Erro ao salvar arquivos JSON: {e}")