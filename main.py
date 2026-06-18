import os
import json
import time
import random
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from utils.helpers import extrair_valor_por_label, extrair_creditos_totais, converter_horas_para_creditos, formatar_codigo_matriz
from scraper.cursos import obter_lista_cursos
from scraper.matrizes import selecionar_curso_e_listar_matrizes
from scraper.disciplinas import extrair_disciplinas_da_matriz

# args para rodar headless
chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")
chrome_options.add_argument("--disable-gpu")
prefs = {"profile.managed_default_content_settings.images": 2}
chrome_options.add_experimental_option("prefs", prefs)
chrome_options.add_argument("--disable-extensions")
chrome_options.add_argument("--blink-settings=imagesEnabled=false")


def iniciar_driver():
    navegador = webdriver.Chrome(options=chrome_options)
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
pre_req_vistos_global = set()  # DEDUP global de (id_rel, id_rel_req, tipo)

id_curso_contador = 1
id_matriz_curricular_contador = 1
id_disciplina_contador = 1
id_relacao_contador = 1
id_pre_requisito_contador = 1

CURSO_TESTE = "SISTEMAS DE INFORMAÇÃO"

try:
    navegador.delete_all_cookies()
    navegador.get(url_inicial)
    cursos = obter_lista_cursos(navegador, wait)
    total_cursos = len(cursos)
    print(f"Iniciando extração de cursos \n")

    for i, curso in enumerate(cursos, start=1):

        #if "G014" not in str(curso["codigo"]).upper(): #apagar
        #    continue

        navegador.delete_all_cookies()
        navegador.get(url_inicial)
        try:
            print(f"Processando: {curso['nome']} (ID SIG: {curso['id']})...")
            navegador.get(url_inicial)
            matrizes = selecionar_curso_e_listar_matrizes(navegador, wait, curso["id"])

            if not matrizes:
                print(f"! Nenhuma matriz encontrada para este curso.")
                continue

            #cria o registro do curso UMA vez (sem creditos_totais/num_semestres)
            curso_id_atual = id_curso_contador
            id_curso_contador += 1
            codigo_curso_real = None  #será preenchido na 1ª matriz processada
            registro_curso = {
                "id": curso_id_atual,
                "id_sig": curso["id"],
                "nome": curso["nome"],
                "codigo": None,
            }
            dados_cursos.append(registro_curso)

            for matriz in matrizes:
                url_matriz = f"{url_inicial}?cod_matriz_curricular={matriz['cod_matriz']}&op=abrir"
                navegador.get(url_matriz)

                wait.until(EC.presence_of_element_located(
                    (By.CSS_SELECTOR, f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']")
                ))
                time.sleep(random.uniform(0.5, 1.5))

                matriz_id = id_matriz_curricular_contador

                #ISOLA somente o <li> da matriz que acabou de abrir.
                #O SIG mantém matrizes anteriores abertas na mesma página, então NÃO
                #podemos ler a página inteira: precisamos extrair só o bloco desta matriz.
                soup = BeautifulSoup(navegador.page_source, "html.parser")
                link_fechar = soup.select_one(
                    f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=fechar']"
                )
                li_atual = link_fechar.find_parent("li") if link_fechar else None

                if li_atual is None:
                    print(f"    ! Não foi possível isolar a matriz {matriz['codigo_matriz']}. Pulando.")
                    continue

                #geracao da disciplina_matriz — extrai SOMENTE o HTML desta matriz
                lista_discip = extrair_disciplinas_da_matriz(str(li_atual))

                #1ª passada: cria/atualiza disciplinas e relações disciplina_matriz desta matriz
                relacao_por_codigo = {}
                requisitos_por_id_rel = {}  # id_rel -> requisitos (já dedupado por id_rel)

                for d in lista_discip:
                    #disciplinas.json é GLOBAL: guarda apenas dados que não mudam por matriz.
                    #O "tipo" (obrigatória/eletiva) varia por matriz, então NÃO fica aqui.
                    if d["codigo"] not in disciplinas_unicas:
                        disciplinas_unicas[d["codigo"]] = {
                            "id": id_disciplina_contador,
                            "codigo": d["codigo"],
                            "nome": d["nome"],
                            "creditos": d["creditos"],
                        }
                        id_disciplina_contador += 1

                    # disciplina já vinculada nesta matriz: pula (não cria nova relação nem reprocessa requisitos)
                    if d["codigo"] in relacao_por_codigo:
                        continue

                    id_disciplina_vinculada = disciplinas_unicas[d["codigo"]]["id"]

                    dados_relacoes.append({
                        "id": id_relacao_contador,
                        "disciplina_id": id_disciplina_vinculada,
                        "matriz_id": matriz_id,
                        "tipo": d["tipo"],  # tipo correto por matriz (obrigatória/eletiva)
                        "progresso_necessario": d.get("progresso_necessario"),
                        "semestre_sugerido": d.get("semestre"),
                        "subgrupo": d.get("subgrupo"),
                    })
                    relacao_por_codigo[d["codigo"]] = id_relacao_contador
                    requisitos_por_id_rel[id_relacao_contador] = d["requisitos"]
                    id_relacao_contador += 1

                traducao_tipo = {"forte": "F", "minimo": "M", "corequisito": "C"}

                #2ª passada: resolve códigos de requisito (sem duplicatas)
                for id_rel, reqs in requisitos_por_id_rel.items():
                    for tipo_req, codigos in reqs.items():
                        tipo_abreviado = traducao_tipo.get(tipo_req, tipo_req)
                        for cod_req in codigos:
                            id_rel_req = relacao_por_codigo.get(cod_req)
                            if id_rel_req is None:
                                continue
                            if id_rel_req == id_rel:
                                continue  # auto-referência

                            chave = (id_rel, id_rel_req, tipo_abreviado)
                            if chave in pre_req_vistos_global:
                                continue
                            pre_req_vistos_global.add(chave)

                            dados_pre_requisitos.append({
                                "id": id_pre_requisito_contador,
                                "matriz_disciplina_id": id_rel,
                                "requisito_matriz_disciplina_id": id_rel_req,
                                "tipo_requisito": tipo_abreviado,
                            })
                            id_pre_requisito_contador += 1

                #extracao matriz/curso — reaproveita o li_atual já isolado
                creditos = None
                num_semestres = None
                f1 = li_atual.select_one("fieldset#drag_fieldset1")
                f2 = li_atual.select_one("fieldset#drag_fieldset2")

                codigo_extraido = extrair_valor_por_label(f1, "Código")
                num_semestres = extrair_valor_por_label(f1, "Quantidade de Períodos")
                creditos = converter_horas_para_creditos(extrair_creditos_totais(f2))

                #preenche o código do curso apenas na primeira matriz
                if registro_curso["codigo"] is None and codigo_extraido:
                    registro_curso["codigo"] = codigo_extraido

                dados_matrizes.append({
                    "id": matriz_id,
                    "codigo": formatar_codigo_matriz(matriz["codigo_matriz"]),  # ex: "2023/02"
                    "ano": str(matriz["codigo_matriz"])[:4] if matriz["codigo_matriz"] else None,
                    "curso_id": curso_id_atual,
                    "creditos_totais": creditos,
                    "num_semestres": num_semestres,
                })

                id_matriz_curricular_contador += 1

                #FECHA a matriz que acabou de processar, para não acumular conteúdo
                #na página quando a próxima matriz for aberta.
                try:
                    navegador.get(
                        f"{url_inicial}?cod_matriz_curricular={matriz['cod_matriz']}&op=fechar"
                    )
                    wait.until(EC.presence_of_element_located(
                        (By.CSS_SELECTOR, f"a[href*='cod_matriz_curricular={matriz['cod_matriz']}'][href*='op=abrir']")
                    ))
                except Exception:
                    pass

                print(f"    ✓ Sucesso!")

        except Exception as e:
            print(f"    X Erro ao processar curso {curso['nome']}: {str(e)[:100]}...")
            continue

finally:
    navegador.quit()

#salvar em json
pasta_data = "data"
if not os.path.exists(pasta_data):
    os.makedirs(pasta_data)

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

    print(f"Deu certo! Arquivos salvos.")

    tempo_fim = time.time()
    tempo_total_segundos = tempo_fim - tempo_inicio
    minutos = int(tempo_total_segundos // 60)
    segundos = int(tempo_total_segundos % 60)
    print("\n" + "=" * 40)
    print("       RELATÓRIO DE EXECUÇÃO")
    print("=" * 40)
    print(f"Tempo total: {minutos} min e {segundos} seg")
    print(f"Cursos processados com sucesso: {len(dados_cursos)}")
    print(f"Total de disciplinas únicas: {len(disciplinas_unicas)}")
    print("=" * 40 + "\n")

except Exception as e:
    print(f"Erro ao salvar arquivos JSON: {e}")
