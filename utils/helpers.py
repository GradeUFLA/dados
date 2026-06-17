def extrair_valor_por_label(fieldset, label):
    """
    busca um valor textual dentro de um elemento fieldset baseado no texto de um label (dentro de um <strong>).
    
    ex esperado no html: <p><strong>Código:</strong> G001</p>
    se label="Código", a função retorna "G001".
    """
    if not fieldset:
        return None
    for p in fieldset.find_all("p"):
        strong = p.find("strong")
        if not strong:
            continue
        #lremove : e espacos
        texto_label = strong.get_text(" ", strip=True).replace(":", "").strip()
        if texto_label == label:
            texto_total = p.get_text(" ", strip=True)
            #remove o texto do label do paragrafo total para sobrar apenas o valor
            texto_total = texto_total.replace(strong.get_text(" ", strip=True), "", 1)
            return texto_total.strip()
    return None

def extrair_creditos_totais(fieldset2):
    """
    soma os valores da terceira coluna (C.H.A) de uma tabela de creditos
    converte o formato brasileiro (1.234,56) para o formato float do python
    """
    if not fieldset2:
        return 0.0
    tabela_tipo = fieldset2.select_one("table.tabela")
    if not tabela_tipo:
        return 0.0
    total = 0.0
    for linha in tabela_tipo.select("tbody tr"):
        colunas = linha.find_all("td")
        #garante que a linha tem colunas suficientes, custuma ser a 3ª coluna
        if len(colunas) >= 3:
            cha = colunas[2].get_text(strip=True).replace(".", "").replace(",", ".")
            try:
                total += float(cha)
            except ValueError:
                pass
    return total

def converter_horas_para_creditos(carga_horaria):
    """
    Converte a carga horária bruta de uma disciplina em número de créditos.
    
    Args:
        carga_horaria (float/int): A carga horária total da disciplina (ex: 72).
        horas_por_credito (float): Fator de conversão da instituição (Padrão: 18h).
        
    Returns:
        float: O número de créditos correspondente arredondado para 2 casas decimais.
    """
    if not carga_horaria:
        return 0.0
    
    creditos = float(carga_horaria) / 15
    return round(creditos, 2)

def formatar_codigo_matriz(cod):
    if not cod:
        return None
    s = str(cod).strip()
    # casos típicos do SIG: "202302", "20232"
    if len(s) >= 6 and s[:6].isdigit():
        return f"{s[:4]}/{s[4:6]}"
    if len(s) == 5 and s.isdigit():
        return f"{s[:4]}/0{s[4]}"
    return s