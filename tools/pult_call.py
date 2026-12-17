# -*- coding: utf-8 -*-
"""pult_call.py - беглый вызов АПИ пульта: JSON в in\\, ответ в консоль (UTF-8, компактно).

Использование:
    '{\"cmd\":\"followup\",\"run_id\":114,\"qnum\":2}' | python pult_call.py

JSON — из STDIN (аргумент PowerShell калечит кавычки). Вывод — UTF-8, читаемо.
"""
import sys
import os
import json
import time
import uuid

IN = r"D:\AI\tools\agent_settings\pult_api\in"
OUT = r"D:\AI\tools\agent_settings\pult_api\out"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _compact(res):
    if not isinstance(res, dict):
        print(res)
        return
    if "items" in res:                       # followup: одна строка на ответ
        for it in res["items"]:
            ans = (it.get("answer", "") or "").replace("\n", " ").strip()
            print("%-20s %-16s %-4s q%s | %s" % (
                it.get("model", ""), it.get("qid", ""), it.get("verdict", ""),
                it.get("qnum", ""), ans))
        return
    if "runs" in res:                        # runs: id ts model ok/n
        for r in res["runs"]:
            print("%4s %s %-22s %s/%s" % (
                r.get("id"), (r.get("ts") or "")[:19], r.get("model"),
                r.get("ok"), r.get("n")))
        return
    if "classes" in res:                     # classes: run N: A:7 U:4 ...
        print("run %s: %s" % (res.get("run_id"), " ".join(
            "%s:%s" % (c.get("err_class"), c.get("c")) for c in res["classes"])))
        return
    if res.get("cmd") == "ping":
        print("ping ok: %s" % res.get("version"))
        return
    print(json.dumps(res, ensure_ascii=False))


def main():
    if not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
    else:
        raw = sys.argv[1] if len(sys.argv) > 1 else '{"cmd":"ping"}'
    try:
        wait = float(sys.argv[1])
    except Exception:
        wait = 6.0
    try:
        json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        print("BAD JSON: %s" % exc)
        return 2
    name = "_call_%s.json" % uuid.uuid4().hex[:8]
    with open(os.path.join(IN, name), "w", encoding="utf-8") as fh:
        fh.write(raw)
    dst = os.path.join(OUT, name)
    deadline = time.time() + wait
    while not os.path.isfile(dst) and time.time() < deadline:
        time.sleep(0.5)          # ждём ПОЯВЛЕНИЯ ответа (а не «тикаем» вслепую)
    if not os.path.isfile(dst):
        print("NO RESPONSE in %ss (%s)" % (wait, dst))
        return 1
    with open(dst, encoding="utf-8") as fh:
        data = fh.read()
    try:
        _compact(json.loads(data))
    except Exception:
        print(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
