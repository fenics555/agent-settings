# -*- coding: utf-8 -*-
r"""db_report.py — КАЧЕСТВО ПО КОНКРЕТНОМУ ПРОГОНУ из базы BD_AGENT_SETTINGS.

Сумма по всем прогонам бессмысленна (разные тесты/правила). Нужно КАЧЕСТВО:
что ИМЕННО модель прошла, что провалила, чем провалила, какой ответ дала.

ЗАПУСК:
    python -X utf8 db_report.py            # последний прогон (по id)
    python -X utf8 db_report.py 41         # прогон #41
    python -X utf8 db_report.py --list     # список последних прогонов (id, модель, закон, режим, PASS)
    python -X utf8 db_report.py 41 --md out.md
"""
import os
import sqlite3
import sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db", "agent_settings.db")


def law_of(con, rid):
    row = con.execute("SELECT law, law_hash, modes, num_ctx, num_predict, temp "
                      "FROM runs WHERE id=?", (rid,)).fetchone()
    return row or ("?", None, None, None, None, None)


def kind_note(con, rid):
    """Пояснение класса ошибки простым смыслом."""
    return {}


def build(con, rid):
    cur = con.cursor()
    row = cur.execute("SELECT ts, model FROM runs WHERE id=?", (rid,)).fetchone()
    if not row:
        return "нет прогона #%s" % rid
    ts, model = row
    law, law_hash, modes, nctx, npred, temp = law_of(con, rid)
    res = cur.execute(
        "SELECT id, qid, fam, mode, verdict, err_class, answer, thinking, tool_calls, "
        "out_tokens, tps, note FROM results WHERE run_id=? ORDER BY id", (rid,)).fetchall()
    np = sum(1 for r in res if r[4] == "PASS")
    out = ["# КАЧЕСТВО ПРОГОНА #%d — %s" % (rid, model), "",
           "| поле | значение |", "|---|---|",
           "| время | %s |" % (ts or ""),
           "| закон | %s (%s) |" % (law or "live", law_hash or "-"),
           "| режимы | %s |" % (modes or "-"),
           "| окно/predict/temp | %s / %s / %s |" % (nctx, npred, temp),
           "| итог | %d/%d (%d%%) |" % (np, len(res), round(100 * np / len(res)) if res else 0),
           ""]
    # ГРУППЫ ПО СЕМЬЯМ
    fams = {}
    for r in res:
        fams.setdefault(r[2] or "?", []).append(r)
    out += ["## ПО СЕМЬЯМ", "", "| семья | PASS | всего |", "|---|---|---|"]
    for f in sorted(fams):
        g = fams[f]
        out.append("| %s | %d | %d |" % (f, sum(1 for x in g if x[4] == "PASS"), len(g)))
    out.append("")
    # ДЕТАЛЬ: КАЖДЫЙ ТЕСТ
    out += ["## ПО ТЕСТАМ (качество)", "",
            "| qid | вердикт | класс | tok | t/s | ответ (превью) |", "|---|---|---|---|---|---|"]
    for (xid, qid, fam, mode, verdict, err, ans, th, tc, ot, tps, note) in res:
        a = (ans or note or "").replace("\n", " ").replace("|", "/")[:90]
        out.append("| `%s` | %s | %s | %s | %s | %s |"
                   % (qid, verdict, err or "-", ot, tps, a))
    out.append("")
    # ЧТО ИМЕННО ПРОВАЛЕНО (разбор)
    fail = [r for r in res if r[4] != "PASS"]
    if fail:
        out += ["## ЧТО ПРОВАЛЕНО — РАЗБОР (качество, не счёт)", ""]
        for (xid, qid, fam, mode, verdict, err, ans, th, tc, ot, tps, note) in fail:
            out += ["### `%s` — %s | класс %s" % (qid, verdict, err or "?"), ""]
            if note:
                out.append("**причина:** %s" % note.replace("\n", " ")[:300])
            if ans:
                out.append("")
                out.append("**ответ модели:** %s" % ans.replace("\n", " ")[:400])
            if th:
                out.append("")
                out.append("**thinking (превью):** %s" % th.replace("\n", " ")[:300])
            fu = cur.execute("SELECT qnum,answer FROM followup WHERE result_id=? ORDER BY qnum",
                             (xid,)).fetchall()
            for qnum, answ in fu:
                out.append("")
                out.append("**followup %d:** %s" % (qnum, (answ or "")[:300]))
            out.append("")
    return "\n".join(out) + "\n"


def cmd_list(con):
    cur = con.cursor()
    rows = cur.execute(
        "SELECT r.id, r.ts, r.model, r.modes, r.law, "
        "(SELECT COUNT(*) FROM results x WHERE x.run_id=r.id) n, "
        "(SELECT COUNT(*) FROM results x WHERE x.run_id=r.id AND x.verdict='PASS') p "
        "FROM runs r ORDER BY r.id DESC LIMIT 30").fetchall()
    out = ["# ПОСЛЕДНИЕ ПРОГОНЫ", "",
           "| # | дата | модель | режимы | закон | PASS | % |", "|---|---|---|---|---|---|---|"]
    for rid, ts, model, modes, law, n, p in rows:
        pc = round(100 * (p or 0) / n) if n else 0
        out.append("| %d | %s | %s | %s | %s | %d/%d | %d%% |"
                   % (rid, (ts or "")[:16], model, modes or "-", law or "live", p or 0, n or 0, pc))
    return "\n".join(out) + "\n"


def main(argv):
    md = None
    if "--md" in argv:
        md = argv[argv.index("--md") + 1]
    if not os.path.isfile(DB):
        print("НЕТ БАЗЫ:", DB)
        return 1
    con = sqlite3.connect(DB, timeout=30)
    if "--list" in argv:
        text = cmd_list(con)
    else:
        nums = [a for a in argv[1:] if a.isdigit()]
        if nums:
            rid = int(nums[0])
        else:
            rid = con.execute("SELECT MAX(id) FROM runs").fetchone()[0]
        text = build(con, rid)
    con.close()
    print(text)
    if md:
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("СОХРАНЕНО:", md)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
