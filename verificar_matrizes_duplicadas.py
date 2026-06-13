"""
Verifica se existem matrizes curriculares duplicadas dentro de um mesmo curso.

Duas matrizes sao consideradas duplicadas quando possuem EXATAMENTE o mesmo
conjunto de (disciplina_id, semestre_sugerido).

Uso:
    python verificar_matrizes_duplicadas.py [caminho_para_pasta_data]

Por padrao, procura os arquivos na pasta ./data
"""

import json
import sys
from collections import defaultdict
from pathlib import Path


def carregar_json(caminho: Path):
    with caminho.open("r", encoding="utf-8") as f:
        return json.load(f)


def main(pasta_data: Path) -> int:
    arq_cursos = pasta_data / "curso.json"
    arq_matrizes = pasta_data / "matriz_curricular.json"
    arq_md = pasta_data / "disciplina_matriz.json"

    for arq in (arq_cursos, arq_matrizes, arq_md):
        if not arq.exists():
            print(f"[ERRO] arquivo nao encontrado: {arq}")
            return 1

    cursos = {c["id"]: c for c in carregar_json(arq_cursos)}
    matrizes = carregar_json(arq_matrizes)
    matriz_disciplinas = carregar_json(arq_md)

    # agrupa disciplinas por matriz_id -> set de (disciplina_id, semestre)
    disciplinas_por_matriz = defaultdict(set)
    for md in matriz_disciplinas:
        chave = (md.get("disciplina_id"), md.get("semestre_sugerido"))
        disciplinas_por_matriz[md["matriz_id"]].add(chave)

    # agrupa matrizes por curso
    matrizes_por_curso = defaultdict(list)
    for m in matrizes:
        matrizes_por_curso[m["curso_id"]].append(m)

    total_cursos_com_dup = 0
    total_pares_dup = 0
    cursos_multi = 0

    print("=" * 70)
    print("VERIFICACAO DE MATRIZES DUPLICADAS POR CURSO")
    print("=" * 70)

    for curso_id, lista in sorted(matrizes_por_curso.items()):
        if len(lista) < 2:
            continue
        cursos_multi += 1

        # compara todos os pares
        duplicatas = []
        for i in range(len(lista)):
            for j in range(i + 1, len(lista)):
                m1, m2 = lista[i], lista[j]
                d1 = disciplinas_por_matriz.get(m1["id"], set())
                d2 = disciplinas_por_matriz.get(m2["id"], set())
                if d1 and d2 and d1 == d2:
                    duplicatas.append((m1, m2, len(d1)))

        if duplicatas:
            total_cursos_com_dup += 1
            total_pares_dup += len(duplicatas)
            curso = cursos.get(curso_id, {})
            print(f"\n[!] Curso {curso_id} - {curso.get('nome', '?')} "
                  f"(codigo {curso.get('codigo', '?')})")
            for m1, m2, n in duplicatas:
                print(f"    matriz {m1.get('codigo', m1['id'])} "
                      f"({m1.get('ano_inicio_vigencia', '?')}) == "
                      f"matriz {m2.get('codigo', m2['id'])} "
                      f"({m2.get('ano_inicio_vigencia', '?')})  "
                      f"- {n} disciplinas iguais")

    print("\n" + "=" * 70)
    print("RESUMO")
    print("=" * 70)
    print(f"Total de cursos com >1 matriz : {cursos_multi}")
    print(f"Cursos com matrizes duplicadas: {total_cursos_com_dup}")
    print(f"Pares de matrizes duplicadas  : {total_pares_dup}")
    if total_cursos_com_dup == 0:
        print("\n[OK] Nenhuma matriz duplicada encontrada.")
    return 0


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
    sys.exit(main(pasta))
