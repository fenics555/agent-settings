# -*- coding: utf-8 -*-
r"""stand_gateway.py — ЕДИНЫЙ УПРАВЛЯЕМЫЙ ВХОД стенда (один порт + АПИ).

Зачем: движок стенда (loop_revive_test.py) умеет только Ollama-API. Шлюз принимает
эти запросы и направляет в нужный БЭКЕНД (Ollama / Strata / Cline / ...), переводя
формат там, где он отличается. Движок и его код не меняются — меняется только вход.

ДОБАВИТЬ НОВЫЙ ВХОД = РОВНО ОДНО МЕСТО: дописать класс (наследник Backend) и одну
строку в REGISTRY ниже. Больше нигде ничего трогать не нужно.

ДЛЯ ДВИЖКА (Ollama-API):
  POST /api/chat   POST /api/generate   GET /api/tags   GET /api/version
УПРАВЛЕНИЕ (АПИ):
  GET  /gateway/status     — дефолт, бэкенды, доступность каждого
  GET  /gateway/backends   — список имён бэкендов
  POST /gateway/select     — {"backend":"strata"} — сменить дефолт

МАРШРУТ по имени модели:  "strata:..." -> strata,  "cline:..." -> cline,
  "ollama:..." или без префикса -> дефолт (GATEWAY_DEFAULT, по умолчанию ollama).

ЗАПУСК: python -X utf8 D:\AI\tools\agent_settings\checks\stand_gateway.py
СТОП:   Ctrl+C или файл GATEWAY_STOP рядом.
ENV: GATEWAY_PORT(11510) GATEWAY_DEFAULT(ollama) OLLAMA_HOST_URL(http://127.0.0.1:11434)
     STRATA_HOST(http://127.0.0.1:18500) CLINE_HOST(http://127.0.0.1:11500)
     STRATA_CONTROL_PORT(8791) GATEWAY_AUTOLOAD(1) GATEWAY_VRAM_WAIT_MIB(1600)
Автопереключение «как Ollama»: перед запросом к Strata сравнивается загруженная модель
(/v1/models); при несовпадении — control 8791: POST /api/engine/stop, ожидание освобождения
VRAM, POST /api/runtime/load (до 300 с), затем BelowNormal (strata_low_prio.ps1).
Статусы upstream (404/503/429) пробрасываются клиенту честно, без _stub-200.
"""
import datetime
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
PORT = int(os.environ.get("GATEWAY_PORT", "11510"))
STOP_FILE = os.path.join(BASE, "GATEWAY_STOP")
OUT_LOG = os.path.join(BASE, "stand_gateway.out.log")
ERR_LOG = os.path.join(BASE, "stand_gateway.err.log")
TIMEOUT = int(os.environ.get("GATEWAY_TIMEOUT", "1800"))
PREFIX_SEP = ":"
BACKEND_TIMEOUT = int(os.environ.get("BACKEND_TIMEOUT", "1800"))
CONTROL_PORT = int(os.environ.get("STRATA_CONTROL_PORT", "47831"))
CONTROL_HOST = "http://127.0.0.1:%d" % CONTROL_PORT
AUTOLOAD = os.environ.get("GATEWAY_AUTOLOAD", "1") == "1"
VRAM_WAIT_MIB = int(os.environ.get("GATEWAY_VRAM_WAIT_MIB", "1600"))
MODEL_TO_RUNTIME = {"qwen3.8-flash-next-iq2_xs": "iq2_xs", "iq2_xs": "iq2_xs",
                    "inkling-2-mini": "inkling-2-mini-sq-15",
                    "inkling-2-mini-sq-15": "inkling-2-mini-sq-15"}


def _strata_key():
    """Вечный ключ: из native-instance JSON (фиксированный), env — только override."""
    try:
        d = os.path.expandvars(r"C:\Users\User\.strata\data\native-instances")
        files = sorted(os.listdir(d))
        if files:
            with open(os.path.join(d, files[-1]), "r", encoding="utf-8") as fh:
                return str(json.load(fh).get("api_key") or "")
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("STRATA_GATEWAY_KEY", "")


def _auth():
    return {"Authorization": "Bearer %s" % _strata_key()}


def _sync_kilo_key():
    key = _strata_key()
    if not key:
        return
    p = os.path.expandvars(r"C:\Users\User\.config\kilo\kilo.jsonc")
    try:
        with open(p, "r", encoding="utf-8") as fh:
            txt = fh.read()
        import re
        new, n = re.subn(r'("apiKey"\s*:\s*")[^"]*(")', r"\g<1>%s\g<2>" % key, txt, count=1)
        if n and new != txt:
            with open(p + ".bak", "w", encoding="utf-8") as fh:
                fh.write(txt)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(new)
            err("kilo.jsonc key synced")
    except Exception as exc:  # noqa: BLE001
        err("sync_kilo_key: %s" % exc)


def _low_prio():
    try:
        import subprocess
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", r"D:\AI\tools\agent\strata_low_prio.ps1"], timeout=15, creationflags=0x08000000)
    except Exception as exc:  # noqa: BLE001
        err("low_prio: %s" % exc)


def _now():
    return datetime.datetime.now().strftime("%H:%M:%S")


def out(line):
    s = "[%s] %s" % (_now(), line)
    try:
        with open(OUT_LOG, "a", encoding="utf-8") as fh:
            fh.write(s + "\n")
    except OSError as exc:
        print("stand_gateway ERROR out.log запись: %s" % exc, file=sys.stderr, flush=True)
    try:
        print(s, flush=True)
    except Exception:  # noqa: BLE001
        pass


def err(line):
    try:
        with open(ERR_LOG, "a", encoding="utf-8") as fh:
            fh.write("[%s] %s\n" % (_now(), line))
    except OSError as exc:
        print("stand_gateway ERROR err.log запись: %s" % exc, file=sys.stderr, flush=True)


def _req(url, body=None, timeout=None, headers=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    hdr = {"Content-Type": "application/json"}
    if headers:
        hdr.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdr)
    return urllib.request.urlopen(req, timeout=timeout if timeout is not None else BACKEND_TIMEOUT)


# ============================ БЭКЕНДЫ ============================

class Backend:
    """Вход стенда: хост + умение отдать ответ в формате Ollama."""
    kind = "?"

    def __init__(self, name, host):
        self.name = name
        self.host = (host or "").rstrip("/")

    def probe(self, timeout=3):
        raise NotImplementedError

    def tags(self):
        return []

    def handle(self, path, body, stream):
        """Вернуть (status:int, ctype:str, chunks:iterable[bytes])."""
        raise NotImplementedError

    def transform_in(self, body):
        return body

    def transform_response(self, status, ctype, chunks):
        return status, ctype, chunks


class ProxyBackend(Backend):
    """Прозрачное проксирование: бэкенд уже говорит на Ollama-API (Ollama, cline_bridge)."""
    kind = "proxy"

    def _probe_path(self):
        return "/api/version"

    def probe(self, timeout=3):
        try:
            with _req(self.host + self._probe_path(), timeout=timeout) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001
            return False

    def tags(self):
        try:
            with _req(self.host + "/api/tags", timeout=5) as r:
                return (json.loads(r.read().decode("utf-8")) or {}).get("models") or []
        except Exception:  # noqa: BLE001
            return []

    def handle(self, path, body, stream):
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.host + path, data=raw,
                                     headers={"Content-Type": "application/json"})
        resp = urllib.request.urlopen(req, timeout=TIMEOUT)
        ctype = resp.headers.get("Content-Type", "application/x-ndjson; charset=utf-8")
        return resp.status, ctype, resp


class StrataBackend(Backend):
    """Перевод Ollama-API -> Strata OpenAI (/v1/chat/completions)."""
    kind = "translate"

    def probe(self, timeout=3):
        try:
            with _req(self.host + "/v1/models", timeout=timeout, headers=_auth()) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001
            return False

    def tags(self):
        try:
            with _req(self.host + "/v1/models", timeout=5, headers=_auth()) as r:
                data = json.loads(r.read().decode("utf-8"))
            return [{"name": "strata:" + (m.get("id") or "model")[:12],
                     "model": "strata:" + (m.get("id") or "model")[:12], "size": 0}
                    for m in (data.get("data") or [])]
        except Exception:  # noqa: BLE001
            return []

    def _loaded_model(self):
        try:
            with _req(self.host + "/v1/models", timeout=5, headers=_auth()) as r:
                ids = [m.get("id") for m in (json.loads(r.read().decode("utf-8")) or {}).get("data") or []]
            return ids[0] if ids else None
        except Exception:  # noqa: BLE001
            return None

    def _native_state(self):
        with _req(CONTROL_HOST + "/api/native", timeout=10, headers=_auth()) as r:
            return json.loads(r.read().decode("utf-8"))

    def _ensure_model(self, name):
        """Автопереключение «как Ollama»: native unload -> ждать VRAM -> load (47831)."""
        if not name:
            return
        target = MODEL_TO_RUNTIME.get(name, name)
        try:
            st = self._native_state()
            insts = st.get("instances") or []
            loaded = next((i.get("model") for i in insts if i.get("status") == "ready"), None)
            if loaded == target:
                return
            err("autoload: loaded=%s target=%s" % (loaded, target))
            for i in insts:
                try:
                    _req(CONTROL_HOST + "/api/native/instances/%s/unload" % i.get("id"),
                         body={}, headers=_auth())
                except Exception as exc:  # noqa: BLE001
                    err("native unload %s: %s" % (i.get("id"), exc))
            t0 = time.time()
            while time.time() - t0 < 60:
                try:
                    import subprocess
                    p = subprocess.run(["nvidia-smi", "--query-gpu=memory.used",
                                        "--format=csv,noheader,nounits"], capture_output=True,
                                       text=True, timeout=10, creationflags=0x08000000)
                    if int(p.stdout.strip().splitlines()[0]) <= VRAM_WAIT_MIB:
                        break
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(3)
            try:
                with _req(CONTROL_HOST + "/api/native/operations",
                          body={"kind": "load", "args": {"model": target}},
                          headers=_auth(), timeout=30) as jr:
                    job = json.loads(jr.read().decode("utf-8")) or {}
                jid = job.get("id")
                deadline = time.time() + 300
                while time.time() < deadline:
                    st = self._native_state()
                    j = next((x for x in (st.get("jobs") or []) if x.get("id") == jid), None)
                    if j and j.get("state") in ("done", "error", "cancelled"):
                        err("autoload job %s: %s (%s)" % (jid, j.get("state"),
                                                           j.get("summary") or j.get("error") or ""))
                        break
                    time.sleep(2)
            except Exception as exc:  # noqa: BLE001
                err("native load: %s" % exc)
            _sync_kilo_key()
            _low_prio()
        except Exception as exc:  # noqa: BLE001
            err("ensure_model: %s" % exc)

    def transform_in(self, body):
        return _to_openai(body)

    def handle(self, path, body, stream):
        if path == "/api/generate":
            return 200, "application/json; charset=utf-8", [
                json.dumps({"done": True,
                            "note": "strata: unload via serve --auto-unload"},
                           ensure_ascii=False).encode("utf-8")]
        if path != "/api/chat":
            return 404, "application/json; charset=utf-8", [
                json.dumps({"error": "strata: unknown endpoint %s" % path}).encode("utf-8")]
        if AUTOLOAD:
            self._ensure_model((body or {}).get("model"))
            cur = self._loaded_model()
            if cur:
                body["model"] = cur
        t0 = time.time()
        resp = _req(self.host + "/v1/chat/completions", body, headers=_auth())
        if body.get("stream"):
            return 200, "application/x-ndjson; charset=utf-8", _sse_to_ndjson(resp, body.get("model"))
        data = json.loads(resp.read().decode("utf-8"))
        elapsed = max(0.0, time.time() - t0)
        usage = data.get("usage") or {}
        choice = (data.get("choices") or [{}])[0]
        m = choice.get("message") or {}
        line = json.dumps({"model": body.get("model"),
                           "message": _ollama_msg(m.get("content"), _reasoning(m), _tool_calls(m)),
                           "done": True,
                           "done_reason": choice.get("finish_reason") or "stop",
                           "_metrics_note": "OpenAI /v1 drops Ollama timing: mapped here from usage",
                           "prompt_eval_count": int(usage.get("prompt_tokens") or 0),
                           "eval_count": int(usage.get("completion_tokens") or 0),
                           "prompt_eval_duration": 0,
                           "eval_duration": int(elapsed * 1e9)},
                          ensure_ascii=False).encode("utf-8")
        return 200, "application/json; charset=utf-8", [line]


def _to_openai(body):
    opts = body.get("options") or {}
    o = {"model": body.get("model") or "strata",
         "messages": body.get("messages") or [],
         "stream": bool(body.get("stream"))}
    for src, dst in (("temperature", "temperature"), ("top_p", "top_p"),
                     ("num_predict", "max_tokens"), ("seed", "seed")):
        if src in opts:
            o[dst] = opts[src]
    if body.get("tools"):
        o["tools"] = body["tools"]
    if body.get("think") is not None:
        o["chat_template_kwargs"] = {"enable_thinking": bool(body["think"])}
    return o


def _ollama_msg(content, thinking, tool_calls):
    msg = {"role": "assistant", "content": content or ""}
    if thinking:
        msg["thinking"] = thinking
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return msg


def _tool_calls(src):
    calls = src.get("tool_calls")
    if not calls:
        return None
    res = []
    for c in calls:
        f = c.get("function") or {}
        res.append({"function": {"name": f.get("name"), "arguments": f.get("arguments")}})
    return res


def _reasoning(src):
    return src.get("reasoning_content") or src.get("reasoning") or src.get("thinking") or ""


def _sse_to_ndjson(resp, model):
    for raw in resp:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            break
        try:
            d = json.loads(payload)
        except Exception:  # noqa: BLE001
            continue
        delta = ((d.get("choices") or [{}])[0]).get("delta") or {}
        content = delta.get("content") or ""
        thinking = _reasoning(delta)
        tc = _tool_calls(delta)
        if content or thinking or tc:
            yield (json.dumps({"model": model,
                               "message": _ollama_msg(content, thinking, tc),
                               "done": False}, ensure_ascii=False) + "\n").encode("utf-8")
    yield (json.dumps({"model": model,
                       "message": {"role": "assistant", "content": ""},
                       "done": True, "done_reason": "stop"},
                      ensure_ascii=False) + "\n").encode("utf-8")


# =============== РЕЕСТР ВХОДОВ — ОДНО МЕСТО ДЛЯ НОВЫХ БЭКЕНДОВ ===============
REGISTRY = {
    "ollama": ProxyBackend("ollama", os.environ.get("OLLAMA_HOST_URL", "http://127.0.0.1:11434")),
    "cline":  ProxyBackend("cline",  os.environ.get("CLINE_HOST", "http://127.0.0.1:11500")),
    "strata": StrataBackend("strata", os.environ.get("STRATA_HOST", "http://127.0.0.1:18500")),
}
_DEFAULT_ENV = os.environ.get("GATEWAY_DEFAULT", "ollama")
STATE = {"default": _DEFAULT_ENV if _DEFAULT_ENV in REGISTRY else "ollama"}
_state_lock = threading.Lock()
_STATE_FILE = os.path.join(BASE, "gateway_state.json")


def _load_state():
    try:
        with open(_STATE_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        name = data.get("default", "")
        if name in REGISTRY:
            return name
    except Exception:  # noqa: BLE001
        pass
    return None


def _save_state():
    try:
        fd, tmp = tempfile.mkstemp(dir=BASE, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(STATE, fh, ensure_ascii=False)
            os.replace(tmp, _STATE_FILE)
        except Exception:  # noqa: BLE001
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except Exception:  # noqa: BLE001
        pass


_loaded = _load_state()
if _loaded is not None:
    STATE["default"] = _loaded


def _route(model):
    """По префиксу имени модели выбрать (backend, чистое имя)."""
    if isinstance(model, str) and PREFIX_SEP in model:
        pre, rest = model.split(PREFIX_SEP, 1)
        if pre in REGISTRY:
            return REGISTRY[pre], rest
    with _state_lock:
        default = STATE["default"]
    return REGISTRY[default], model


class Gateway(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionResetError, BrokenPipeError):
            err("ConnectionReset при отдаче JSON")

    def _stub(self, stream, text):
        msg = {"role": "assistant", "content": text}
        if stream:
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write((json.dumps({"message": msg, "done": False},
                                             ensure_ascii=False) + "\n").encode("utf-8"))
                self.wfile.write((json.dumps({"message": {"role": "assistant", "content": ""},
                                              "done": True}, ensure_ascii=False) + "\n").encode("utf-8"))
            except (ConnectionResetError, BrokenPipeError):
                err("ConnectionReset в _stub")
        else:
            self._json({"message": msg, "done": True})

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0].rstrip("/")
        if path in ("/api/tags", "/models", "/v1/models"):
            models = []
            for b in REGISTRY.values():
                models.extend(b.tags())
            self._json({"models": models, "data": [{"id": m.get("model"), "object": "model"} for m in models]})
        elif path == "/api/version":
            self._json({"version": "stand-gateway/1.0"})
        elif path == "/gateway/backends":
            self._json({"backends": list(REGISTRY)})
        elif path == "/gateway/status":
            with _state_lock:
                default = STATE["default"]
            self._json({"default": default,
                        "backends": [{"name": b.name, "kind": b.kind, "host": b.host,
                                      "available": b.probe()} for b in REGISTRY.values()]})
        elif path in ("", "/"):
            self._json({"ok": True, "gateway": "stand_gateway",
                        "default": STATE["default"], "backends": list(REGISTRY)})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):  # noqa: N802
        path = self.path.split("?")[0].rstrip("/")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception as exc:  # noqa: BLE001
            err("POST: не разобрать JSON: %s" % exc)
            body = {}
        if path == "/gateway/select":
            name = str((body or {}).get("backend") or "")
            if name in REGISTRY:
                with _state_lock:
                    STATE["default"] = name
                    _save_state()
                out("SELECT default -> %s" % name)
                self._json({"ok": True, "default": name})
            else:
                self._json({"ok": False, "error": "unknown backend",
                            "known": list(REGISTRY)}, 400)
            return
        if path not in ("/api/chat", "/api/generate"):
            self._json({"error": "unknown endpoint"}, 404)
            return
        if os.path.isfile(STOP_FILE):
            self._stub(bool((body or {}).get("stream")), "[GATEWAY_STOP: шлюз остановлен]")
            return
        backend, clean = _route((body or {}).get("model"))
        if clean != (body or {}).get("model"):
            body["model"] = clean
        stream = bool((body or {}).get("stream"))
        try:
            body = backend.transform_in(body)
        except Exception as exc:  # noqa: BLE001
            err("transform_in %s: %s" % (backend.name, exc))
            self._stub(stream, "[шлюз: ошибка transform_in: %s]" % exc)
            return
        out("POST %s model=%s -> %s (stream=%s)"
            % (path, (body or {}).get("model"), backend.name, stream))
        try:
            status, ctype, chunks = backend.handle(path, body, stream)
            status, ctype, chunks = backend.transform_response(status, ctype, chunks)
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", "replace")[:300]
            except Exception:  # noqa: BLE001
                detail = ""
            err("%s HTTP %s: %s" % (backend.name, exc.code, detail))
            self._json({"error": {"backend": backend.name, "code": exc.code,
                                  "detail": detail}}, exc.code)
            return
        except Exception as exc:  # noqa: BLE001
            err("%s ошибка: %s" % (backend.name, exc))
            self._stub(stream, "[шлюз: %s ошибка: %s]" % (backend.name, exc))
            return
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            for chunk in chunks:
                self.wfile.write(chunk)
        except (ConnectionResetError, BrokenPipeError):
            err("ConnectionReset при отдаче тела — клиент отключился")
        finally:
            close = getattr(chunks, "close", None)
            if close:
                try:
                    close()
                except Exception:  # noqa: BLE001
                    pass

    def log_message(self, fmt, *args):  # noqa: A003
        return


def main():
    if os.path.isfile(STOP_FILE):
        try:
            os.remove(STOP_FILE)
        except OSError:
            pass
    srv = ThreadingHTTPServer((HOST, PORT), Gateway)
    out("STAND_GATEWAY LISTEN %s:%d  default=%s  backends=%s"
        % (HOST, PORT, STATE["default"], ",".join(REGISTRY)))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        out("STAND_GATEWAY STOP (KeyboardInterrupt)")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
