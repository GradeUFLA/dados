from urllib.parse import urljoin


def extrair_nome_turma(link):
    # extraimos o nome da turma do proprio link
    titulo = link.get("title") or link.get_text(" ", strip=True)
    if not titulo:
        return "Desconhecida"
    partes = titulo.split("-")
    if len(partes) >= 3:
        return partes[-1].strip()
    return titulo.strip()


def _localizar_li_oferta(soup, cod_oferta):
    """Localiza o <li> da oferta correta (mesma lógica de _localizar_tabela)."""
    if cod_oferta is None:
        return None
    cod_oferta = str(cod_oferta)

    predicados = [
        lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h and "op=fechar" in h,
        lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h and "gerar_pdf_oferta.php" in h,
        lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h,
    ]

    for predicado in predicados:
        for link in soup.find_all("a", href=predicado):
            if "ajuda" in (link.get("class") or []):
                continue
            li = link.find_parent("li")
            if li:
                return li
    return None


def extrair_nome_professor(soup, cod_oferta=None):
    """
    Procura 'Docente Principal:' SOMENTE dentro do <li> da oferta correta.
    Sem cod_oferta, faz fallback global (compatibilidade).
    """
    escopo = _localizar_li_oferta(soup, cod_oferta) if cod_oferta else None
    if escopo is None:
        # fallback: só funciona se houver uma única oferta na página
        escopo = soup

    for p in escopo.find_all("p"):
        texto = p.get_text(" ", strip=True)
        if "Docente Principal:" in texto:
            nome = texto.split("Docente Principal:", 1)[1].strip()
            return nome if nome else "Não informado"
    return "Não informado"


def normalizar_url(base, href):
    return urljoin(base, href)
