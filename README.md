## GradeUFLA Scraper

Bot de web scraping desenvolvido para extrair dados de cursos, matrizes curriculares, disciplinas e turmas do **SIG-UFLA**.
O scraper automatiza a navegação no portal público do SIG-UFLA e extrai:

- **Cursos**: lista completa de cursos da universidade
- **Matrizes Curriculares**: todas as matrizes (ativas e inativas) de cada curso
- **Disciplinas**: código, nome, créditos, tipo (obrigatória/eletiva/optativa), semestre sugerido e subgrupo
- **Pré-requisitos**: relacionamento entre disciplinas (requisito forte, mínimo e co-requisito)
- **Turmas**: lista das turmas das disciplinas e seus professores
- **Horário**: Data hora e local das aulas.

Os dados são salvos em arquivos JSON estruturados.

---

## Estrutura do Projeto

```
botwebscraping/
├── main.py                   # Ponto de entrada principal para curso, disciplina e matriz
├── main_horario.py           # Ponto de entrada principal para horario e turma
├── importar_pg.py            # Script para popular o banco de dados postgres
├── poc.py                    # Script para extrair dados de uma matriz curricular do SIG e inserir no banco PostgreSQL, validando o modelo de dados (PoC)
├── scraper/                  # Módulos de scraping
│   ├── disciplinas.py        # Extração de disciplinas e seus relacionamentos com matrizes e pré-requisitos
│   ├── cursos.py             # Extração de cursos
│   ├── horarios.py           # Extração de horarios
│   ├── matrizes.py           # Extração de matrizes
│   └── turmas.py             # Extração de turmas
│
├── utils/                    # Utilitários
│   └── helpers.py            # Funções auxiliares (regex, parsers, etc.)
│
└── data/                     # Saída de dados (criado automaticamente)
    ├── curso.json
    ├── disciplina.json
    ├── disciplina_matriz.json
    ├── horario.json
    ├── matrize_curricular.json
    ├── pre_requisito.json
    └── turma.json
```

---

## Pré-requisitos

- **Python 3.10+**
- **Google Chrome** instalado
- **ChromeDriver** compatível com sua versão do Chrome

---

## Como rodar o bot

1. **Clone o repositório** (ou copie os arquivos para uma pasta):

```bash
git clone <LINK> botwebscraping
cd botwebscraping
```

2. **Crie um ambiente virtual** (recomendado):

```bash
python3 -m venv venv

# Linux/Mac:
source venv/bin/activate

# Windows:
venv\Scripts\activate
```

3. **Instale as dependências**:

Execute o comando abaixo no terminal para instalar todas as dependências necessárias:

```bash
pip install "selenium>=4.15.0" "beautifulsoup4>=4.12.0" "psycopg2-binary" # Caso o pip esteja bloqueando o psycopg2, instale ele globalmente (fora da venv)
```

4. **Execute o comando no terminal**:

```bash
# Para extrair disciplina, curso e matriz (demora cerca de 5min atualmente)
python3 main.py

# Para extrair turma e horario (demora cerca de 2hrs atualmente)
python3 main_horario.py

# Para povoar o banco de dados (FORA DA VENV), lembre-se de configurar suas credenciais no importar_pg.py
python3 importar_pg.py            
```
