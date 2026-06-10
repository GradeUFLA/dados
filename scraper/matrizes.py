from bs4 import BeautifulSoup
from selenium.webdriver.support.ui import Select
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

def selecionar_curso_e_listar_matrizes(navegador, wait, cod_curso):
    """
    realiza a transição da tela inicial para a listagem de matrizes de um curso especifico
    seleciona o curso no dropdown, submete o formulário e extrai os metadados das 
    matrizes disponíveis (como ID e código da matriz) a partir dos links de abertura
    """

    #seleciona o curso no dropdown e clica no bota de consultar
    select_curso = Select(wait.until(EC.presence_of_element_located((By.ID, "cod_oferta_curso"))))
    select_curso.select_by_value(cod_curso)
    navegador.find_element(By.ID, "enviar").click()

    #aguarda ate que pelo menos um link de "abrir matriz" apareça na tela
    wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "a[href*='cod_matriz_curricular'][href*='op=abrir']")) > 0)
    
    soup_lista = BeautifulSoup(navegador.page_source, "html.parser")

    #filtra apenas os links que contém 'op=abrir', ignorando links de geração de PDF (op=gerar_pdf)
    links = soup_lista.select("a[href*='cod_matriz_curricular'][href*='op=abrir']")
    
    matrizes = []
    for link in links:
        href = link.get("href", "")
        codigo_matriz = link.get("title", "").strip()
        
        #filtra apenas matrizes de 2010 pra frente
        if len(codigo_matriz) >= 4:
            try:
                ano = int(codigo_matriz[:4])
                if ano < 2010:
                    continue
            except ValueError:
                pass  #se não for número, inclui mesmo assim
        
        matrizes.append({
            "cod_matriz": href.split("cod_matriz_curricular=")[1].split("&")[0],
            "nome_matriz": link.get_text(" ", strip=True),
            "codigo_matriz": codigo_matriz,
        })

    return matrizes