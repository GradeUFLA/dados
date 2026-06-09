from urllib.parse import urljoin

def extrair_nome_turma(link):
    
   #extraimos o nome da turma do proprio link
    titulo = link.get("title") or link.get_text(" ", strip=True)
    if not titulo:
        return "Desconhecida"
    partes = titulo.split("-")
    if len(partes) >= 3:
        return partes[-1].strip()
    return titulo.strip()


def extrair_nome_professor(soup):
    
    #procura o professor em qualquer <p> da pagina
    for p in soup.find_all("p"):
        texto = p.get_text(" ", strip=True)
        if "Docente Principal:" in texto:
            nome = texto.split("Docente Principal:", 1)[1].strip()
            return nome if nome else "Não informado"
    return "Não informado"


def normalizar_url(base, href):
    return urljoin(base, href)