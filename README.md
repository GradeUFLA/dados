# GradeUFLA Scraper

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Selenium](https://img.shields.io/badge/Selenium-4.x-green)
![BeautifulSoup](https://img.shields.io/badge/BeautifulSoup-4.x-orange)

O **GradeUFLA Scraper** é um bot de web scraping desenvolvido para automatizar a navegação no portal público do **SIG (Sistema Integrado de Gestão da UFLA)**. Ele extrai dados estruturados de cursos, matrizes curriculares, disciplinas, turmas e horários, exportando os resultados em formato JSON.

---

## Dados Extraídos

O bot navega pelas páginas públicas e realiza o mapeamento completo de:

* **Cursos:** Lista completa de todos os cursos oferecidos pela universidade.
* **Matrizes Curriculares:** Todas as matrizes (ativas e inativas) vinculadas a cada curso.
* **Disciplinas:** Código, nome, créditos, tipo (obrigatória/eletiva/optativa), período/semestre sugerido e subgrupo.
* **Pré-requisitos:** O relacionamento lógico entre as disciplinas (requisito forte, mínimo e co-requisito).
* **Turmas:** Identificação das turmas abertas por período letivo e seus respectivos professores.
* **Horários:** Dias da semana, horários de início/fim e o local físico (sala/bloco) das aulas.

> **Saída:** Ao final da execução, os dados coletados são salvos individualmente em formato JSON e uma cópia compactada (`.zip`) é gerada automaticamente.

---

## Estrutura do Projeto

```text
gradeuflascraper/
├── main.py                # Pipeline principal (Cursos, Matrizes e Disciplinas)
├── main_horario.py        # Pipeline secundário (Turmas e Horários)
├── run.sh                 # Script automatizador de execução (Shell Script)
├── setup_and_run.sh       # Script para automatizar a configuração e execução do bot
├── scraper/               # Módulos principais de extração
│   ├── cursos.py          # Raspagem de dados dos cursos
│   ├── matrizes.py        # Raspagem de dados das matrizes curriculares
│   ├── disciplinas.py     # Raspagem de disciplinas e pré-requisitos
│   ├── turmas.py          # Raspagem de turmas de cada período
│   └── horarios.py        # Raspagem de horários e salas das turmas
├── utils/                 # Funções utilitárias
│   └── helpers.py         # Auxiliares globais (regex, parsers de texto, etc.)
└── data/                  # Diretório de saída (gerado automaticamente)
    ├── curso.json
    ├── matrize_curricular.json
    ├── disciplina.json
    ├── disciplina_matriz.json
    ├── pre_requisito.json
    ├── turma.json
    ├── horario.json
    ├── _checkpoint_ofertas.json   # Log de progresso para evitar duplicidade
    └── dados_sig_data_hora.zip    # Arquivos JSON consolidados e compactados
```
---

## Pré-requisitos

- **Python 3.10+**
- **Google Chrome** instalado
- **ChromeDriver** compatível com sua versão do Chrome (geralmente gerenciado de forma automática pelo Selenium nas versões mais recentes)

---

## Como rodar o bot

1. **Clone o repositório** (ou copie os arquivos para uma pasta):

```bash
git clone https://github.com/GradeUFLA/dados.git gradeuflascraper
cd gradeuflascraper
```
2. **Execute o comando**: 

```bash
./setup_and_run.sh
# Esse script ja verifica e baixa as dependencias automaticamente          
```

Se preferir, faça manualmente:

1. **Crie um ambiente virtual** (recomendado):

```bash
python3 -m venv .venv

# No Linux/macOS:
source .venv/bin/activate

# No Windows (Prompt de Comando):
.venv\Scripts\activate

# No Windows (PowerShell):
.venv\Scripts\Activate.ps1
```

2. **Instale as dependências**:

Com o ambiente virtual ativo (.venv), instale os pacotes necessários:

```bash
python3 -m pip install beautifulsoup4 selenium requests
```
3. **Conceder Permissão de Execução ao Script (Apenas Linux/macOS)**

Caso seja a primeira vez que executa o projeto, pode ser que precise dar permissão para o script rodar:

```bash
chmod +x run.sh
chmod +x setup_and_run.sh
```

4. **Iniciar Extração**:

```bash
./run.sh           
```
