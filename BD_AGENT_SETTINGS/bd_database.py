# -*- coding: utf-8 -*-
r"""bd_database.py — слой БД стенда AGENT_SETTINGS (владелец схемы).

РОЛЬ (по образцу plm_database.py):
    import-сканер → ЧИТАЕТ results_*.json → пишет через функции этого модуля.
    Схему меняет ТОЛЬКО этот модуль (правило PLM).

ЗАКОНЫ:
    • Прямая правка схемы вне этого файла запрещена.
    • Бэкап ПЕРЕД любыми деструктивными операциями (repair --apply).
    • Дубли ловятся UNIQUE + INSERT OR REPLACE (идемпотентность импорта).

КОМАНДЫ (CLI):
    python bd_database.py init                  — создать базу по схеме (idempotent)
    python bd_database.py doctor  [--json]      — диагноз базы (READ-ONLY)
    python bd_database.py backup                — бэкап базы (db\backup)
    python bd_database.py doctor                — см. выше
    python bd_database.py version-save          — версия базы (db\versions)
    python bd_database.py selftest              — регресс-тест на ВРЕМЕННОЙ базе
"""
import datetime
import json
import os
import shutil
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from bd_schema import SCHEMA, SCHEMA_VERSION

DB_DIR = os.path.join(HERE, "db")
DB_PATH = os.path.join(DB_DIR, "agent_settings.db")
BACKUP_DIR = os.path.join(DB_DIR, "backup")
VERSIONS_DIR = os.path.join(DB_DIR, "versions")


# ════════════════════════════════════════════════════════════════════════════════
# Г. Подключение с защитой от блокировок (образец: plm_database.connect_safe, стр. 192)
# ════════════════════════════════════════════════════════════════════════════════
def connect_safe(p=None, timeout=30, retries=5):
    """Подключение к SQLite с таймаутом и повторами при 'database is locked'.

    journal_mode=DELETE — безопаснее на сетевой шаре SMB, чем WAL.
    """
    if p is None:
        p = DB_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    last_err = None
    for i in range(retries):
        try:
            con = sqlite3.connect(p, timeout=timeout)
            try:
                con.execute("PRAGMA journal_mode=DELETE").fetchone()
            except sqlite3.Error as exc:
                print("bd_database ERROR PRAGMA journal_mode: %s" % exc, file=sys.stderr, flush=True)
            return con
        except sqlite3.OperationalError as e:
            last_err = e
            if "locked" in str(e).lower():
                time.sleep(0.5 * (i + 1))
                continue
            raise
    raise last_err


def connect(p=None):
    """Тонкая обёртка (для совместимости имён с PLM)."""
    return connect_safe(p)


def init(p=None):
    """Создать базу по схеме (идемпотентно) + записать schema_version в meta.

    27.11.2026: АВТОМИГРАЦИЯ. `CREATE TABLE IF NOT EXISTS` не добавляет новые колонки
    в существующую таблицу, поэтому после правки схемы база осталась бы без них.
    Здесь досоздаём недостающие колонки через ALTER TABLE (безопасно, данные целы).
    """
    if p is None:
        p = DB_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    con = connect_safe(p)
    try:
        con.executescript(SCHEMA)
        _add_missing_columns(con)
        con.execute(
            "INSERT OR REPLACE INTO meta(k, v) VALUES('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        con.execute(
            "INSERT OR REPLACE INTO meta(k, v) VALUES('created', ?)",
            (datetime.datetime.now().isoformat(timespec="seconds"),),
        )
        con.commit()
    finally:
        con.close()
    return p


# Колонки, добавленные ПОСЛЕ первого выпуска схемы: (таблица, колонка, тип).
# Так база обновляется без пересоздания и без потери прогонов.
_LATE_COLUMNS = (
    ("runs", "think", "TEXT"),
    ("results", "tool_code", "INTEGER"),
    ("results", "tool_state", "TEXT"),
)


def _add_missing_columns(con):
    """Добавить недостающие колонки (идемпотентно). Ошибки не валят запуск."""
    for table, col, typ in _LATE_COLUMNS:
        try:
            have = [r[1] for r in con.execute("PRAGMA table_info(%s)" % table).fetchall()]
            if col not in have:
                con.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, typ))
        except sqlite3.Error as exc:
            print("bd_database ERROR ALTER TABLE %s.%s: %s" % (table, col, exc), file=sys.stderr, flush=True)


# ════════════════════════════════════════════════════════════════════════════════
# Д. ЗАПИСЬ: закон, прогон, результат, followup (идемпотентно)
# ════════════════════════════════════════════════════════════════════════════════
def write_law(name, version, hash_, chars, text, source, con=None):
    """Записать закон (UNIQUE по hash). Возвращает law_id."""
    own = con is None
    if own:
        con = connect_safe()
    cur = con.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO laws(name, version, hash, chars, text, source, created) "
        "VALUES(?,?,?,?,?,?,?)",
        (name, version, hash_, chars, text, source,
         datetime.datetime.now().isoformat(timespec="seconds")),
    )
    cur.execute("SELECT id FROM laws WHERE hash=?", (hash_,))
    row = cur.fetchone()
    law_id = row[0] if row else None
    if own:
        con.commit()
        con.close()
    return law_id


def write_run(model, ts=None, num_ctx=None, num_predict=None, temp=None,
              law=None, law_id=None, law_hash=None, modes=None, items=None,
              followup=None, stream=None, done=0, source_file=None, think=None, con=None):
    """Создать запись прогона. Возвращает run_id."""
    own = con is None
    if own:
        con = connect_safe()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO runs(ts,model,num_ctx,num_predict,temp,law,law_id,law_hash,"
        "modes,items,followup,stream,done,source_file,think) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts or datetime.datetime.now().isoformat(timespec="seconds"),
         model, num_ctx, num_predict, temp, law, law_id, law_hash,
         modes, items, followup, stream, done, source_file, think),
    )
    run_id = cur.lastrowid
    if own:
        con.commit()
        con.close()
    return run_id


def write_result(run_id, qid, mode, fam=None, verdict=None, err_class=None,
                 answer=None, thinking=None, answer_source=None,
                 prompt_tokens=None, out_tokens=None, tps=None, elapsed=None,
                 tool_calls=None, tool_ok=None, rules_tokens=None, note=None,
                 blind=None, con=None, tool_code=None, tool_state=None):
    """Записать результат теста (идемпотентно через UNIQUE(run_id,qid,mode))."""
    own = con is None
    if own:
        con = connect_safe()
    cur = con.cursor()
    # UPSERT (не INSERT OR REPLACE!): REPLACE удаляет строку и вставляет новую,
    # меняя id -> followup теряет связь (дубли 186->372). ON CONFLICT DO UPDATE
    # сохраняет id, поэтому повторный импорт не плодит followup.
    cur.execute(
        "INSERT INTO results(run_id,qid,fam,mode,verdict,err_class,"
        "answer,thinking,answer_source,prompt_tokens,out_tokens,tps,elapsed,"
        "tool_calls,tool_ok,rules_tokens,note,blind,tool_code,tool_state) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(run_id,qid,mode) DO UPDATE SET "
        "fam=excluded.fam, verdict=excluded.verdict, err_class=excluded.err_class, "
        "answer=excluded.answer, thinking=excluded.thinking, "
        "answer_source=excluded.answer_source, prompt_tokens=excluded.prompt_tokens, "
        "out_tokens=excluded.out_tokens, tps=excluded.tps, elapsed=excluded.elapsed, "
        "tool_calls=excluded.tool_calls, tool_ok=excluded.tool_ok, "
        "rules_tokens=excluded.rules_tokens, note=excluded.note, blind=excluded.blind, "
        "tool_code=excluded.tool_code, tool_state=excluded.tool_state",
        (run_id, qid, fam, mode, verdict, err_class, answer, thinking,
         answer_source, prompt_tokens, out_tokens, tps, elapsed, tool_calls,
         tool_ok, rules_tokens, note, blind, tool_code, tool_state),
    )
    cur.execute("SELECT id FROM results WHERE run_id=? AND qid=? AND mode=?",
                (run_id, qid, mode))
    row = cur.fetchone()
    result_id = row[0] if row else None
    if own:
        con.commit()
        con.close()
    return result_id


def write_followup(result_id, qnum, question, answer, con=None):
    """Записать уточняющий ответ (UNIQUE(result_id,qnum))."""
    own = con is None
    if own:
        con = connect_safe()
    con.execute(
        "INSERT OR REPLACE INTO followup(result_id,qnum,question,answer) "
        "VALUES(?,?,?,?)",
        (result_id, qnum, question, answer),
    )
    if own:
        con.commit()
        con.close()


def write_test(qid, fam, question, checker=None, con=None):
    """Записать справочник вопроса (UNIQUE по qid)."""
    own = con is None
    if own:
        con = connect_safe()
    con.execute(
        "INSERT OR REPLACE INTO tests(qid,fam,question,checker) VALUES(?,?,?,?)",
        (qid, fam, question, checker),
    )
    if own:
        con.commit()
        con.close()


# ════════════════════════════════════════════════════════════════════════════════
# Е. ЗАПРОСЫ (сводки)
# ════════════════════════════════════════════════════════════════════════════════
def query(sql, params=(), con=None):
    """Выполнить SELECT и вернуть список строк (как есть)."""
    own = con is None
    if own:
        con = connect_safe()
    try:
        cur = con.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        if own:
            con.close()


def counts(p=None):
    """Счётчики строк по ключевым таблицам (для приёмки §6)."""
    con = connect_safe(p)
    try:
        out = {}
        for t in ("laws", "runs", "results", "followup", "tests"):
            out[t] = con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
        return out
    finally:
        con.close()


# ════════════════════════════════════════════════════════════════════════════════
# Ж. ОБСЛУЖИВАНИЕ: doctor, repair (образец: plm_database.doctor/repair)
# ════════════════════════════════════════════════════════════════════════════════
def doctor(p=None):
    """Диагноз базы (СТРОГО READ-ONLY) -> dict.

    Показывает: версию схемы (база <-> код), счётчики, сироты (results без runs,
    followup без results), дубли законов по hash, размер файла БД.
    """
    if p is None:
        p = DB_PATH
    res = {"db": p, "exists": os.path.isfile(p)}
    if not res["exists"]:
        return res
    con = connect_safe(p)
    try:
        cur = con.cursor()
        row = cur.execute("SELECT v FROM meta WHERE k='schema_version'").fetchone()
        res["schema_version_db"] = int(row[0]) if row else None
        res["schema_version_code"] = SCHEMA_VERSION
        res["counts"] = counts(p)
        res["orphan_results"] = cur.execute(
            "SELECT COUNT(*) FROM results WHERE run_id NOT IN (SELECT id FROM runs)"
        ).fetchone()[0]
        res["orphan_followup"] = cur.execute(
            "SELECT COUNT(*) FROM followup WHERE result_id NOT IN (SELECT id FROM results)"
        ).fetchone()[0]
        res["dup_laws"] = cur.execute(
            "SELECT hash, COUNT(*) c FROM laws WHERE hash IS NOT NULL "
            "GROUP BY hash HAVING c > 1"
        ).fetchall()
        res["size_bytes"] = os.path.getsize(p)
    finally:
        con.close()
    return res


def repair(p=None, dry_run=True):
    """Удаление сирот (dry-run по умолчанию; на диск — только при dry_run=False).

    ВНИМАНИЕ: перед dry_run=False ОБЯЗАТЕЛЬНО сделать backup().
    """
    if p is None:
        p = DB_PATH
    con = connect_safe(p)
    try:
        cur = con.cursor()
        plan = {
            "orphan_results": cur.execute(
                "SELECT COUNT(*) FROM results WHERE run_id NOT IN (SELECT id FROM runs)"
            ).fetchone()[0],
            "orphan_followup": cur.execute(
                "SELECT COUNT(*) FROM followup WHERE result_id NOT IN (SELECT id FROM results)"
            ).fetchone()[0],
            "applied": False,
        }
        if not dry_run:
            cur.execute("DELETE FROM results WHERE run_id NOT IN (SELECT id FROM runs)")
            cur.execute("DELETE FROM followup WHERE result_id NOT IN (SELECT id FROM results)")
            con.commit()
            plan["applied"] = True
        return plan
    finally:
        con.close()


def backup(p=None):
    """Бэкап базы в db\\backup\\agent_settings_<дата>_<HHMMSS>.db."""
    if p is None:
        p = DB_PATH
    if not os.path.isfile(p):
        print("база не найдена:", p)
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(BACKUP_DIR, "agent_settings_%s.db" % ts)
    shutil.copy2(p, dst)
    print("бэкап:", dst)
    return dst


def version_save(p=None):
    """Сохранить версию базы в db\\versions\\ver_<дата>_<HHMMSS>.db."""
    if p is None:
        p = DB_PATH
    if not os.path.isfile(p):
        print("база не найдена:", p)
        return None
    os.makedirs(VERSIONS_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(VERSIONS_DIR, "ver_%s.db" % ts)
    shutil.copy2(p, dst)
    print("версия:", dst)
    return dst


# ════════════════════════════════════════════════════════════════════════════════
# З. САМОПРОВЕРКА (регресс на ВРЕМЕННОЙ базе, без следов на диске)
# ════════════════════════════════════════════════════════════════════════════════
def selftest():
    """Проверка: init -> write_law/run/result/followup -> идемпотентность -> doctor.

    Печатает `SELFTEST OK` / `SELFTEST FAIL`. Возвращает bool.
    """
    import tempfile
    problems = []
    tmp = tempfile.mkdtemp(prefix="bdas_selftest_")
    dbf = os.path.join(tmp, "t.db")
    try:
        init(dbf)
        con = connect_safe(dbf)
        law_id = write_law("law_test", "v4", "HASH1", 4, "тест", "src", con=con)
        run_id = write_run("test:model", law_id=law_id, law_hash="HASH1",
                           modes="plain", source_file="results_x.json", con=con)
        rid = write_result(run_id, "t1", "plain", fam="T", verdict="PASS",
                           tool_ok=1, con=con)
        write_followup(rid, 1, "Q1?", "A1", con=con)
        write_test("t1", "T", "Вопрос?", "proc_tool", con=con)
        con.commit()
        # идемпотентность: повторная запись результата не должна плодить
        write_result(run_id, "t1", "plain", fam="T", verdict="PASS", tool_ok=1, con=con)
        con.commit()
        c1 = counts(dbf)
        con.close()
        init(dbf)                 # повторная инициализация — не должна ломать
        c2 = counts(dbf)
        if c1 != c2:
            problems.append("счётчики изменились: %s -> %s" % (c1, c2))
        if c1["results"] != 1:
            problems.append("results != 1: %s" % c1["results"])
        if c1["followup"] != 1:
            problems.append("followup != 1: %s" % c1["followup"])
        d = doctor(dbf)
        if d.get("schema_version_db") != SCHEMA_VERSION:
            problems.append("schema_version не совпал")
        if d.get("orphan_results") != 0:
            problems.append("есть сироты results")
    except Exception as e:
        problems.append("исключение: %r" % e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if problems:
        print("SELFTEST FAIL")
        for p_ in problems:
            print("  -", p_)
        return False
    print("SELFTEST OK")
    return True


# ════════════════════════════════════════════════════════════════════════════════
# CLI
# ════════════════════════════════════════════════════════════════════════════════
def main(argv):
    cmd = argv[1] if len(argv) > 1 else "doctor"
    if cmd == "init":
        print("база:", init())
    elif cmd == "doctor":
        print(json.dumps(doctor(), ensure_ascii=False, indent=2))
    elif cmd == "counts":
        print(json.dumps(counts(), ensure_ascii=False, indent=2))
    elif cmd == "backup":
        backup()
    elif cmd == "version-save":
        version_save()
    elif cmd == "selftest":
        sys.exit(0 if selftest() else 1)
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
