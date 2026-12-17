# -*- coding: utf-8 -*-
r"""db_summary.py — СВОДКА ПРОГОНОВ из единой базы BD_AGENT_SETTINGS.

Показывает по КАЖДОМУ прогону: дата, модель, режимы, закон, PASS/FAIL, классы ошибок.
Плюс сводный рейтинг по моделям (лучший/средний PASS).

ЗАПУСК:
    python -X utf8 db_summary.py                # все прогоны (таблица)
    python -X utf8 db_summary.py --last 10      # только последние 10
    python -X utf8 db_summary.py --md out.md    # сохранить в .md
    python -X utf8 db_summary.py --backfill     # заполнить modes в runs из results
"""
import os
import sqlite3
import sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db", "agent_settings.db")


def backfill(con):
    """Заполнить runs.modes из results.mode (старый импорт не писал режимы)."""
    cur = con.cursor()
    runs = cur.execute("SELECT id FROM runs").fetchall()
    n = 0
    for (rid,) in runs:
        modes = [r[0] for r in cur.execute(
            "SELECT DISTINCT mode FROM results WHERE run_id=? AND mode IS NOT NULL ORDER BY mode",
            (rid,)).fetchall()]
        if modes:
            cur.execute("UPDATE runs SET modes=? WHERE id=?", (",".join(modes), rid))
            n += 1
    con.commit()
    print("backfill: режимы проставлены для %d прогонов" % n)


def rows(con, last=None):
    cur = con.cursor()
    q = ("SELECT r.id, r.ts, r.model, r.modes, r.law, "
         "(SELECT COUNT(*) FROM results x WHERE x.run_id=r.id) n, "
         "(SELECT COUNT(*) FROM results x WHERE x.run_id=r.id AND x.verdict='PASS') p "
         "FROM runs r ORDER BY r.id DESC")
    if last:
        q += " LIMIT %d" % last
    return cur.execute(q).fetchall()


def classes(con, rid):
    cur = con.cursor()
    cl = cur.execute("SELECT err_class, COUNT(*) FROM results WHERE run_id=? "
                     "AND verdict!='PASS' GROUP BY err_class ORDER BY 2 DESC", (rid,)).fetchall()
    return ", ".join("%s×%d" % (c or "?", n) for c, n in cl) or "-"


def build(con, last):
    out = ["# СВОДКА ПРОГОНОВ (база BD_AGENT_SETTINGS)", "",
           "| # | дата | модель | режимы | закон | PASS | классы |", "|---|---|---|---|---|---|---|"]
    for rid, ts, model, modes, law, n, p in rows(con, last):
        out.append("| %d | %s | %s | %s | %s | %d/%d | %s |"
                   % (rid, (ts or "")[:16], model, modes or "-", law or "live",
                      p or 0, n or 0, classes(con, rid)))
    # рейтинг по моделям
    best = {}
    for rid, ts, model, modes, law, n, p in rows(con):
        if not n:
            continue
        d = best.setdefault(model, {"n": 0, "p": 0, "cnt": 0})
        d["p"] += (p or 0)
        d["n"] += n
        d["cnt"] += 1
    out += ["", "## РЕЙТИНГ ПО МОДЕЛЯМ (сумма по всем прогонам)", "",
            "| модель | прогонов | PASS всего |", "|---|---|---|"]
    for m, d in sorted(best.items(), key=lambda x: -x[1]["p"]):
        out.append("| %s | %d | %d/%d |" % (m, d["cnt"], d["p"], d["n"]))
    return "\n".join(out) + "\n"


def main(argv):
    last = None
    md = None
    if "--last" in argv:
        last = int(argv[argv.index("--last") + 1])
    if "--md" in argv:
        md = argv[argv.index("--md") + 1]
    if not os.path.isfile(DB):
        print("НЕТ БАЗЫ:", DB)
        return 1
    con = sqlite3.connect(DB, timeout=30)
    if "--backfill" in argv:
        backfill(con)
    text = build(con, last)
    con.close()
    print(text)
    if md:
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("СОХРАНЕНО:", md)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
