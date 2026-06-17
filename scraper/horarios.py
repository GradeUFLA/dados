from datetime import datetime, timedelta

DIAS_MAP = {
    "DOM": "DOMINGO", "SEG": "SEGUNDA", "TER": "TERCA", "QUA": "QUARTA",
    "QUI": "QUINTA", "SEX": "SEXTA", "SAB": "SABADO", "SÁB": "SABADO",
}


def _montar_horario(rid, turma_id, dia, sala, bloco):
    inicio = bloco[0]
    fim = bloco[0] + timedelta(minutes=50 * len(bloco))
    return {
        "id": rid,
        "turma_id": turma_id,
        "dia": dia,
        "hora_inicio": inicio.strftime("%H:%M"),
        "hora_fim": fim.strftime("%H:%M"),
        "sala": sala,
    }


def _localizar_tabela(soup, cod_oferta=None):
    # A página pode conter:
    # - link de Ajuda com o mesmo cod_oferta
    # - várias ofertas abertas
    # - tabela "Horário Completo" no final
    # Precisamos pegar a tabela dentro do <li> da oferta correta.

    if cod_oferta is not None:
        cod_oferta = str(cod_oferta)

        predicados = [
            # oferta aberta correta
            lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h and "op=fechar" in h,

            # link do PDF fica dentro do mesmo <li> da oferta correta
            lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h and "gerar_pdf_oferta.php" in h,

            # último fallback: qualquer link da oferta, mas ignorando Ajuda depois
            lambda h: h and f"cod_oferta_disciplina={cod_oferta}" in h,
        ]

        for predicado in predicados:
            for link in soup.find_all("a", href=predicado):
                if "ajuda" in (link.get("class") or []):
                    continue

                li = link.find_parent("li")
                if not li:
                    continue

                tabela = li.find("table", class_="horario")
                if tabela:
                    return tabela

    # fallback seguro: só usa a primeira tabela se houver apenas uma.
    # Se houver várias, provavelmente tem ofertas abertas + Horário Completo,
    # então retornar a primeira causaria repetição errada.
    tabelas = soup.find_all("table", class_="horario")
    if len(tabelas) == 1:
        return tabelas[0]

    return None


def extrair_horarios(soup, turma_id, id_inicial=1, cod_oferta=None):
    tabela = _localizar_tabela(soup, cod_oferta)
    if not tabela:
        return [], id_inicial

    thead = tabela.find("thead")
    if not thead:
        return [], id_inicial
    cols = thead.find_all("th")
    indice_dia = {}
    for i, th in enumerate(cols[1:], start=1):
        abbr = th.find("abbr")
        texto = (abbr.get_text(strip=True) if abbr else th.get_text(strip=True)).upper()
        prefixo = texto.replace(".", "").replace(" ", "")[:3]
        indice_dia[i] = DIAS_MAP.get(prefixo, texto)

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

    registros = []
    proximo_id = id_inicial
    sabado_ja_adicionado = False

    for (dia, sala), horas in ocupacoes.items():
        # Sábado no SIG = ANP (atividade não presencial): sem sala/horário
        if dia == "SABADO":
            if sabado_ja_adicionado:
                continue
            registros.append({
                "id": proximo_id,
                "turma_id": turma_id,
                "dia": "ANP",
                "hora_inicio": None,
                "hora_fim": None,
                "sala": None,
            })
            proximo_id += 1
            sabado_ja_adicionado = True
            continue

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