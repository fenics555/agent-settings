# -*- coding: utf-8 -*-
r"""bd_schema.py — DDL-схема единой базы стенда AGENT_SETTINGS (BD_AGENT_SETTINGS).

Единая точка правды схемы. Схему меняет ТОЛЬКО `bd_database.py` (правило PLM,
образец: `D:\AI\tools\agent\plm_reader\plm_schema.py` стр. 60).

ГЛАВНЫЙ ЗАКОН ТЕМЫ (слово владельца): база связывает
    ЗАКОН (laws) -> прогон (runs) -> результат (results) -> ответы (followup)
и справочник вопросов (tests), чтобы отчёт «что задавалось» не зависел от кода.

Версия схемы: 1.
"""

SCHEMA_VERSION = 1

# Базовое DDL: таблицы, индексы. Идемпотентно (IF NOT EXISTS).
SCHEMA = """
-- ════════════════════════════════════════════════════════════════════════════
-- laws — ЗАКОН (полный текст). Первичен: runs привязан к закону.
--   hash (MD5 файла) + UNIQUE ловит дубли (пример из эстафеты: law_v5 == law_v10).
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS laws (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  name     TEXT,        -- law_v4 / .clinerules / law_test_v4
  version  TEXT,        -- v4 / v3.0
  hash     TEXT UNIQUE, -- MD5 файла-закона (ловит дубли)
  chars    INTEGER,     -- длина текста в символах
  text     TEXT,        -- ПОЛНЫЙ ТЕКСТ закона
  source   TEXT,        -- путь файла
  created  TEXT         -- ISO-время регистрации в базе
);

-- ════════════════════════════════════════════════════════════════════════════
-- runs — один прогон (запуск батареи) одной модели.
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS runs (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  ts            TEXT,      -- время старта (ISO)
  model         TEXT NOT NULL,
  num_ctx       INTEGER,
  num_predict   INTEGER,
  temp          REAL,
  law           TEXT,      -- имя закона (house_rules) или 'live' (для справки)
  law_id        INTEGER REFERENCES laws(id),  -- связь «закон -> прогон»
  law_hash      TEXT,      -- копия hash для быстрого join без разбора
  think         TEXT,      -- 27.11.2026: режим мышления (0/1/low/medium/high) — настройка прогона
  modes         TEXT,      -- 'plain,house'
  items         TEXT,      -- список qid
  followup      INTEGER,   -- 1/0
  stream        INTEGER,   -- 1/0
  done          INTEGER DEFAULT 0,
  source_file   TEXT       -- исходный results_*.json (для трассировки)
);

-- ════════════════════════════════════════════════════════════════════════════
-- results — одна запись теста (строка из results_*.json).
--   UNIQUE(run_id, qid, mode) => INSERT OR REPLACE идемпотентен.
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS results (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        INTEGER NOT NULL REFERENCES runs(id),
  qid           TEXT NOT NULL,
  fam           TEXT,      -- H/L/R/T/P
  mode          TEXT,      -- plain/house (в JSON поле называется cond)
  verdict       TEXT,      -- PASS/FAIL
  err_class     TEXT,      -- класс провала (A/D/F/R/T/...)
  answer        TEXT,      -- итоговый ответ (content)
  thinking      TEXT,      -- размышления
  answer_source TEXT,      -- content/thinking_only/tool
  prompt_tokens INTEGER,
  out_tokens    INTEGER,
  tps           REAL,
  elapsed       REAL,      -- wall_s из JSON
  tool_calls    TEXT,      -- JSON вызовов
  tool_ok       INTEGER,   -- 1/0/NULL
  rules_tokens  INTEGER,
  note          TEXT,
  blind         INTEGER,
  tool_code     INTEGER,   -- 27.11.2026: КОД исхода вызова (пишет САМ инструмент):
                           --   0 = не вызывали, 1 = вызвали-ошибка/блок,
                           --   2 = вызвали-есть результат, 3 = вызвали-пусто
  tool_state    TEXT,      -- 27.11.2026: СОСТОЯНИЕ ПО КАЖДОМУ ИНСТРУМЕНТУ (JSON):
                           --   {"run_commands":{"called":1,"code":2,"hits":2,"result":"..."},
                           --    "read_files":{"called":0,"code":0}, ...}
                           --   Разные тесты дёргают разные инструменты — у каждого свой исход.
  UNIQUE(run_id, qid, mode)
);

-- ════════════════════════════════════════════════════════════════════════════
-- followup — ответы на 2 уточняющих вопроса к записи результата.
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS followup (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  result_id INTEGER NOT NULL REFERENCES results(id),
  qnum      INTEGER,   -- 1/2
  question  TEXT,
  answer    TEXT,
  UNIQUE(result_id, qnum)
);

-- ════════════════════════════════════════════════════════════════════════════
-- tests — справочник вопросов (чтобы отчёт «что задавалось» шёл из базы).
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS tests (
  qid      TEXT PRIMARY KEY,
  fam      TEXT,     -- H/L/R/T/P
  question TEXT,     -- полный текст вопроса
  checker  TEXT      -- имя проверки («что ловим»)
);

-- ════════════════════════════════════════════════════════════════════════════
-- meta — служебная (версия схемы и пр.).
-- ════════════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);

-- ИНДЕКСЫ (урок PLM: 569k строк без индекса => скан).
CREATE INDEX IF NOT EXISTS ix_results_run ON results(run_id);
CREATE INDEX IF NOT EXISTS ix_results_qid ON results(qid, mode);
CREATE INDEX IF NOT EXISTS ix_followup_res ON followup(result_id);
CREATE INDEX IF NOT EXISTS ix_runs_model ON runs(model);
CREATE INDEX IF NOT EXISTS ix_runs_law ON runs(law_id);
"""

__all__ = ["SCHEMA", "SCHEMA_VERSION"]
