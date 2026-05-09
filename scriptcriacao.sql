CREATE SCHEMA IF NOT EXISTS gradeufla;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'tipo_disciplina' AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'gradeufla')) THEN
        CREATE TYPE gradeufla.tipo_disciplina AS ENUM ('OBRIGATORIA', 'ELETIVA', 'OPTATIVA');
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'dia_semana' AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'gradeufla')) THEN
        CREATE TYPE gradeufla.dia_semana AS ENUM ('DOMINGO', 'SEGUNDA', 'TERCA', 'QUARTA', 'QUINTA', 'SEXTA', 'SABADO');
    END IF;
END $$;


CREATE TABLE IF NOT EXISTS gradeufla.curso (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nome VARCHAR(100) NOT NULL,
  codigo VARCHAR(20) UNIQUE,
  creditos_totais INT DEFAULT 0 CHECK (creditos_totais >= 0)
  matriz_curricular VARCHAR(6) NOT NULL
  num_semestre INT NOT NULL
);

CREATE TABLE IF NOT EXISTS gradeufla.disciplina (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nome VARCHAR(100) NOT NULL,
  creditos INT NOT NULL CHECK (creditos > 0),
  tipo gradeufla.tipo_disciplina DEFAULT 'OBRIGATORIA'
);

CREATE TABLE IF NOT EXISTS gradeufla.pre_requisito (
  disciplina_id INT NOT NULL,
  disciplina_requisito_id INT NOT NULL,
  PRIMARY KEY (disciplina_id, disciplina_requisito_id),
  CONSTRAINT fk_disciplina_principal FOREIGN KEY (disciplina_id)
    REFERENCES gradeufla.disciplina (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_disciplina_dep FOREIGN KEY (disciplina_requisito_id)
    REFERENCES gradeufla.disciplina (id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS gradeufla.turma (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  professor VARCHAR(100),
  vagas INT CHECK (vagas >= 0),
  periodo_letivo VARCHAR(10) NOT NULL,
  disciplina_id INT NOT NULL,
  CONSTRAINT fk_turma_disciplina FOREIGN KEY (disciplina_id)
    REFERENCES gradeufla.disciplina (id) ON DELETE CASCADE ON UPDATE CASCADE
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
  email VARCHAR(100) UNIQUE
);


CREATE TABLE IF NOT EXISTS gradeufla.log (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  acao VARCHAR(100) NOT NULL,         
  entidade VARCHAR(45) NOT NULL,
  entidade_id INT,                     
  observacao TEXT, 
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  admin_id INT,
  CONSTRAINT fk_log_admin FOREIGN KEY (admin_id)
    REFERENCES gradeufla.admin (id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
);

-- 10. Tabela disciplina_curso
CREATE TABLE IF NOT EXISTS gradeufla.disciplina_curso (
  disciplina_id INT NOT NULL,
  curso_id INT NOT NULL,
  progresso_necessario DECIMAL(5,2) DEFAULT 0 CHECK (progresso_necessario BETWEEN 0 AND 100),
  semestre_sugerido INT CHECK (semestre_sugerido > 0),
  subgrupo VARCHAR(45),
  PRIMARY KEY (disciplina_id, curso_id),
  CONSTRAINT fk_disciplina_curso_disciplina FOREIGN KEY (disciplina_id)
    REFERENCES gradeufla.disciplina (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_disciplina_curso_curso FOREIGN KEY (curso_id)
    REFERENCES gradeufla.curso (id) ON DELETE CASCADE ON UPDATE CASCADE
);
