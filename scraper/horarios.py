from datetime import datetime, timedelta

DIAS_MAP = {
"DOM": "DOMINGO", "SEG": "SEGUNDA", "TER": "TERCA", "QUA": "QUARTA",
"QUI": "QUINTA", "SEX": "SEXTA", "SAB": "SABADO", "SÁB": "SABADO",
}


def _montar_horario(rid, turma_id, dia, sala, bloco):
    inicio = bloco[0]
    fim = bloco[0] + timedelta(minutes=50 * len(bloco))  #50 min por slot
    return {
        "id": rid,
        "turma_id": turma_id,
        "dia": dia,
        "hora_inicio": inicio.strftime("%H:%M"),
        "hora_fim": fim.strftime("%H:%M"),
        "sala": sala,
    }


def extrair_horarios(soup, turma_id, id_inicial=1):
    """
    lê a <table class='horario'> da pagina devolve:
    id, turma_id, dia, hora_inicio, hora_fim, sala.
    """
    tabela = soup.find("table", class_="horario")
    if not tabela:
        return [], id_inicial

    #mapeia índice da coluna/dia da semana (a partir do thead)
    thead = tabela.find("thead")
    if not thead:
        return [], id_inicial
    cols = thead.find_all("th")
    indice_dia = {}
    for i, th in enumerate(cols[1:], start=1):
        abbr = th.find("abbr")
        texto = (abbr.get_text(strip=True) if abbr else th.get_text(strip=True)).upper()
        # Pega apenas as 3 primeiras letras limpas para evitar problemas com caracteres ocultos
        prefixo = texto.replace(".", "").replace(" ", "")[:3]
        
        # Busca pelo prefixo de 3 letras. Se não achar, usa o texto original.
        indice_dia[i] = DIAS_MAP.get(prefixo, texto)

    #coleta todas as celulas ocupadas
    tbody = tabela.find("tbody")
    if not tbody:
        return [], id_inicial

    ocupacoes = {}
    for tr in tbody.find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        hora = tds[0].get_text(strip=True)
        for i, td in enumerate(tds[1:], start=1):
            ocupado = td.find("div", class_="ocupado")
            if not ocupado:
                continue
            abbr_sala = ocupado.find("abbr")
            sala = abbr_sala.get_text(strip=True) if abbr_sala else "Sem sala"
            dia = indice_dia.get(i, f"col{i}")
            ocupacoes.setdefault((dia, sala), []).append(hora)

    #mescla horas consecutivas em blocos (cada slot = 50 min)
    registros = []
    proximo_id = id_inicial
    for (dia, sala), horas in ocupacoes.items():
        horas_dt = sorted(datetime.strptime(h, "%H:%M") for h in horas)
        bloco = [horas_dt[0]]
        for atual in horas_dt[1:]:
            if atual - bloco[-1] == timedelta(hours=1):
                bloco.append(atual)
            else:
                registros.append(_montar_horario(proximo_id, turma_id, dia, sala, bloco))
                proximo_id += 1
                bloco = [atual]
        registros.append(_montar_horario(proximo_id, turma_id, dia, sala, bloco))
        proximo_id += 1

    return registros, proximo_id