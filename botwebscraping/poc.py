import psycopg2
from psycopg2 import extras

DB_CONFIG = {
    "host": "localhost",
    "database": "gradeufla",
    "user": "postgres",
    "password": "suasenha" 
}

#dados simulados
#simula a extração de 1 Curso, 1 Matriz e 2 Disciplinas vinculadas a essa matriz
dados_extraidos_sig = {
    "curso": {
        "nome": "Ciência da Computação",
        "codigo": "G001",
        "creditos_totais": 3000,
        "num_semestre": 8
    },
    "matriz": {
        "codigo": "2026/1",
        "ativa": True,
        "ano": 2026
    },
    "disciplinas": [
        {
            "codigo": "GCC101",
            "nome": "Introdução à Ciência da Computação",
            "creditos": 4,
            "tipo": "OBRIGATORIA",
            "semestre_sugerido": 1,
            "subgrupo": "Núcleo Básico"
        },
        {
            "codigo": "GCC102",
            "nome": "Algoritmos e Estruturas de Dados I",
            "creditos": 4,
            "tipo": "OBRIGATORIA",
            "semestre_sugerido": 2,
            "subgrupo": "Núcleo Básico"
        }
    ]
}

def executar_poc():
    print("Iniciando Prova de Conceito (PoC) - Task #64")
    
    try:
        conexao = psycopg2.connect(**DB_CONFIG)
        cursor = conexao.cursor()
        print(" Conexão com o PostgreSQL estabelecida com sucesso.")

        #inserir o curso e recuperar o ID gerado
        print("\n-> Passando Dados do Curso...")
        c = dados_extraidos_sig["curso"]
        cursor.execute(
            """
            INSERT INTO gradeufla.curso (nome, codigo, creditos_totais, num_semestre)
            VALUES (%s, %s, %s, %s)
            RETURNING id;
            """,
            (c["nome"], c["codigo"], c["creditos_totais"], c["num_semestre"])
        )
        curso_id = cursor.fetchone()[0]
        print(f"   [Sucesso] Curso inserido com ID: {curso_id}")

        #inserir a matriz vinculada ao curso
        print("-> Passando Matriz Curricular...")
        m = dados_extraidos_sig["matriz"]
        cursor.execute(
            """
            INSERT INTO gradeufla.matriz_curricular (codigo, ativa, ano, curso_id)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (curso_id, codigo) DO UPDATE SET ativa = EXCLUDED.ativa
            RETURNING id;
            """,
            (m["codigo"], m["ativa"], m["ano"], curso_id)
        )
        matriz_id = cursor.fetchone()[0]
        print(f"   [Sucesso] Matriz inserida com ID: {matriz_id}")

        #inserir as disciplinas e vincula-las a tabela associativa
        print("-> Passando Disciplinas e Relacionamentos N:N...")
        for d in dados_extraidos_sig["disciplinas"]:
            cursor.execute(
                """
                INSERT INTO gradeufla.disciplina (nome, codigo, creditos, tipo)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (codigo) DO UPDATE SET nome = EXCLUDED.nome
                RETURNING id;
                """,
                (d["nome"], d["codigo"], d["creditos"], d["tipo"])
            )
            disciplina_id = cursor.fetchone()[0]

            #insere o relacionamento carregando o semestre sugerido (validacao da task 65)
            cursor.execute(
                """
                INSERT INTO gradeufla.disciplina_matriz 
                (disciplina_id, matriz_curricular_id, semestre_sugerido, subgrupo)
                VALUES (%s, %s, %s, %s)
                RETURNING id;
                """,
                (disciplina_id, matriz_id, d["semestre_sugerido"], d["subgrupo"])
            )
            relacao_id = cursor.fetchone()[0]
            print(f"   [Sucesso] Disciplina '{d['codigo']}' amarrada à Matriz no Semestre {d['semestre_sugerido']}. (ID Relação: {relacao_id})")

        conexao.commit()
        print("\n PoC Concluída! Todos os dados foram validados e persistidos com sucesso.")

    except Exception as erro:
        #se der qualquer erro (violou FK, tipo de dado errado, etc), desfaz tudo
        if 'conexao' in locals():
            conexao.rollback()
        print(f"\nErro na validação do Modelo na PoC: {erro}")
    
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conexao' in locals():
            conexao.close()
        print("Conexão com o banco de dados encerrada.")

if __name__ == "__main__":
    executar_poc()