import os
import json
import psycopg2

def carregar_json(caminho):
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)

def popular_postgres():
    #configure aqui os dados do seu servidor do pgAdmin4
    conexao = psycopg2.connect(
        host="localhost",
        database="gradeufla",
        user="postgres",
        password="gradeufla2026",
        port="5432",
        options="-c search_path=gradeufla"
    )
    cursor = conexao.cursor()
    pasta_data = "data"
    print("Iniciando a carga de dados no PostgreSQL...\n")

    try:
        #curso
        print("Inserindo cursos...")
        cursos = carregar_json(os.path.join(pasta_data, "curso.json"))
        for c in cursos:
            cursor.execute(
                """INSERT INTO curso (id, nome, codigo, creditos_totais, num_semestre) 
                   OVERRIDING SYSTEM VALUE 
                   VALUES (%s, %s, %s, %s, %s)""",
                (c["id"], c["nome"], c["codigo"], c["creditos_totais"], c["num_semestres"])
            )
            conexao.commit()

        #matriz
        print("Inserindo matrizes curriculares...")
        matrizes = carregar_json(os.path.join(pasta_data, "matriz_curricular.json"))
        for m in matrizes:
            cursor.execute(
                "INSERT INTO gradeufla.matriz_curricular (id, codigo, ativa, ano, curso_id) OVERRIDING SYSTEM VALUE VALUES (%s, %s, %s, %s, %s)",
                (m["id"], m["codigo"], True, m["ano"], m["curso_id"])
            )
            conexao.commit()

        #disciplina
        print("Inserindo disciplinas...")
        disciplinas = carregar_json(os.path.join(pasta_data, "disciplinas.json"))
        for d in disciplinas:
            cursor.execute(
                "INSERT INTO gradeufla.disciplina (id, nome, codigo, creditos, tipo) OVERRIDING SYSTEM VALUE VALUES (%s, %s, %s, %s, %s)",
                (d["id"], d["nome"], d["codigo"], d["creditos"], str(d["tipo"]).upper())
            )
            conexao.commit()

        #disciplina_matriz
        print("Inserindo relações disciplina_matriz...")
        relacoes = carregar_json(os.path.join(pasta_data, "disciplina_matriz.json"))
        for r in relacoes:
            cursor.execute(
                """INSERT INTO gradeufla.disciplina_matriz 
                   (id, disciplina_id, matriz_curricular_id, progresso_necessario, semestre_sugerido, subgrupo) 
                   OVERRIDING SYSTEM VALUE VALUES (%s, %s, %s, %s, %s, %s)""",
                (r["id"], r["disciplina_id"], r["matriz_id"], r["progresso_necessario"], r["semestre_sugerido"], r["subgrupo"])
            )
            conexao.commit()

        #pre_requisito
        print("Inserindo pré-requisitos...")
        pre_reqs = carregar_json(os.path.join(pasta_data, "pre_requisito.json"))
        for p in pre_reqs:
            cursor.execute(
                "INSERT INTO gradeufla.pre_requisito (disciplina_matriz_id, disciplina_matriz_requisito_id, tipo_requisito) OVERRIDING SYSTEM VALUE VALUES (%s, %s, %s)",
                (p["matriz_disciplina_id"], p["requisito_matriz_disciplina_id"], p["tipo_requisito"])
            )
            conexao.commit()

        #turma
        print("Inserindo turmas...")
        turmas = carregar_json(os.path.join(pasta_data, "turma.json"))
        for t in turmas:
            cursor.execute(
                "INSERT INTO gradeufla.turma (id, professor, vagas, periodo_letivo, codigo_turma, disciplina_matriz_id) OVERRIDING SYSTEM VALUE VALUES (%s, %s, %s, %s, %s, %s)",
                (t["id"], t["professor"], None, t["periodo_letivo"], t["codigo_turma"], t["disciplina_matriz_id"])
            )
            conexao.commit()

        #horario
        print("Inserindo horários das aulas...")
        horarios = carregar_json(os.path.join(pasta_data, "horario.json"))
        
        #dicionário para limpar os acentos e cedilhas
        mapa_dias = {
            "SEGUNDA": "SEGUNDA",
            "TERÇA": "TERCA",
            "QUARTA": "QUARTA",
            "QUINTA": "QUINTA",
            "SEXTA": "SEXTA",
            "SÁBADO": "SABADO",
            "SABADO": "SABADO",
            "DOMINGO": "DOMINGO"
        }

        for h in horarios:
            
            dia_bruto = str(h["dia"]).upper().strip()
            dia_limpo = mapa_dias.get(dia_bruto, dia_bruto)

            cursor.execute(
                """INSERT INTO horario (id, turma_id, dia, hora_inicio, hora_fim, sala) 
                   OVERRIDING SYSTEM VALUE 
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (id) DO NOTHING""",
                (h["id"], h["turma_id"], dia_limpo, h["hora_inicio"], h["hora_fim"], h["sala"])
            )
        conexao.commit()

        #atualiza os ponteiros de id das tabelas para o postgres nao dar erro nos proximos inserts manuais
        tabelas_seq = ['curso', 'matriz_curricular', 'disciplina', 'disciplina_matriz', 'turma', 'horario']
        for tab in tabelas_seq:
            cursor.execute(f"SELECT setval('{tab}_id_seq', (SELECT MAX(id) FROM {tab}));")

        conexao.commit()
        print("\nBanco de dados populado com sucesso via PostgreSQL!")

    except Exception as e:
        conexao.rollback()
        print(f"\nErro detectado. Operação cancelada e revertida: {e}")

    finally:
        cursor.close()
        conexao.close()

if __name__ == "__main__":
    popular_postgres()