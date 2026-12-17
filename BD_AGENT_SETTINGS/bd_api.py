# -*- coding: utf-8 -*-
"""bd_api.py — HTTP-API только для чтения и безопасных операций над БД стенда AGENT_SETTINGS.

Эндпоинты:
  GET  /db/counts        — счётчики строк по таблицам
  GET  /db/runs?limit=N  — список прогонов (последние N)
  GET  /db/run/{id}      — детали прогона + результаты
  GET  /db/doctor        — диагноз БД (READ-ONLY)
  POST /db/backup        — бэкап БД
  GET  /db/tests         — справочник вопросов
  GET  /db/laws          — список законов
  GET  /health           — статус БД и портов

Правило: только stdlib, только SELECT + backup. Никакой записи в БД кроме backup.
Порт по умолчанию: 11512. Чистый код, без костылей под старый код.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bd_database as DB  # noqa: E402

HOST = "127.0.0.1"
PORT = 11512


def _payload(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Стенд AGENT_SETTINGS — Дашборд БД</title>
<style>
body{font-family:sans-serif;margin:20px;background:#f5f5f5}
h1{font-size:1.5em;margin-bottom:10px}
.card{background:#fff;padding:15px;margin-bottom:15px;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,0.1)}
table{border-collapse:collapse;width:100%;font-size:0.9em}
th,td{border:1px solid #ddd;padding:6px;text-align:left}
th{background:#eee}
.btn{background:#007bff;color:#fff;border:none;padding:8px 12px;border-radius:4px;cursor:pointer;margin-right:5px}
.btn:hover{background:#0056b3}
.btn-danger{background:#dc3545}
.btn-danger:hover{background:#a71d2a}
pre{background:#f8f9fa;padding:10px;border-radius:4px;overflow-x:auto}
.ok{color:#28a745}.err{color:#dc3545}
</style>
</head>
<body>
<h1>Стенд AGENT_SETTINGS — Дашборд БД</h1>

<div class="card">
<h2>Статус</h2>
<div id="health"></div>
</div>

<div class="card">
<h2>Счётчики таблиц</h2>
<table id="counts"><thead><tr><th>Таблица</th><th>Записей</th></tr></thead><tbody></tbody></table>
</div>

<div class="card">
<h2>Последние прогоны</h2>
<table id="runs"><thead><tr><th>ID</th><th>Время</th><th>Модель</th><th>Закон</th><th>Режимы</th><th>Готов</th><th>Источник</th></tr></thead><tbody></tbody></table>
</div>

<div class="card">
<h2>Диагностика БД</h2>
<pre id="doctor"></pre>
<button class="btn" onclick="loadDoctor()">Обновить диагностику</button>
<button class="btn btn-danger" onclick="doBackup()">Бэкап БД</button>
</div>

<script>
function fetchJson(path){
  return fetch('http://127.0.0.1:11512' + path).then(r => r.json());
}
function loadHealth(){
  fetchJson('/health').then(d => {
    const el = document.getElementById('health');
    el.innerHTML = '<strong>БД:</strong> ' + (d.db_exists ? '<span class="ok">есть</span>' : '<span class="err">отсутствует</span>') +
      ' | <strong>Размер:</strong> ' + (d.db_size||0) + ' байт | <strong>Таблиц:</strong> ' +
      (d.counts ? Object.keys(d.counts).length : 0);
  }).catch(e => { document.getElementById('health').textContent = 'Ошибка: ' + e; });
}
function loadCounts(){
  fetchJson('/db/counts').then(d => {
    const tbody = document.querySelector('#counts tbody');
    tbody.innerHTML = '';
    for (const [k, v] of Object.entries(d)) {
      const tr = document.createElement('tr');
      tr.innerHTML = '<td>' + k + '</td><td>' + v + '</td>';
      tbody.appendChild(tr);
    }
  }).catch(e => { console.error(e); });
}
function loadRuns(){
  fetchJson('/db/runs?limit=20').then(d => {
    const tbody = document.querySelector('#runs tbody');
    tbody.innerHTML = '';
    for (const r of d.runs || []) {
      const tr = document.createElement('tr');
      tr.innerHTML = '<td>' + r.id + '</td><td>' + r.ts + '</td><td>' + r.model + '</td><td>' + r.law + '</td><td>' + r.modes + '</td><td>' + r.done + '</td><td>' + r.source_file + '</td>';
      tbody.appendChild(tr);
    }
  }).catch(e => { console.error(e); });
}
function loadDoctor(){
  fetchJson('/db/doctor').then(d => {
    document.getElementById('doctor').textContent = JSON.stringify(d, null, 2);
  }).catch(e => { console.error(e); });
}
function doBackup(){
  fetch('http://127.0.0.1:11512/db/backup', {method:'POST', body:'{}', headers:{'Content-Type':'application/json'}})
    .then(r => r.json()).then(d => { alert('Бэкап: ' + (d.backup || d.error)); loadCounts(); });
}
loadHealth(); loadCounts(); loadRuns(); loadDoctor();
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    """Один HTTP-обработчик. Чистый код, без наследования от старых классов пульта."""

    def log_message(self, *args):  # подавляем стандартный лог в stderr
        pass

    def _send(self, code, obj):
        try:
            body = _payload(obj)
        except Exception as exc:  # noqa: BLE001
            body = _payload({"error": "serialization_error", "detail": str(exc)})
            code = 500
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:  # noqa: BLE001
            with open(r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\bd_api_err.log", "a", encoding="utf-8") as f:
                f.write(f"{__import__('datetime').datetime.now().isoformat()} _send error: {exc!r}\n")

    def _send_raw(self, code, body, content_type):
        try:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:  # noqa: BLE001
            with open(r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\bd_api_err.log", "a", encoding="utf-8") as f:
                f.write(f"{__import__('datetime').datetime.now().isoformat()} _send_raw error: {exc!r}\n")

    def do_GET(self):
        try:
            path = self.path.split("?", 1)[0]
            query = self.path.split("?", 1)[1] if "?" in self.path else ""

            if path == "/db/counts":
                self._send(200, DB.counts())
            elif path == "/db/doctor":
                self._send(200, DB.doctor())
            elif path == "/db/tests":
                rows = DB.query("SELECT qid, fam, question, checker FROM tests ORDER BY qid")
                self._send(200, {"tests": [list(r) for r in rows]})
            elif path == "/db/laws":
                rows = DB.query(
                    "SELECT id, name, version, hash, chars, source, created FROM laws ORDER BY id"
                )
                self._send(200, {"laws": [list(r) for r in rows]})
            elif path == "/db/runs":
                limit = 20
                for part in query.split("&"):
                    if part.startswith("limit="):
                        try:
                            limit = int(part.split("=", 1)[1])
                        except ValueError:
                            pass
                rows = DB.query(
                    "SELECT id, ts, model, num_ctx, num_predict, temp, law, modes, done, source_file "
                    "FROM runs ORDER BY id DESC LIMIT ?",
                    (limit,),
                )
                self._send(
                    200,
                    {
                        "runs": [
                            dict(
                                zip(
                                    [
                                        "id",
                                        "ts",
                                        "model",
                                        "num_ctx",
                                        "num_predict",
                                        "temp",
                                        "law",
                                        "modes",
                                        "done",
                                        "source_file",
                                    ],
                                    r,
                                )
                            )
                            for r in rows
                        ]
                    },
                )
            elif path.startswith("/db/run/"):
                try:
                    rid = int(path.rsplit("/", 1)[1])
                except ValueError:
                    self._send(400, {"error": "bad run id"})
                    return
                run = DB.query("SELECT * FROM runs WHERE id=?", (rid,))
                if not run:
                    self._send(404, {"error": "run not found"})
                    return
                cols = [
                    "id",
                    "ts",
                    "model",
                    "num_ctx",
                    "num_predict",
                    "temp",
                    "law",
                    "law_id",
                    "law_hash",
                    "think",
                    "modes",
                    "items",
                    "followup",
                    "stream",
                    "done",
                    "source_file",
                ]
                results = DB.query(
                    "SELECT qid, fam, mode, verdict, err_class, tps, elapsed, out_tokens "
                    "FROM results WHERE run_id=? ORDER BY qid",
                    (rid,),
                )
                self._send(
                    200,
                    {
                        "run": dict(zip(cols, run[0])),
                        "results": [list(r) for r in results],
                    },
                )
            elif path == "/health":
                health = {
                    "db_exists": os.path.isfile(DB.DB_PATH),
                    "db_size": os.path.getsize(DB.DB_PATH) if os.path.isfile(DB.DB_PATH) else 0,
                }
                try:
                    health["counts"] = DB.counts()
                except Exception as exc:  # noqa: BLE001
                    health["db_error"] = str(exc)
                self._send(200, health)
            elif path == "/dashboard":
                self._send_raw(200, DASHBOARD_HTML.encode("utf-8"), "text/html; charset=utf-8")
            else:
                self._send(404, {"error": "not found"})
        except Exception as exc:  # noqa: BLE001
            try:
                body = _payload({"error": "handler_error", "detail": str(exc)})
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as exc2:  # noqa: BLE001
                with open(r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\bd_api_err.log", "a", encoding="utf-8") as f:
                    f.write(f"{__import__('datetime').datetime.now().isoformat()} do_GET outer error: {exc!r} / {exc2!r}\n")

    def do_POST(self):
        try:
            path = self.path.split("?", 1)[0]
            if path == "/db/backup":
                try:
                    dst = DB.backup()
                    self._send(200, {"backup": dst})
                except Exception as exc:  # noqa: BLE001
                    self._send(500, {"error": str(exc)})
            else:
                self._send(404, {"error": "not found"})
        except Exception as exc:  # noqa: BLE001
            try:
                body = _payload({"error": "handler_error", "detail": str(exc)})
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as exc2:  # noqa: BLE001
                with open(r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\bd_api_err.log", "a", encoding="utf-8") as f:
                    f.write(f"{__import__('datetime').datetime.now().isoformat()} do_POST outer error: {exc!r} / {exc2!r}\n")


def main():
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"bd_api listening on {HOST}:{PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    main()