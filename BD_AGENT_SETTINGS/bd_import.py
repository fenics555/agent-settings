# -*- coding: utf-8 -*-
r"""bd_import.py — импорт прогонов стенда AGENT_SETTINGS в единую базу.

ЧИТАЕТ:  D:\AI\tools\agent_settings\checks\runs\results_*.json  (27 файлов, 273 записи)
ПИШЕТ:   D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\db\agent_settings.db

Правила (по эстафете §4 ШАГ 2):
  * 1 файл = 1 запись в `runs` (ts из имени файла, source_file = имя)
  * каждый результат = 1 строка в `results`; поле JSON `cond` -> колонка `mode`
  * `followup` в JSON — массив строк -> строки в `followup` (qnum, answer)
  * идемпотентность: INSERT OR REPLACE (UNIQUE(run_id,qid,mode))
  * сверка: после импорта ожидается 273 строки в `results`

ЗАПУСК:
    python -X utf8 bd_import.py            # импорт + сверка
    python -X utf8 bd_import.py --dry-run  # только посчитать, без записи
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bd_database as db  # noqa: E402

RUNS_DIR = r"D:\AI\tools\agent_settings\checks\runs"
# Ожидание НЕ хардкодить: считаем из факта (число записей в JSON = 475 на 26.11.2026,
# было 273 на 25.11). Хардкод 273 давал ложное «РАСХОЖДЕНИЕ» после новых прогонов.
EXPECTED_RESULTS = None  # None = сверять с числом прочитанных записей


def parse_ts(filename):
    """results_20261125_170345_ck5.json -> 2026-11-25T17:03:45"""
    m = re.search(r"results_(\d{8})_(\d{6})", filename)
    if not m:
        return None
    d, t = m.group(1), m.group(2)
    return "%s-%s-%sT%s:%s:%s" % (d[0:4], d[4:6], d[6:8], t[0:2], t[2:4], t[4:6])


def _s(v):
    """Значение -> строка или None (для полей БД)."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def import_file(path, con, dry_run=False):
    """Импортировать один JSON-файл. Возвращает (run_id, n_results)."""
    name = os.path.basename(path)
    with open(path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    if not isinstance(rows, list):
        rows = [rows]

    model = None
    for r in rows:
        if r.get("model"):
            model = r["model"]
            break

    if dry_run:
        return None, len(rows)

    # 27.11.2026: ПРОПУСК ДУБЛЯ, если прогон УЖЕ записан движком напрямую (source_file='live:<stamp>').
    # Движок (loop_revive_test.py) пишет в БД построчно с source_file='live:20261127_091035'.
    # Импорт того же файла results_20261127_091035_ck5.json дал бы ДУБЛЬ -> пропускаем.
    m = re.search(r"results_(\d{8}_\d{6})", name)
    if m:
        live_src = "live:%s" % m.group(1)
        if con.execute("SELECT id FROM runs WHERE source_file=? LIMIT 1", (live_src,)).fetchone():
            return None, 0

    # ИДЕМПОТЕНТНОСТЬ: у runs нет UNIQUE(source_file) — ищем существующий прогон.
    # Повторный импорт переиспользует run_id, а не плодит дубли (273 -> 546).
    cur = con.execute("SELECT id FROM runs WHERE source_file=? ORDER BY id LIMIT 1",
                      (name,))
    row = cur.fetchone()
    if row:
        run_id = row[0]
    else:
        run_id = db.write_run(
            model=model or "unknown",
            ts=parse_ts(name),
            source_file=name,
            items=len(rows),
            con=con,
        )

    n = 0
    for r in rows:
        qid = r.get("qid")
        if not qid:
            continue
        mode = r.get("cond") or r.get("mode") or "unknown"
        rid = db.write_result(
            run_id=run_id,
            qid=qid,
            mode=mode,
            fam=r.get("fam"),
            verdict=r.get("verdict"),
            err_class=r.get("error_class"),
            answer=r.get("answer"),
            thinking=r.get("thinking"),
            answer_source=r.get("answer_source"),
            prompt_tokens=r.get("prompt_tokens"),
            out_tokens=r.get("tokens"),
            tps=r.get("tps"),
            elapsed=r.get("wall_s"),
            tool_calls=_s(r.get("tool_calls")),
            rules_tokens=r.get("rules_tokens"),
            note=r.get("note") or r.get("error_text"),
            blind=r.get("blind"),
            con=con,
        )
        n += 1

        # followup — массив строк (["нет","нет"]) или список объектов
        fu = r.get("followup")
        if fu and isinstance(fu, list):
            for i, item in enumerate(fu, 1):
                if isinstance(item, dict):
                    db.write_followup(rid, i, item.get("q"), item.get("a"), con=con)
                elif item:
                    db.write_followup(rid, i, None, str(item), con=con)

    return run_id, n


def main(argv):
    dry_run = "--dry-run" in argv
    files = sorted(glob.glob(os.path.join(RUNS_DIR, "results_*.json")))
    if not files:
        print("НЕТ ФАЙЛОВ:", RUNS_DIR)
        return 1

    con = None if dry_run else db.connect_safe()
    total = 0
    try:
        for path in files:
            run_id, n = import_file(path, con, dry_run=dry_run)
            total += n
            print("%-45s %3d  %s" % (os.path.basename(path), n,
                                     "dry" if dry_run else "run_id=%s" % run_id))
        if not dry_run:
            con.commit()
    finally:
        if con is not None:
            con.close()

    print("-" * 60)
    print("ФАЙЛОВ: %d   ЗАПИСЕЙ: %d" % (len(files), total))
    if dry_run:
        print("DRY-RUN: на диск ничего не записано")
        return 0

    c = db.counts()
    print("В БАЗЕ:", c)
    # 26.11.2026: сверяем с числом ПРОЧИТАННЫХ записей (total), а не с хардкодом.
    expect = EXPECTED_RESULTS if EXPECTED_RESULTS is not None else total
    ok = c.get("results") == expect
    print("СВЕРКА results: в базе %d / ожидалось %d -> %s"
          % (c.get("results", 0), expect, "OK" if ok else "РАСХОЖДЕНИЕ"))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
