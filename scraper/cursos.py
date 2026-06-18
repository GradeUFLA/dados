from selenium.webdriver.support.ui import Select
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

def obter_lista_cursos(navegador, wait):
    """
    localiza o dropdown de cursos na pag inicial e extrai todos os cursos disponíveis
    a função aguarda o carregamento do elemento, percorre as opções do select e 
    limpa o texto para separar o codigo do nome do curso
    """
    
    #aguarda o select de cursos estar presente no DOM
    dropdown_cursos = Select(wait.until(EC.presence_of_element_located((By.ID, "cod_oferta_curso"))))
    #list comprehension para extrair os dados de cada <option>
    return [
        {
            "id": opt.get_attribute("value"),
            #separa o nome do codigo
            "nome": opt.text.strip().split(" - ", 1)[1] if " - " in opt.text else opt.text.strip(),
            "codigo": opt.text.strip()
        }
        for opt in dropdown_cursos.options if opt.get_attribute("value")
    ]