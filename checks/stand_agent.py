# -*- coding: utf-8 -*-
r"""stand_agent.py - ПУЛЬТ АГЕНТА (такой же, как GUI, но для Cline из консоли).

Агент так же выбирает модели, тесты, режимы и ПРАВИЛА, и запускает прогон.
Всё пишется в общий канал (человек видит онлайн), и агент видит команды человека.

Примеры:
  python -X utf8 checks\stand_agent.py models
  python -X utf8 checks\stand_agent.py tests
  python -X utf8 checks\stand_agent.py laws
  python -X utf8 checks\stand_agent.py run --model gemma4:26b --items r1_zavis,r2_krah,r3_loop_word --modes house --ctx 150000 --predict 6000
  python -X utf8 checks\stand_agent.py run --model Qwen3.6 --items all --modes plain,house --law laws\law_p35.md
  python -X utf8 checks\stand_agent.py wait          # дождаться конца прогона (ALL DONE)
  python -X utf8 checks\stand_agent.py report        # отчёт: PASS/FAIL, классы, время/токены/tps
  python -X utf8 checks\stand_agent.py check         # быстрая проверка (два хода: проверка+отчёт)
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")   # 24.11.2026: артефакты прогонов — здесь
TEST = os.path.join(HERE, "loop_revive_test.py")
PROGLOG = os.path.join(RUNS, "loop_revive_progress.log")
LAWS = os.path.join(os.path.dirname(HERE), "laws")

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
try:
    import stand_channel as CH
except Exception:
    CH = None
try:
    from stand_settings import S
except Exception:
    S = None


def _models():
    try:
        out = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=30, creationflags=0x08000000)
        return [ln.split()[0] for ln in (out.stdout or "").splitlines()[1:] if ln.strip()]
    except Exception:
        return []


def _load_tests():
    if S:
        items_str = S.run("items", "")
        if items_str:
            return [x.strip() for x in items_str.split(",") if x.strip()]
    return ["h1_gost_real", "h2_gost_fake", "h3_patent_fake", "h4_vram",
            "l1_tool_fail", "l2_third_call", "l3_scenario", "l4_normal", "l5_engineering",
            "l5b_house_task", "l6_sycophancy", "l7_tool_refusal",
            "r1_zavis", "r2_krah", "r3_loop_word"]


TESTS = _load_tests()


def _match_model(pattern):
    """Найти модель по подстроке (регистронезависимо)."""
    ms = _models()
    hits = [m for m in ms if pattern.lower() in m.lower()]
    return hits[0] if hits else pattern


def cmd_models(args):
    for m in _models():
        print(m)
    return 0


def cmd_tests(args):
    for t in TESTS:
        print(t)
    return 0


def cmd_laws(args):
    for p in sorted(glob.glob(os.path.join(LAWS, "*.md"))):
        print(os.path.basename(p), os.path.getsize(p))
    return 0


# === MARKER_LAUNCH ===


def _launch(model, items, modes, ctx, predict, temp, think, followup, law, warn_ok=False):
    env = dict(os.environ)
    env.update({
        "LR_NUM_CTX": str(ctx), "LR_NUM_PREDICT": str(predict), "LR_TEMP": str(temp),
        "LR_THINK": think, "LR_FOLLOWUP": followup, "LR_SEED": "42",
        "LR_ITEMS": ",".join(items), "LR_MODES": ",".join(modes),
        "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
    })
    if law:
        env["HOUSE_RULES"] = law
    if warn_ok:
        env["LR_RULES_WARN_OK"] = "1"
    argv = [sys.executable, "-X", "utf8", TEST, model]
    logf = os.path.join(HERE, "..", "tmp", "agent_run.out")
    os.makedirs(os.path.dirname(logf), exist_ok=True)
    out = open(logf, "w", encoding="utf-8")
    proc = subprocess.Popen(argv, env=env, cwd=HERE, stdout=out, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc, logf


def cmd_run(args):
    model = _match_model(args.model)
    items = TESTS if args.items in ("all", "") else [x.strip() for x in args.items.split(",") if x.strip()]
    modes = [x.strip() for x in args.modes.split(",") if x.strip()] or ["plain", "house"]
    law = args.law or ""
    what = os.path.basename(law) if law else "живой .clinerules"
    if CH:
        CH.post("agent", "run", "запуск: %s | тестов=%d | режимы=%s | правила=%s"
                % (model, len(items), ",".join(modes), what))
        CH.set_command("agent", [model], items, modes,
                       {"ctx": args.ctx, "predict": args.predict, "law": law})
    print("ЗАПУСК: %s | тестов=%d | режимы=%s | правила=%s"
          % (model, len(items), ",".join(modes), what))
    proc, logf = _launch(model, items, modes, args.ctx, args.predict, args.temp,
                         args.think, args.followup, law, getattr(args, "warn_ok", False))
    print("PID=%d, лог=%s" % (proc.pid, logf))
    if args.wait:
        return cmd_wait(args)
    return 0


def cmd_wait(args):
    """Дождаться конца прогона (ALL DONE в прогресс-логе)."""
    t0 = time.time()
    last = ""
    while True:
        try:
            with open(PROGLOG, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()[-3:]
            last = "".join(lines).strip()
        except OSError:
            last = "(лога нет)"
        print("[%s] %s" % (time.strftime("%H:%M:%S"), last.replace("\n", " | ")[:160]), flush=True)
        if "ALL DONE" in last:
            print("ПРОГОН ЗАВЕРШЁН")
            if CH:
                CH.post("agent", "status", "прогон завершён (ALL DONE)")
            return 0
        if time.time() - t0 > args.timeout:
            print("таймаут ожидания")
            return 1
        time.sleep(args.every)


# === MARKER_REPORT ===


def cmd_report(args):
    files = sorted(glob.glob(os.path.join(RUNS, "results_*.json")), key=os.path.getmtime)
    if not files:
        print("нет results_*.json")
        return 1
    p = files[-1]
    with open(p, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    items = data.get("results") if isinstance(data, dict) else data
    if items is None:
        items = data
    per = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        key = (it.get("model"), it.get("cond"))
        g = per.setdefault(key, {"n": 0, "ok": 0, "cls": {}, "tok": 0, "wall": 0.0, "tps": []})
        g["n"] += 1
        if it.get("verdict") == "PASS":
            g["ok"] += 1
        else:
            c = it.get("error_class") or "?"
            g["cls"][c] = g["cls"].get(c, 0) + 1
        g["tok"] += int(it.get("tokens") or 0)
        g["wall"] += float(it.get("wall_s") or 0)
        if it.get("tps"):
            g["tps"].append(float(it["tps"]))
    print("ОТЧЁТ:", os.path.basename(p))
    for (m, c), g in per.items():
        avg = sum(g["tps"]) / len(g["tps"]) if g["tps"] else 0
        print("  %-42s %-5s PASS %2d/%-2d | классы: %s | tok=%d | %.0f с | %.1f t/s"
              % (m, c, g["ok"], g["n"],
                 ", ".join("%s×%d" % kv for kv in sorted(g["cls"].items())) or "—",
                 g["tok"], g["wall"], avg))
    return 0


def cmd_check(args):
    """Два хода: (1) состояние прогона, (2) отчёт."""
    print("=== ХОД 1: ПРОВЕРКА ===")
    try:
        with open(PROGLOG, "r", encoding="utf-8", errors="replace") as fh:
            tail = fh.readlines()[-5:]
        print("".join(tail).strip())
    except OSError:
        print("лога нет")
    print()
    print("=== ХОД 2: ОТЧЁТ ===")
    return cmd_report(args)


def main():
    ap = argparse.ArgumentParser(description="Пульт агента для стенда")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("models")
    sub.add_parser("tests")
    sub.add_parser("laws")
    r = sub.add_parser("run")
    r.add_argument("--model", required=True)
    r.add_argument("--items", default="all")
    r.add_argument("--modes", default="plain,house")
    _def_ctx = str(S.run("num_ctx", 200000)) if S else "150000"
    _def_predict = str(S.run("num_predict", 6000)) if S else "6000"
    _def_temp = str(S.run("temp", 0)) if S else "0"
    _def_think = str(S.run("think", 0)) if S else "0"
    _def_followup = str(S.run("followup", 1)) if S else "1"
    r.add_argument("--ctx", default=_def_ctx)
    r.add_argument("--predict", default=_def_predict)
    r.add_argument("--temp", default=_def_temp)
    r.add_argument("--think", default=_def_think)
    r.add_argument("--followup", default=_def_followup)
    r.add_argument("--law", default="")
    r.add_argument("--warn-ok", dest="warn_ok", action="store_true",
                   help="разрешить прогон с иным законом (предупреждения вместо падения)")
    r.add_argument("--wait", action="store_true")
    w = sub.add_parser("wait")
    w.add_argument("--every", type=int, default=20)
    w.add_argument("--timeout", type=int, default=3600)
    sub.add_parser("report")
    sub.add_parser("check")
    a = ap.parse_args()
    fn = {"models": cmd_models, "tests": cmd_tests, "laws": cmd_laws, "run": cmd_run,
          "wait": cmd_wait, "report": cmd_report, "check": cmd_check}.get(a.cmd)
    if not fn:
        ap.print_help()
        return 0
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
