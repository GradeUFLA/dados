from bs4 import BeautifulSoup


def _extrair_codigos_requisito(td):
    """
    Cada célula de requisito (F, M ou C) pode conter vários códigos de
    disciplina dentro de <abbr>, separados por <br>. Pode também conter
    apenas '-' quando não há requisito.
    Retorna uma lista de códigos (strings), possivelmente vazia.
    """
    if td is None:
        return []
    abbrs = td.find_all("abbr")
    if abbrs:
        return [a.get_text(strip=True) for a in abbrs if a.get_text(strip=True)]
    # fallback: texto puro tipo "GAC101" sem <abbr>
    txt = td.get_text(strip=True)
    if not txt or txt == "-":
        return []
    # se vier algo como "GAC101 GAC102" separado por espaço/br
    return [t.strip() for t in txt.replace("\n", " ").split() if t.strip()]


def extrair_disciplinas_da_matriz(html_content):
    """
    Extrai as disciplinas da matriz, com seus requisitos e o módulo (semestre).
    Retorna lista de dicts:
        {
          codigo, nome, creditos, tipo, semestre,
          requisitos: { "forte": [...], "minimo": [...], "corequisito": [...] }
        }
    """
    soup = BeautifulSoup(html_content, "html.parser")
    disciplinas = []

    for tabela in soup.select("table.tabela"):
        caption = tabela.find("caption")
        if not caption:
            continue

        caption_txt = caption.get_text(strip=True).lower()
        if "obrigat" in caption_txt:
            tipo = "obrigatoria"
        elif "eletiv" in caption_txt:
            tipo = "eletiva"
        else:
            continue

        # percorre filhos diretos da tabela mantendo o "módulo" corrente.
        # módulos vêm em <thead> com um <th colspan="8"> tipo "1º módulo".
        semestre_atual = None
        for child in tabela.children:
            if getattr(child, "name", None) == "thead":
                th = child.find("th", colspan=True)
                if th:
                    txt = th.get_text(strip=True).lower()
                    num = "".join(c for c in txt if c.isdigit())
                    if num:
                        semestre_atual = int(num)
            elif getattr(child, "name", None) == "tbody":
                for tr in child.find_all("tr", recursive=False):
                    tds = tr.find_all("td", recursive=False)
                    if len(tds) < 3:
                        continue

                    codigo = tds[0].get_text(strip=True)
                    nome = tds[1].get_text(strip=True)
                    creditos_txt = tds[2].get_text(strip=True)
                    if not codigo or not nome:
                        continue

                    try:
                        creditos = float(creditos_txt.replace(",", "."))
                    except ValueError:
                        creditos = 0

                    # colunas F, M, C aparecem nas posições 4, 5, 6
                    # (0=Código, 1=Disciplina, 2=Cr., 3=% mín., 4=F, 5=M, 6=C, 7=Ementa)
                    forte = _extrair_codigos_requisito(tds[4]) if len(tds) > 4 else []
                    minimo = _extrair_codigos_requisito(tds[5]) if len(tds) > 5 else []
                    coreq = _extrair_codigos_requisito(tds[6]) if len(tds) > 6 else []

                    disciplinas.append({
                        "codigo": codigo,
                        "nome": nome,
                        "creditos": creditos,
                        "tipo": tipo,
                        "semestre": semestre_atual,
                        "requisitos": {
                            "forte": forte,
                            "minimo": minimo,
                            "corequisito": coreq,
                        },
                    })

    return disciplinas
