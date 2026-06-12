from bs4 import BeautifulSoup
import re


def _extrair_codigos_requisito(td):
    if td is None:
        return []
    abbrs = td.find_all("abbr")
    if abbrs:
        codigos = [a.get_text(strip=True) for a in abbrs if a.get_text(strip=True)]
    else:
        txt = td.get_text(strip=True)
        if not txt or txt == "-":
            return []
        codigos = [t.strip() for t in txt.replace("\n", " ").split() if t.strip()]

    # DEDUP preservando ordem
    vistos = set()
    unicos = []
    for c in codigos:
        if c not in vistos:
            vistos.add(c)
            unicos.append(c)
    return unicos


def _parse_progresso(td):
    """
    Extrai o progresso mínimo necessário (pode vir em % ou em Horas puras, ex: 70).
    '-' ou vazio => 0.
    """
    if td is None:
        return 0
    # Remove espaços, símbolos de porcentagem e limpa a string
    txt = td.get_text(strip=True).replace("%", "").replace(",", ".").strip()
    if not txt or txt == "-":
        return 0
    try:
        # Converte para float primeiro caso venha algo quebrado (ex: "70.0")
        # e depois arredonda para inteiro
        return int(round(float(txt)))
    except ValueError:
        return 0


def extrair_disciplinas_da_matriz(html_content):
    """
    retorna lista de dicts:
      {
        codigo, nome, creditos, tipo,
        semestre,           # apenas para obrigatórias
        subgrupo,           # apenas para eletivas
        progresso_necessario,
        requisitos: { forte, minimo, corequisito }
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
            tipo = "OBRIGATORIA"
        elif "eletiv" in caption_txt or "subgrupo" in caption_txt:
            tipo = "ELETIVA"
        else:
            continue

        semestre_atual = None
        subgrupo_atual = None

        for child in tabela.children:
            name = getattr(child, "name", None)

            if name == "thead":
                th = child.find("th", colspan=True)
                if not th:
                    continue
                txt = th.get_text(strip=True)
                low = txt.lower()

                #cabeçalho da tabela (Código/Disciplina/...) — ignora
                if "código" in low or "disciplina" == low:
                    continue

                if tipo == "OBRIGATORIA":
                    num = "".join(c for c in low if c.isdigit())
                    if num and ("módulo" in low or "modulo" in low or "semestre" in low):
                        semestre_atual = int(num)
                else:
                    # eletiva — qualquer th colspan que não seja cabeçalho é subgrupo
                    if txt and "requisitos" not in low:
                        subgrupo_atual = txt

            elif name == "tbody":
                for tr in child.find_all("tr", recursive=False):
                    tds = tr.find_all("td", recursive=False)
                    if len(tds) < 3:
                        continue

                    codigo = tds[0].get_text(strip=True)
                    nome = tds[1].get_text(strip=True)
                    creditos_txt = tds[2].get_text(strip=True)
                    if not codigo or not nome:
                        continue

                    #IGNORA disciplinas com código RETIDO (não salva nenhuma informação)
                    if "RETIDO" in codigo.strip().upper():
                        continue
                    if "PcD" in codigo.strip().upper():
                        continue

                    try:
                        creditos = float(creditos_txt.replace(",", "."))
                    except ValueError:
                        creditos = 0

                    progresso = _parse_progresso(tds[3]) if len(tds) > 3 else 0
                    forte = _extrair_codigos_requisito(tds[4]) if len(tds) > 4 else []
                    minimo = _extrair_codigos_requisito(tds[5]) if len(tds) > 5 else []
                    coreq = _extrair_codigos_requisito(tds[6]) if len(tds) > 6 else []

                    disciplinas.append({
                        "codigo": codigo,
                        "nome": nome,
                        "creditos": creditos,
                        "tipo": tipo,
                        "semestre": semestre_atual if tipo == "OBRIGATORIA" else None,
                        "subgrupo": subgrupo_atual if tipo == "ELETIVA" else None,
                        "progresso_necessario": progresso,
                        "requisitos": {
                            "forte": forte,
                            "minimo": minimo,
                            "corequisito": coreq,
                        },
                    })

    return disciplinas
