"""
scraper/persistencia.py

Funções genéricas de persistência incremental e checkpoint.
Usadas por qualquer scraper (disciplinas, cursos, matrizes, etc).
"""

import os
import json


def _salvar_atomico(caminho, dados):
    """Escreve JSON de forma atômica (.tmp + replace) para evitar corromper o arquivo."""
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=4)
    os.replace(tmp, caminho)


def carregar_json(caminho, default):
    """Carrega um JSON existente ou retorna `default` se não existir / estiver corrompido."""
    if not os.path.exists(caminho):
        return default
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        print(f"[aviso] {caminho} inválido, começando do zero.")
        return default


def carregar_estado(arquivo_dados, arquivo_checkpoint, chave_unica=None):
    """
    Carrega o estado anterior do scraping.

    - arquivo_dados: JSON com os itens já coletados (lista de dicts).
    - arquivo_checkpoint: JSON com a lista de IDs já processados.
    - chave_unica: se informado, retorna os dados como dict {item[chave]: item}
                   para deduplicação rápida. Caso contrário retorna lista.

    Retorna (dados, processados_set).
    """
    dados_brutos = carregar_json(arquivo_dados, [])
    processados = set(carregar_json(arquivo_checkpoint, []))

    if chave_unica:
        dados = {item[chave_unica]: item for item in dados_brutos if chave_unica in item}
    else:
        dados = dados_brutos

    print(f"[estado] {len(dados)} itens carregados, {len(processados)} já processados.")
    return dados, processados


def salvar_estado(dados, processados, arquivo_dados, arquivo_checkpoint):
    """
    Salva o estado atual de forma atômica.

    - dados: dict (será salvo como list(dados.values())) ou list.
    - processados: set/list de IDs processados.
    """
    if isinstance(dados, dict):
        lista = list(dados.values())
    else:
        lista = dados

    _salvar_atomico(arquivo_dados, lista)
    _salvar_atomico(arquivo_checkpoint, list(processados))
