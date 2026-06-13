"""
Verificação robusta dos JSONs gerados pelo extrator.

Lê de uma pasta `data/` (ajuste DATA_DIR abaixo) os arquivos:
    - curso.json
    - matriz_curricular.json
    - disciplina_matriz.json
    - disciplina.json            (opcional, usado só para nomes amigáveis)

E faz 6 checagens independentes:

  1. CHAVE ÚNICA          - (curso_id, codigo) deve ser único em matriz_curricular.
  2. HASH GLOBAL          - matrizes 100% idênticas em conteúdo, mesmo entre cursos diferentes.
  3. DUPLICATAS INTERNAS  - linhas (matriz_id, disciplina_id) repetidas em disciplina_matriz.
  4. ESTATÍSTICAS         - nº disciplinas, créditos, semestres por matriz (para inspeção visual).
  5. DIFF DETALHADO       - para matrizes "parecidas" (>=90% de disciplinas em comum) mostra o que difere.
  6. DISCIPLINAS ÓRFÃS    - disciplina_matriz aponta para matriz ou disciplina inexistente.

Uso:
    python verificar_matrizes_robusto.py /caminho/para/data
"""

from __future__ import annotations
import json
import sys
import hashlib
from pathlib import Path
from collections import defaultdict, Counter

DATA_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")


def load(name: str) -> list[dict]:
    path = DATA_DIR / name
    if not path.exists():
        print(f"  [aviso] {name} não encontrado em {DATA_DIR}")
        return []
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def hash_matriz(rows: list[dict]) -> str:
    """Hash determinístico de uma matriz (ignora ordem das linhas)."""
    norm = sorted(
        (
            r.get("disciplina_id"),
            r.get("semestre_sugerido"),
            r.get("tipo"),                 # obrigatória / optativa, se existir
            r.get("creditos_totais"),
            r.get("carga_horaria"),
        )
        for r in rows
    )
    blob = json.dumps(norm, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()


def main() -> None:
    print(f"Lendo JSONs de: {DATA_DIR.resolve()}\n")

    cursos    = {c["id"]: c for c in load("curso.json")}
    matrizes  = load("matriz_curricular.json")
    md        = load("disciplina_matriz.json")
    disc      = {d["id"]: d for d in load("disciplinas.json")}

    matriz_by_id = {m["id"]: m for m in matrizes}

    # Agrupa md por matriz_id
    rows_por_matriz: dict[int, list[dict]] = defaultdict(list)
    for r in md:
        rows_por_matriz[r["matriz_id"]].append(r)

    # ─────────────── 1. CHAVE ÚNICA (curso_id, codigo) ───────────────
    print("=" * 70)
    print("1) CHAVE ÚNICA  (curso_id, codigo)  em matriz_curricular")
    print("=" * 70)
    chave = Counter((m["curso_id"], m.get("codigo")) for m in matrizes)
    dup_chave = [k for k, v in chave.items() if v > 1]
    if not dup_chave:
        print("  OK — nenhuma chave repetida.")
    else:
        for (curso_id, codigo) in dup_chave:
            nome = cursos.get(curso_id, {}).get("nome", "?")
            print(f"  DUPLICADA  curso {curso_id} ({nome})  codigo={codigo}")

    # ─────────────── 2. HASH GLOBAL ───────────────
    print("\n" + "=" * 70)
    print("2) HASH GLOBAL  — matrizes 100% idênticas (mesmo entre cursos)")
    print("=" * 70)
    hash_map: dict[str, list[int]] = defaultdict(list)
    for mid, rows in rows_por_matriz.items():
        hash_map[hash_matriz(rows)].append(mid)

    iguais = {h: ids for h, ids in hash_map.items() if len(ids) > 1}
    if not iguais:
        print("  OK — nenhum par de matrizes 100% idêntico.")
    else:
        for h, ids in iguais.items():
            print(f"\n  Hash {h[:12]}…  ({len(ids)} matrizes idênticas):")
            for mid in ids:
                m = matriz_by_id.get(mid, {})
                cnome = cursos.get(m.get("curso_id"), {}).get("nome", "?")
                print(f"     - matriz_id={mid}  curso={cnome!r}  codigo={m.get('codigo')}")

    # ─────────────── 3. DUPLICATAS INTERNAS ───────────────
    print("\n" + "=" * 70)
    print("3) DUPLICATAS INTERNAS  — (matriz_id, disciplina_id) repetidos")
    print("=" * 70)
    pares = Counter((r["matriz_id"], r["disciplina_id"]) for r in md)
    dups_internas = [(k, v) for k, v in pares.items() if v > 1]
    if not dups_internas:
        print("  OK — nenhuma disciplina repetida dentro da mesma matriz.")
    else:
        print(f"  {len(dups_internas)} pares duplicados (mostrando até 20):")
        for (mid, did), n in dups_internas[:20]:
            print(f"     - matriz_id={mid}  disciplina_id={did}  aparece {n}x")

    # ─────────────── 4. ESTATÍSTICAS POR MATRIZ ───────────────
    print("\n" + "=" * 70)
    print("4) ESTATÍSTICAS  — nº disciplinas / créditos / semestres por matriz")
    print("=" * 70)
    print(f"  {'matriz_id':>9}  {'curso':<45} {'codigo':<10} {'n_disc':>6} {'cred':>7} {'sem':>4}")
    for m in matrizes:
        rows = rows_por_matriz.get(m["id"], [])
        n = len(rows)
        cred = round(sum(float(r.get("creditos_totais") or 0) for r in rows), 2)
        sem = len({r.get("semestre_sugerido") for r in rows if r.get("semestre_sugerido")})
        cnome = cursos.get(m["curso_id"], {}).get("nome", "?")[:45]
        print(f"  {m['id']:>9}  {cnome:<45} {str(m.get('codigo')):<10} {n:>6} {cred:>7} {sem:>4}")

    # ─────────────── 5. DIFF DETALHADO entre matrizes "parecidas" ───────────────
    print("\n" + "=" * 70)
    print("5) DIFF DETALHADO  — pares de matrizes do MESMO curso com >=90% disciplinas em comum")
    print("=" * 70)
    por_curso: dict[int, list[int]] = defaultdict(list)
    for m in matrizes:
        por_curso[m["curso_id"]].append(m["id"])

    achou_parecida = False
    for curso_id, ids in por_curso.items():
        if len(ids) < 2:
            continue
        sets = {mid: {(r["disciplina_id"], r.get("semestre_sugerido")) for r in rows_por_matriz.get(mid, [])} for mid in ids}
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                sa, sb = sets[a], sets[b]
                if not sa or not sb:
                    continue
                inter = sa & sb
                union = sa | sb
                jacc = len(inter) / len(union) if union else 0
                if jacc < 0.9 or jacc == 1.0:   # iguais já saem na seção 2
                    continue
                achou_parecida = True
                cnome = cursos.get(curso_id, {}).get("nome", "?")
                ca = matriz_by_id[a].get("codigo")
                cb = matriz_by_id[b].get("codigo")
                so_a = sa - sb
                so_b = sb - sa
                print(f"\n  Curso {curso_id} ({cnome}) — matrizes {ca} vs {cb}  | Jaccard={jacc:.2%}")
                print(f"     só em {ca} ({len(so_a)}): {sorted(so_a)[:6]}{' ...' if len(so_a) > 6 else ''}")
                print(f"     só em {cb} ({len(so_b)}): {sorted(so_b)[:6]}{' ...' if len(so_b) > 6 else ''}")
    if not achou_parecida:
        print("  Nenhum par 'quase igual' encontrado (cada matriz é claramente distinta).")

    # ─────────────── 6. REFERÊNCIAS ÓRFÃS ───────────────
    print("\n" + "=" * 70)
    print("6) REFERÊNCIAS ÓRFÃS em disciplina_matriz")
    print("=" * 70)
    orfas_m = [r for r in md if r["matriz_id"] not in matriz_by_id]
    orfas_d = [r for r in md if disc and r["disciplina_id"] not in disc]
    if not orfas_m and not orfas_d:
        print("  OK — todas as referências batem.")
    else:
        if orfas_m:
            print(f"  {len(orfas_m)} linhas apontam para matriz inexistente (ex.: {orfas_m[:3]})")
        if orfas_d:
            print(f"  {len(orfas_d)} linhas apontam para disciplina inexistente (ex.: {orfas_d[:3]})")

    print("\nFim.")


if __name__ == "__main__":
    main()
