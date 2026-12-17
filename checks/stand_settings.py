# -*- coding: utf-8 -*-
r"""stand_settings.py — ЕДИНЫЙ ЗАГРУЗЧИК НАСТРОЕК стенда.

Источник правды: D:\AI\tools\agent_settings\config\settings.json
В коде параметры НЕ зашивать — брать отсюда: `from stand_settings import S`.

    from stand_settings import S
    S.db_path             # путь к базе
    S.run("num_ctx", 200000)
    S.cleanup("n_last_per_model", 5)
    S.pult("think", 0)
"""
import json
import os

SETTINGS_PATH = r"D:\AI\tools\agent_settings\config\settings.json"
_DEFAULTS = {
    "paths": {
        "settings_dir": r"D:\AI\tools\agent_settings",
        "db": r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\db\agent_settings.db",
        "db_backup": r"D:\AI\tools\agent_settings\BD_AGENT_SETTINGS\db\backup",
        "runs_dir": r"D:\AI\tools\agent_settings\checks\runs",
        "checks_dir": r"D:\AI\tools\agent_settings\checks",
        "laws_dir": r"D:\AI\tools\agent_settings\laws",
        "live_law": r"D:\AI\.clinerules",
        "bridge_dir": r"D:\AI\PROBA\cline_bridge",
    },
    "db_cleanup": {"n_last_per_model": 5, "n_last_unique_hash": 5,
                   "keep_on_empty_hash": True, "backup_before_clean": True},
    "stand_run": {"num_ctx": 200000, "num_predict": 6000, "temp": 0, "seed": 42,
                  "think": 0, "followup": 1, "modes": "house", "items": ""},
    "bridge": {"port": 11500, "model": "cline:self",
               "queue": r"D:\AI\PROBA\cline_bridge\queue",
               "stop_file": r"D:\AI\PROBA\cline_bridge\BRIDGE_STOP"},
    "gateway": {"port": 11510, "default": "ollama",
                "hosts": {"ollama": "http://127.0.0.1:11434",
                          "cline": "http://127.0.0.1:11500",
                          "strata": "http://127.0.0.1:8080"}},
    "pult": {"num_ctx": 200000, "num_predict": 6000, "temp": 0, "seed": 42,
             "think": 0, "timeout": 1800},
}


class _S:
    def __init__(self, path=SETTINGS_PATH):
        self.path = path
        self.data = dict(_DEFAULTS)
        self.reload()

    def reload(self):
        if os.path.isfile(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                for k, v in loaded.items():
                    if isinstance(v, dict) and isinstance(self.data.get(k), dict):
                        self.data[k].update(v)
                    else:
                        self.data[k] = v
            except Exception as exc:  # noqa: BLE001
                print("[stand_settings] ОШИБКА чтения %s: %s (используются дефолты)"
                      % (self.path, exc))
        return self.data

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def _sec(self, name):
        return self.data.get(name, {})

    def get(self, section, key, default=None):
        return self._sec(section).get(key, default)

    def set(self, section, key, value):
        self.data.setdefault(section, {})[key] = value

    # удобные геттеры
    @property
    def db_path(self):
        return self._sec("paths").get("db", _DEFAULTS["paths"]["db"])

    @property
    def db_backup(self):
        return self._sec("paths").get("db_backup", _DEFAULTS["paths"]["db_backup"])

    @property
    def runs_dir(self):
        return self._sec("paths").get("runs_dir", _DEFAULTS["paths"]["runs_dir"])

    @property
    def live_law(self):
        return self._sec("paths").get("live_law", _DEFAULTS["paths"]["live_law"])

    def run(self, key, default=None):
        return self._sec("stand_run").get(key, default)

    def cleanup(self, key, default=None):
        return self._sec("db_cleanup").get(key, default)

    def pult(self, key, default=None):
        return self._sec("pult").get(key, default)

    def bridge(self, key, default=None):
        return self._sec("bridge").get(key, default)

    def gateway(self, key, default=None):
        return self._sec("gateway").get(key, default)

    def paths(self, key, default=None):
        return self._sec("paths").get(key, default)


S = _S()

if __name__ == "__main__":
    import sys
    print("settings:", S.path)
    print("exists:", os.path.isfile(S.path))
    print("db:", S.db_path)
    print("run.think:", S.run("think"), "| cleanup.n_last_per_model:",
          S.cleanup("n_last_per_model"))
    sys.exit(0)
