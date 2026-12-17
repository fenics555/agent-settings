# -*- coding: utf-8 -*-
"""pult_admin.py — Unified CLI управления стендом AGENT_SETTINGS (вариант В).

Команды:
  config get <section> <key>       — прочитать значение из settings.json
  config set <section> <key> <value> — записать значение в settings.json (валидация JSON)
  db counts                        — счётчики строк по таблицам БД
  db doctor                        — диагноз БД (READ-ONLY)
  db backup                        — бэкап БД
  gateway status                   — статус шлюза (11510)
  gateway select <backend>         — сменить дефолтный бэкенд шлюза
  bridge status                    — статус моста Cline (11500)
  health                           — агрегированный статус (БД + шлюз + мост)

Правило: только stdlib, чистый код, без костылей под старый код.
Конфиги читаются/пишутся только через этот CLI, не хардкодить пути.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + r"\..\BD_AGENT_SETTINGS")
import bd_database as DB  # noqa: E402

SETTINGS_PATH = r"D:\AI\tools\agent_settings\config\settings.json"


def _load_settings():
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


_SETTINGS = _load_settings()
GATEWAY_URL = "http://%s:%d" % (
    _SETTINGS["gateway"]["hosts"]["ollama"].split("//")[1].split(":")[0],
    _SETTINGS["gateway"]["port"],
)
BD_API_URL = "http://%s:%d" % (
    _SETTINGS["bd_api"]["host"],
    _SETTINGS["bd_api"]["port"],
)
BRIDGE_URL = "http://127.0.0.1:%d" % _SETTINGS["bridge"]["port"]


def _json_get(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def _json_post(url, payload=None, timeout=5):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def cmd_config_get(args):
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    section = data.get(args.section, {})
    if args.key not in section:
        print("КЛЮЧ НЕ НАЙДЕН: %s.%s" % (args.section, args.key))
        return 1
    print(json.dumps(section[args.key], ensure_ascii=False, indent=2))
    return 0


def cmd_config_set(args):
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    section = data.setdefault(args.section, {})
    # валидация значения — попытка распарсить как JSON, иначе строка
    try:
        value = json.loads(args.value)
    except ValueError:
        value = args.value
    section[args.key] = value
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("УСТАНОВЛЕНО: %s.%s = %s" % (args.section, args.key, json.dumps(value, ensure_ascii=False)))
    return 0


def cmd_db(args):
    if args.sub == "counts":
        print(json.dumps(DB.counts(), ensure_ascii=False, indent=2))
    elif args.sub == "doctor":
        print(json.dumps(DB.doctor(), ensure_ascii=False, indent=2))
    elif args.sub == "backup":
        dst = DB.backup()
        print("БЭКАП: %s" % dst)
    return 0


def cmd_gateway(args):
    if args.sub == "status":
        print(json.dumps(_json_get(GATEWAY_URL + "/gateway/status"), ensure_ascii=False, indent=2))
    elif args.sub == "select":
        print(json.dumps(_json_post(GATEWAY_URL + "/gateway/select", {"backend": args.backend}), ensure_ascii=False, indent=2))
    return 0


BRIDGE_DIR = r"D:\AI\PROBA\cline_bridge"
BRIDGE_QUEUE = BRIDGE_DIR + r"\queue"
BRIDGE_STOP = BRIDGE_DIR + r"\BRIDGE_STOP"


def cmd_bridge(args):
    res = {"api": _json_get(BRIDGE_URL + "/api/tags", timeout=3)}
    # Проверка очереди req/resp
    try:
        req_files = []
        resp_files = []
        if os.path.isdir(BRIDGE_QUEUE):
            for name in os.listdir(BRIDGE_QUEUE):
                if name.startswith("req_") and name.endswith(".json"):
                    req_files.append(name)
                elif name.startswith("resp_") and name.endswith(".json"):
                    resp_files.append(name)
        pending = [r for r in req_files if r.replace("req_", "resp_") not in resp_files]
        res["queue"] = {
            "dir": BRIDGE_QUEUE,
            "req_count": len(req_files),
            "resp_count": len(resp_files),
            "pending": sorted(pending),
        }
    except Exception as exc:  # noqa: BLE001
        res["queue"] = {"error": str(exc)}
    # Проверка BRIDGE_STOP
    res["bridge_stop_exists"] = os.path.isfile(BRIDGE_STOP)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def _port_ok(host, port, timeout=2):
    """Проверить, что TCP-порт открыт."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _loop_watch_status():
    """Проверить, жив ли сторож петель loop_watch.py."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object CommandLine -like '*loop_watch*' | Select-Object ProcessId"],
            capture_output=True, text=True, timeout=5, creationflags=0x08000000)
        return "running" if "loop_watch" in out.stdout else "not_running"
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def cmd_health(args):
    health = {
        "ollama": _json_get("http://127.0.0.1:11434/api/tags", timeout=3),
        "gateway": _json_get(GATEWAY_URL + "/gateway/status"),
        "bridge": _json_get(BRIDGE_URL + "/api/tags", timeout=3),
        "db": _json_get(BD_API_URL + "/health"),
        "loop_watch": _loop_watch_status(),
    }
    print(json.dumps(health, ensure_ascii=False, indent=2))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Unified CLI управления стендом AGENT_SETTINGS")
    sub = ap.add_subparsers(dest="cmd")

    pc = sub.add_parser("config", help="Работа с конфигами (settings.json)")
    pc_sub = pc.add_subparsers(dest="sub")
    pcg = pc_sub.add_parser("get")
    pcg.add_argument("section")
    pcg.add_argument("key")
    pcs = pc_sub.add_parser("set")
    pcs.add_argument("section")
    pcs.add_argument("key")
    pcs.add_argument("value")

    pdc = sub.add_parser("db", help="Операции с БД")
    pdc_sub = pdc.add_subparsers(dest="sub")
    pdc_sub.add_parser("counts")
    pdc_sub.add_parser("doctor")
    pdc_sub.add_parser("backup")

    pgw = sub.add_parser("gateway", help="Управление шлюзом")
    pgw_sub = pgw.add_subparsers(dest="sub")
    pgw_sub.add_parser("status")
    pgs = pgw_sub.add_parser("select")
    pgs.add_argument("backend")

    sub.add_parser("bridge", help="Статус моста Cline")
    sub.add_parser("health", help="Агрегированный статус стенда")

    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return 1

    dispatch = {
        ("config", "get"): cmd_config_get,
        ("config", "set"): cmd_config_set,
        ("db", "counts"): lambda a: cmd_db(a),
        ("db", "doctor"): lambda a: cmd_db(a),
        ("db", "backup"): lambda a: cmd_db(a),
        ("gateway", "status"): lambda a: cmd_gateway(a),
        ("gateway", "select"): lambda a: cmd_gateway(a),
        ("bridge", None): cmd_bridge,
        ("health", None): cmd_health,
    }
    key = (args.cmd, getattr(args, "sub", None))
    fn = dispatch.get(key)
    if not fn:
        ap.print_help()
        return 1
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())