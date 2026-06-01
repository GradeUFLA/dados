CREATE SCHEMA IF NOT EXISTS gradeufla;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'tipo_disciplina' AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'gradeufla')) THEN
        CREATE TYPE gradeufla.tipo_disciplina AS ENUM ('OBRIGATORIA', 'ELETIVA', 'OPTATIVA');
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'dia_semana' AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'gradeufla')) THEN
        CREATE TYPE gradeufla.dia_semana AS ENUM ('DOMINGO', 'SEGUNDA', 'TERCA', 'QUARTA', 'QUINTA', 'SEXTA', 'SABADO');
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'tipo_requisito' AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'gradeufla')) THEN
        CREATE TYPE gradeufla.tipo_requisito AS ENUM ('F', 'M', 'C');
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS gradeufla.curso (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nome VARCHAR(100) NOT NULL,
  codigo VARCHAR(20) NOT NULL,
  creditos_totais INT DEFAULT 0 CHECK (creditos_totais >= 0),
  num_semestre INT NOT NULL CHECK (num_semestre > 0)
);

CREATE TABLE IF NOT EXISTS gradeufla.matriz_curricular (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  codigo VARCHAR(6) NOT NULL,
  ativa BOOLEAN NOT NULL DEFAULT TRUE,
  ano SMALLINT NOT NULL CHECK (ano BETWEEN 1900 AND 2999),
  curso_id INT NOT NULL,
  CONSTRAINT fk_matriz_curso FOREIGN KEY (curso_id)
    REFERENCES gradeufla.curso (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT uq_matriz_curso_codigo UNIQUE (curso_id, codigo)
);

CREATE TABLE IF NOT EXISTS gradeufla.disciplina (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nome TEXT NOT NULL,
  codigo VARCHAR(8) NOT NULL UNIQUE,
  creditos INT NOT NULL CHECK (creditos >= 0),
  tipo gradeufla.tipo_disciplina DEFAULT 'OPTATIVA'
);

CREATE TABLE IF NOT EXISTS gradeufla.disciplina_matriz (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  disciplina_id INT NOT NULL,
  matriz_curricular_id INT NOT NULL,
  progresso_necessario DECIMAL(5,2) DEFAULT 0 CHECK (progresso_necessario BETWEEN 0 AND 100),
  semestre_sugerido INT CHECK (semestre_sugerido > 0),
  subgrupo TEXT,
  CONSTRAINT fk_dm_disciplina FOREIGN KEY (disciplina_id)
    REFERENCES gradeufla.disciplina (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_dm_matriz FOREIGN KEY (matriz_curricular_id)
    REFERENCES gradeufla.matriz_curricular (id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS gradeufla.pre_requisito (
  disciplina_matriz_id INT NOT NULL,
  disciplina_matriz_requisito_id INT NOT NULL,
  tipo_requisito gradeufla.tipo_requisito,
  PRIMARY KEY (disciplina_matriz_id, disciplina_matriz_requisito_id),
  CONSTRAINT fk_prereq_principal FOREIGN KEY (disciplina_matriz_id)
    REFERENCES gradeufla.disciplina_matriz (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_prereq_dep FOREIGN KEY (disciplina_matriz_requisito_id)
    REFERENCES gradeufla.disciplina_matriz (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT check_prereq_distinto CHECK (disciplina_matriz_id <> disciplina_matriz_requisito_id)
);

CREATE TABLE IF NOT EXISTS gradeufla.turma (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  professor VARCHAR(100),
  vagas INT CHECK (vagas >= 0),
  periodo_letivo VARCHAR(10) NOT NULL,
  codigo_turma TEXT, -- alterado para text para suportar layouts do SIG
  disciplina_matriz_id INT NOT NULL,
  CONSTRAINT fk_turma_disciplina_matriz FOREIGN KEY (disciplina_matriz_id)
    REFERENCES gradeufla.disciplina_matriz (id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS gradeufla.horario (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turma_id INT NOT NULL,
  dia gradeufla.dia_semana NOT NULL,
  hora_inicio TIME NOT NULL,
  hora_fim TIME NOT NULL,
  sala VARCHAR(100),
  CONSTRAINT fk_horario_turma FOREIGN KEY (turma_id)
    REFERENCES gradeufla.turma (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT check_horario_coerente CHECK (hora_fim > hora_inicio)
);

CREATE TABLE IF NOT EXISTS gradeufla.admin (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  senha VARCHAR(255) NOT NULL,
  email VARCHAR(100) UNIQUE,
  aprovado BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS gradeufla.log (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  acao VARCHAR(100) NOT NULL,
  entidade_nome VARCHAR(45) NOT NULL,
  entidade_id INT,
  observacao TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  admin_id INT,
  CONSTRAINT fk_log_admin FOREIGN KEY (admin_id)
    REFERENCES gradeufla.admin (id) ON DELETE SET NULL ON UPDATE CASCADE
);


-- Otimizações da tabela de Log e Analytics (#70)
CREATE INDEX IF NOT EXISTS idx_log_created_at ON gradeufla.log (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_log_entidade_acao ON gradeufla.log (entidade_nome, acao);

-- Buscas de Turmas e Horários (#69)
CREATE INDEX IF NOT EXISTS idx_turma_matriz_periodo ON gradeufla.turma (disciplina_matriz_id, periodo_letivo);
CREATE INDEX IF NOT EXISTS idx_horario_turma ON gradeufla.horario (turma_id, dia, hora_inicio);
CREATE INDEX IF NOT EXISTS idx_horario_sala_dia ON gradeufla.horario (sala, dia, hora_inicio) WHERE sala IS NOT NULL;

-- Extensão e Índices de Busca Textual Livre - Trigram (#69)
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS idx_turma_professor_trgm ON gradeufla.turma USING gin (professor gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_disciplina_nome_trgm ON gradeufla.disciplina USING gin (nome gin_trgm_ops);
