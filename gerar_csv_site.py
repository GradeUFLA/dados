"""
Gera os CSVs do site GradeUFLA (courses.csv e subjects.csv) a partir dos JSONs do scraper.

Uso:
    python3 gerar_csv_site.py                    # período mais recente encontrado em data/turma.json
    python3 gerar_csv_site.py --periodo 2026/2
    python3 gerar_csv_site.py --dados data --saida saida_site

Saída (pasta saida_site/):
    courses.csv   -> copiar para GradeUFLA/public/data/courses.csv
    subjects.csv  -> copiar para GradeUFLA/public/data/subjects.csv
    RESUMO.txt    -> números da geração e o que atualizar no site

Cada turma do subjects.csv mantém o formato antigo (dia/inicio/fim em horas cheias,
que a grade do site usa) e ganha: professor, e em cada horário sala + hora exata
(horaInicio/horaFim, ex.: "19:00"–"20:40").
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

# Convenção da UFLA usada no site: 1=Dom, 2=Seg ... 7=Sáb.
DIAS = {"DOMINGO": 1, "SEGUNDA": 2, "TERCA": 3, "QUARTA": 4, "QUINTA": 5, "SEXTA": 6, "SABADO": 7}
TIPOS_REQUISITO = (("F", "Forte"), ("M", "Minimo"), ("C", "Corequisito"))
ARQUIVOS = ("curso", "matriz_curricular", "disciplinas", "disciplina_matriz", "pre_requisito", "turma", "horario")


def carregar(pasta: Path) -> dict:
    dados = {}
    for nome in ARQUIVOS:
        caminho = pasta / f"{nome}.json"
        if not caminho.exists():
            sys.exit(f"ERRO: {caminho} não encontrado. Rode o scraper antes (./run.sh).")
        with caminho.open(encoding="utf-8") as arquivo:
            dados[nome] = json.load(arquivo)
    return dados


def chave_periodo(periodo: str):
    ano, _, semestre = str(periodo).partition("/")
    return (int(ano) if ano.isdigit() else 0, int(semestre) if semestre.isdigit() else 0)


def nome_curso(nome: str) -> str:
    # "Física (Licenciatura Plena)" -> "Física"; "BICT (BICT) (Bacharelado)" -> "BICT"
    anterior = None
    while anterior != nome:
        anterior, nome = nome, re.sub(r"\s*\([^()]*\)\s*$", "", nome)
    return nome.strip()


def nome_professor(bruto):
    # "KATIA BATISTA MARTINS (DEL/FAELCH)" -> "KATIA BATISTA MARTINS"; "()" / "Não informado" -> None
    nome = re.sub(r"\s*\([^()]*\)\s*$", "", str(bruto or "")).strip()
    return None if not nome or nome.lower() == "não informado" else nome


def para_minutos(texto):
    horas, minutos = map(int, texto.split(":"))
    return horas * 60 + minutos


def ordem_natural(texto):
    return [int(parte) if parte.isdigit() else parte for parte in re.split(r"(\d+)", str(texto))]


def montar_turmas(dados, periodo, disciplina_matriz):
    horarios_por_turma = defaultdict(list)
    for horario in dados["horario"]:
        horarios_por_turma[horario["turma_id"]].append(horario)

    turmas = defaultdict(dict)  # disciplina_matriz_id -> {codigo_turma: turma}
    avisos = Counter()
    for turma in dados["turma"]:
        if turma["periodo_letivo"] != periodo or turma["disciplina_matriz_id"] not in disciplina_matriz:
            continue
        codigo = turma["codigo_turma"]
        if codigo in turmas[turma["disciplina_matriz_id"]]:
            continue  # o SIG repete a mesma oferta; fica a primeira

        anp = False
        horarios = []
        for bruto in horarios_por_turma[turma["id"]]:
            if bruto["dia"] == "ANP":
                anp = True
                continue
            dia = DIAS.get(bruto["dia"])
            if dia is None or not bruto["hora_inicio"] or not bruto["hora_fim"]:
                avisos["horário ignorado (dia/hora inválidos)"] += 1
                continue
            inicio, fim = para_minutos(bruto["hora_inicio"]), para_minutos(bruto["hora_fim"])
            sala = (bruto.get("sala") or "").strip()
            horarios.append({
                "dia": dia,
                # Horas cheias para a grade do site: 19:00–20:40 ocupa 19 e 20 -> fim 21.
                "inicio": inicio // 60,
                "fim": -(-fim // 60),
                "horaInicio": bruto["hora_inicio"],
                "horaFim": bruto["hora_fim"],
                "sala": None if not sala or sala.lower() == "sem sala" else sala,
            })
        horarios.sort(key=lambda h: (h["dia"], h["horaInicio"]))
        if not horarios and not anp:
            avisos["turma sem horário"] += 1

        turmas[turma["disciplina_matriz_id"]][codigo] = {
            "id": codigo,
            "professor": nome_professor(turma.get("professor")),
            "horarios": horarios,
            "anp": anp,
        }
    return turmas, avisos


def gerar(dados, periodo):
    cursos = {c["id"]: c for c in dados["curso"]}
    matrizes = {m["id"]: m for m in dados["matriz_curricular"]}
    disciplinas = {d["id"]: d for d in dados["disciplinas"]}
    disciplina_matriz = {d["id"]: d for d in dados["disciplina_matriz"]}

    requisitos = defaultdict(lambda: defaultdict(list))
    for req in dados["pre_requisito"]:
        alvo = disciplina_matriz.get(req["requisito_matriz_disciplina_id"])
        if alvo:
            codigo = disciplinas[alvo["disciplina_id"]]["codigo"]
            lista = requisitos[req["matriz_disciplina_id"]][req["tipo_requisito"]]
            if codigo not in lista:
                lista.append(codigo)

    turmas, avisos = montar_turmas(dados, periodo, disciplina_matriz)

    linhas_cursos = sorted(
        {(cursos[m["curso_id"]]["codigo"], nome_curso(cursos[m["curso_id"]]["nome"]), m["codigo"]) for m in matrizes.values()},
        key=lambda linha: (linha[0], linha[2]),
    )

    linhas = []
    for dm in disciplina_matriz.values():
        matriz = matrizes[dm["matriz_id"]]
        disciplina = disciplinas[dm["disciplina_id"]]
        obrigatoria = dm["tipo"] == "OBRIGATORIA"
        reqs = requisitos.get(dm["id"], {})
        lista_turmas = sorted(turmas.get(dm["id"], {}).values(), key=lambda t: ordem_natural(t["id"]))
        linhas.append({
            "curso": cursos[matriz["curso_id"]]["codigo"],
            "matriz": matriz["codigo"],
            "semestre": str(dm["semestre_sugerido"]) if obrigatoria and dm["semestre_sugerido"] else "Indefinido",
            "codigo": disciplina["codigo"],
            "nome": re.sub(r"\s+", " ", disciplina["nome"]).strip(),
            "creditos": f"{float(disciplina['creditos'] or 0):g}",
            "tipo": "obrigatoria" if obrigatoria else "eletiva",
            "subgrupo": dm["subgrupo"] or "",
            "preRequisitos": "; ".join(f"{rotulo}: {', '.join(reqs[tipo])}" for tipo, rotulo in TIPOS_REQUISITO if reqs.get(tipo)),
            "turmas": json.dumps(lista_turmas, ensure_ascii=False) if lista_turmas else "",
        })

    def ordem_linha(linha):
        semestre = int(linha["semestre"]) if linha["semestre"].isdigit() else 99
        return (linha["curso"], linha["matriz"], semestre, linha["codigo"])

    linhas.sort(key=ordem_linha)
    return linhas_cursos, linhas, turmas, avisos


def escrever(saida: Path, linhas_cursos, linhas):
    saida.mkdir(parents=True, exist_ok=True)
    with (saida / "courses.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["curso_id", "nome", "matriz"])
        escritor.writerows(linhas_cursos)
    with (saida / "subjects.csv").open("w", encoding="utf-8", newline="") as arquivo:
        campos = ["curso", "matriz", "semestre", "codigo", "nome", "creditos", "tipo", "subgrupo", "preRequisitos", "turmas"]
        escritor = csv.DictWriter(arquivo, fieldnames=campos, quoting=csv.QUOTE_ALL, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(linhas)


def resumo(saida, periodo, periodos, linhas_cursos, linhas, turmas, avisos):
    todas = [t for por_dm in turmas.values() for t in por_dm.values()]
    horarios = [h for t in todas for h in t["horarios"]]
    hoje = date.today()
    texto = f"""GradeUFLA — CSVs gerados em {hoje.strftime('%d/%m/%Y')}

Período das turmas: {periodo}   (disponíveis no scraper: {', '.join(sorted(periodos, key=chave_periodo))})

Cursos/matrizes ......... {len(linhas_cursos)}
Disciplinas (linhas) .... {len(linhas)}
  com turma no período .. {sum(1 for linha in linhas if linha['turmas'])}
Turmas .................. {len(todas)}
  com professor ......... {sum(1 for t in todas if t['professor'])}
  ANP ................... {sum(1 for t in todas if t['anp'])}
Horários presenciais .... {len(horarios)}
  com sala .............. {sum(1 for h in horarios if h['sala'])}
"""
    if avisos:
        texto += "\nAvisos:\n" + "".join(f"  - {motivo}: {qtd}\n" for motivo, qtd in avisos.items())
    texto += f"""
Como colocar no site:
  1. Copie courses.csv e subjects.csv para GradeUFLA/public/data/
  2. No .env (e nas variáveis do Netlify, se usar), atualize:
       VITE_ACADEMIC_TERM={periodo}
       VITE_CSV_VERSION={hoje.isoformat()}
       VITE_DATA_UPDATED_AT="{hoje.strftime('%d/%m/%y')}"
"""
    (saida / "RESUMO.txt").write_text(texto, encoding="utf-8")
    return texto


def main():
    parser = argparse.ArgumentParser(description="Gera os CSVs do GradeUFLA a partir dos JSONs do scraper.")
    parser.add_argument("--dados", default="data", help="pasta com os JSONs do scraper (padrão: data)")
    parser.add_argument("--saida", default="saida_site", help="pasta de saída (padrão: saida_site)")
    parser.add_argument("--periodo", help="período letivo das turmas, ex.: 2026/2 (padrão: o mais recente)")
    args = parser.parse_args()

    dados = carregar(Path(args.dados))
    periodos = {t["periodo_letivo"] for t in dados["turma"]}
    if not periodos:
        sys.exit("ERRO: turma.json não tem nenhuma turma.")
    periodo = args.periodo or max(periodos, key=chave_periodo)
    if periodo not in periodos:
        sys.exit(f"ERRO: período {periodo} não encontrado. Disponíveis: {', '.join(sorted(periodos, key=chave_periodo))}")

    linhas_cursos, linhas, turmas, avisos = gerar(dados, periodo)
    saida = Path(args.saida)
    escrever(saida, linhas_cursos, linhas)
    print(resumo(saida, periodo, periodos, linhas_cursos, linhas, turmas, avisos))
    print(f"Arquivos em: {saida.resolve()}")


if __name__ == "__main__":
    main()
