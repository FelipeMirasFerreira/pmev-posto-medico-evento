-- =====================================================================
-- PMEV - Posto Medico de Evento
-- Banco relacional SQLite (arquivo unico em data/posto_medico.db)
--
-- Regra do projeto: nenhuma consulta usa ORDER BY. A ordem e reconstruida
-- na aplicacao pelos algoritmos de ordenacao manuais (app/algoritmos).
-- O "id" AUTOINCREMENT e monotonico e serve como numero de sequencia
-- para reconstruir Fila, Pilha e Lista Dupla ao iniciar o sistema.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- Cada atendimento do posto medico
CREATE TABLE IF NOT EXISTS ocorrencias (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,   -- ordem de chegada (FIFO)
    nome           TEXT    NOT NULL,
    idade          INTEGER NOT NULL CHECK (idade BETWEEN 0 AND 130),
    perfil         TEXT    NOT NULL,                    -- PUBLICO, STAFF, EQUIPE, PILOTO, IMPRENSA
    setor          TEXT    NOT NULL,                    -- local onde ocorreu
    queixa         TEXT    NOT NULL,
    classificacao  TEXT    NOT NULL CHECK (classificacao IN
                       ('VERMELHO','LARANJA','AMARELO','VERDE','AZUL')),
    status         TEXT    NOT NULL DEFAULT 'AGUARDANDO' CHECK (status IN
                       ('AGUARDANDO','EM_ATENDIMENTO','FINALIZADA')),
    leito          INTEGER,                             -- indice no Vetor de leitos
    desfecho       TEXT CHECK (desfecho IS NULL OR desfecho IN
                       ('ALTA','REMOCAO','RECUSA','OBITO')),
    hora_entrada   TEXT    NOT NULL,                    -- ISO 8601
    hora_chamada   TEXT,
    hora_saida     TEXT
);

-- Nos da Linha do Tempo (Lista Duplamente Encadeada) de cada ocorrencia
CREATE TABLE IF NOT EXISTS eventos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,  -- ordem cronologica dos nos
    ocorrencia_id   INTEGER NOT NULL REFERENCES ocorrencias(id) ON DELETE CASCADE,
    tipo            TEXT    NOT NULL,                   -- ABERTURA, CHAMADA, EVOLUCAO, MEDICACAO, DESFECHO
    descricao       TEXT    NOT NULL,
    hora            TEXT    NOT NULL
);

-- Pilha de acoes (auditoria / desfazer) persistida
CREATE TABLE IF NOT EXISTS acoes (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,          -- ordem de empilhamento
    tipo    TEXT NOT NULL,                              -- REGISTRAR, CHAMAR, EVOLUIR, FINALIZAR
    dados   TEXT NOT NULL,                              -- JSON com o necessario para reverter
    hora    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_eventos_ocorrencia ON eventos (ocorrencia_id);
CREATE INDEX IF NOT EXISTS idx_ocorrencias_status ON ocorrencias (status);
