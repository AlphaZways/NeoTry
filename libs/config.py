# -*- coding: utf-8 -*-
"""路径与配置：iconfig.con(JSON) 读写、默认值、版本号比较"""
import json, re, time
from pathlib import Path

APP = "NeoTry"
_ROOT = Path(__file__).resolve().parent.parent
_DIRS = (".staging", ".backup", "logs", ".cache", "dist")


class _Paths:
    root = _ROOT
    staging, backup, logs, cache, dist = (_ROOT / n for n in _DIRS)
    config = _ROOT / "iconfig.con"
    icon = _ROOT / "neo.icon"
    donate = _ROOT / "donate.html"
    helps = _ROOT / "helps"
    mods = _ROOT / "mods"
    updates = _ROOT / "updates"

    @classmethod
    def ensure(cls):
        for d in (cls.staging, cls.backup, cls.logs, cls.cache, cls.dist,
                  cls.helps, cls.mods, cls.updates):
            d.mkdir(parents=True, exist_ok=True)


Paths = _Paths()

DEFAULTS = {
    "version": "1.9.1.0",
    "released": "26/12/12",
    "ui": {"theme": "dark", "scheme": "midnight", "accent": "auto",
           "font_family": "Microsoft YaHei UI",
           "font_size": 10, "animations": True, "anim_ms": 260, "minimize_ball": True,
           "show_hidden": False, "use_recycle_bin": True,
           "confirm_delete": True},
    "update": {"enabled": True, "channel": "stable", "feed_url": "",
               "package_dir": "updates"},
    "network": {"user_agent": "Mozilla/5.0", "proxy": "", "timeout": 20,
                "verify_ssl": True},
    "security": {"kdf_iterations": 200000, "allow_global_hotkey": False},
    "hotkeys": {
        "new_file": "Ctrl+N", "new_folder": "Ctrl+Shift+N", "rename": "F2",
        "delete": "Delete", "copy": "Ctrl+C", "cut": "Ctrl+X", "paste": "Ctrl+V",
        "open": "Return", "open_with": "Ctrl+Return", "refresh": "F5",
        "search": "Ctrl+F", "hash": "Ctrl+H", "compress": "Ctrl+Shift+C",
        "extract": "Ctrl+Shift+E", "encrypt": "Ctrl+Shift+L",
        "decrypt": "Ctrl+Shift+U", "toggle_theme": "Ctrl+T", "palette": "Ctrl+P",
        "preview": "Ctrl+Q", "undo": "Ctrl+Z"},
    "openwith": {},
    "runtime": {"auto_fill": True},
}


def version_key(s):
    """'1.2.3.4;[26/12/12]' -> (1,2,3,4,'26/12/12')"""
    ver = str(s).split(";")[0].strip()
    nums = [int(x) for x in re.findall(r"\d+", ver)[:4]]
    while len(nums) < 4:
        nums.append(0)
    m = re.search(r"\[([^\]]+)\]", str(s))
    return tuple(nums), m.group(1) if m else ""


def is_newer(candidate, current):
    return version_key(candidate) > version_key(current)


class Config:
    def __init__(self, path=None):
        self.path = Path(path or Paths.config)
        self._data = json.loads(json.dumps(DEFAULTS))

    def load(self):
        if self.path.exists():
            try:
                user = json.loads(self.path.read_text("utf-8"))
                self._merge(self._data, user)
            except Exception:
                pass
        self._data.setdefault("version", DEFAULTS["version"])
        self._data.setdefault("released", DEFAULTS["released"])
        return self

    @staticmethod
    def _merge(base, over):
        for k, v in (over or {}).items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                Config._merge(base[k], v)
            else:
                base[k] = v

    def save(self):
        Paths.ensure()
        self.path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), "utf-8")

    def get(self, dotted, default=None):
        node = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted, value):
        parts = dotted.split(".")
        node = self._data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    @property
    def version(self):
        return self._data.get("version", DEFAULTS["version"])

    @property
    def released(self):
        return self._data.get("released", DEFAULTS["released"])