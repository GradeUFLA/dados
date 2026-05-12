from bs4 import BeautifulSoup

def extrair_disciplinas_da_matriz(html_content):
    """
    recebe o html da página da matriz e extrai a lista de disciplinas sem duplica-las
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

        for tbody in tabela.find_all("tbody"):
            for tr in tbody.find_all("tr", recursive=False):
                tds = tr.find_all("td", recursive=False)
                if len(tds) < 3:
                    continue
                
                codigo = tds[0].get_text(strip=True)
                nome = tds[1].get_text(strip=True)
                creditos_txt = tds[2].get_text(strip=True)

                if not codigo or not nome:
                    continue

                #tratamento numérico para créditos
                try:
                    creditos = float(creditos_txt.replace(",", "."))
                except ValueError:
                    creditos = 0

                disciplinas.append({
                    "codigo": codigo,
                    "nome": nome,
                    "creditos": creditos,
                    "tipo": tipo
                })

    return disciplinas