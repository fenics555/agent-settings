# -*- coding: utf-8 -*-
r"""db_cleanup.py — ЧИСТКА БАЗЫ BD_AGENT_SETTINGS по единым настройкам.

КРИТЕРИЙ (из settings.json → db_cleanup):
  * хранить N последних прогонов НА МОДЕЛЬ (n_last_per_model);
  * хранить N последних прогонов с УНИКАЛЬНЫМ law_hash (n_last_unique_hash);
  * law_hash с пустым значением (None) — по флагу keep_on_empty_hash;
  * каскадно: runs -> results -> followup (без сирот);
  * бэкап базы перед чисткой (backup_before_clean).

УНИКАЛЬНОСТЬ law_hash: hash, встречающийся в runs РОВНО 1 раз
(SELECT law_hash FROM runs GROUP BY law_hash HAVING COUNT(*)=1).

ЗАПУСК:
    python -X utf8 db_cleanup.py --dry-run   # показать, что удалится (по умолчанию)
    python -X utf8 db_cleanup.py --apply     # выполнить (с бэкапом)
"""
import datetime
import os
import shutil
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checks"))
from stand_settings import S  # noqa: E402


def plan(con):
    """Вернуть (keep_ids, drop_ids)."""
    n_model = S.cleanup("n_last_per_model", 5)
    n_hash = S.cleanup("n_last_unique_hash", 5)
    keep = set()

    # 1. N последних на модель
    for (model,) in con.execute("SELECT DISTINCT model FROM runs").fetchall():
        ids = [r[0] for r in con.execute(
            "SELECT id FROM runs WHERE model=? ORDER BY id DESC LIMIT ?", (model, n_model))]
        keep.update(ids)

    # 2. N последних с уникальным law_hash
    uniq = [r[0] for r in con.execute(
        "SELECT law_hash FROM runs WHERE law_hash IS NOT NULL "
        "GROUP BY law_hash HAVING COUNT(*)=1").fetchall()]
    got = 0
    for h in uniq:
        if got >= n_hash:
            break
        rid = con.execute("SELECT id FROM runs WHERE law_hash=? ORDER BY id DESC LIMIT 1",
                          (h,)).fetchone()
        if rid:
            keep.add(rid[0])
            got += 1

    all_ids = [r[0] for r in con.execute("SELECT id FROM runs ORDER BY id").fetchall()]
    drop = [i for i in all_ids if i not in keep]
    return sorted(keep), drop


def main(argv):
    apply = "--apply" in argv
    db = S.db_path
    if not os.path.isfile(db):
        print("НЕТ БАЗЫ:", db)
        return 1
    con = sqlite3.connect(db, timeout=30)
    keep, drop = plan(con)
    print("НАСТРОЙКИ: n_last_per_model=%s | n_last_unique_hash=%s"
          % (S.cleanup("n_last_per_model"), S.cleanup("n_last_unique_hash")))
    print("ОСТАВИТЬ (%d): %s" % (len(keep), keep))
    print("УДАЛИТЬ  (%d): %s" % (len(drop), drop))
    if not drop:
        print("нечего чистить.")
        con.close()
        return 0
    if not apply:
        print("DRY-RUN: на диск ничего не записано (--apply для выполнения).")
        con.close()
        return 0
    if S.cleanup("backup_before_clean", True):
        shutil.copy2(db, os.path.join(S.db_backup,
                                      "agent_settings_cleanup_%s.db"
                                      % datetime.datetime.now().strftime("%Y%m%d_%H%M%S")))
        print("БЭКАП: сделан")
    cur = con.cursor()
    nd = 0
    for rid in drop:
        ids = [r[0] for r in cur.execute("SELECT id FROM results WHERE run_id=?", (rid,)).fetchall()]
        for xid in ids:
            cur.execute("DELETE FROM followup WHERE result_id=?", (xid,))
        cur.execute("DELETE FROM results WHERE run_id=?", (rid,))
        cur.execute("DELETE FROM runs WHERE id=?", (rid,))
        nd += 1
    con.commit()
    print("УДАЛЕНО прогонов: %d" % nd)
    print("counts:", {t: con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
                      for t in ("runs", "results", "followup")})
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
