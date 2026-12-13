# -*- coding: utf-8 -*-
"""快捷键系统：本地(tk 绑定) + 全局(Win32 RegisterHotKey)"""
import re, sys, threading, time

MODS = {"ctrl": 0x0002, "alt": 0x0001, "shift": 0x0004, "win": 0x0008}
VK = {c: ord(c.upper()) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}
VK.update({"F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75, "F7": 0x76,
           "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B, "SPACE": 0x20,
           "ENTER": 0x0D, "ESC": 0x1B, "TAB": 0x09, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28})

MODS = {"ctrl": 0x0002, "control": 0x0002, "alt": 0x0001,
        "shift": 0x0004, "win": 0x0008, "meta": 0x0008}
MOD_TK = {"ctrl": "Control", "control": "Control", "alt": "Alt",
          "shift": "Shift", "win": "Mod4", "meta": "Meta"}
KEY_TK = {"space": "space", "enter": "Return", "return": "Return",
          "esc": "Escape", "escape": "Escape", "tab": "Tab",
          "del": "Delete", "delete": "Delete", "ins": "Insert",
          "pgup": "Prior", "pgdn": "Next", "home": "Home", "end": "End",
          "left": "Left", "up": "Up", "right": "Right", "down": "Down"}

def parse(seq: str):
    """'Ctrl+Shift+N' -> (win掩码, winVK, '<Control-Shift-N>')"""
    parts = [p.strip() for p in re.split(r"[+\-]", seq) if p.strip()]
    mask, mods_tk, key = 0, [], None
    for p in parts:
        low = p.lower()
        if low in MODS:
            mask |= MODS[low]
            mods_tk.append(MOD_TK[low])
        else:
            key = low
    if key:
        if key in KEY_TK:
            main = KEY_TK[key]
        elif len(key) == 1:
            main = key.upper()
        else:                      # f2 -> F2
            main = key[0].upper() + key[1:]
        body = mods_tk + [main]
    else:
        body = mods_tk
    tk_seq = "<" + "-".join(body) + ">"
    vk = VK.get(key.upper()) if key else None
    return mask, vk, tk_seq

class HotkeyManager:
    def __init__(self, root, allow_global=False):
        self.root, self.allow_global = root, allow_global
        self.local, self.global_ids, self._thread = {}, [], None
        self._stop = threading.Event()
    def bind_local(self, name, seq, func):
        mask, vk, tk_seq = parse(seq)
        try:
            self.root.bind(tk_seq, lambda e: func())
            self.local[name] = tk_seq
        except Exception as e:
            print("本地热键失败", name, e)
    def bind_all(self, mapping: dict, handlers: dict):
        for name, seq in mapping.items():
            if seq and name in handlers:
                self.bind_local(name, seq, handlers[name])
    def start_global(self, mapping: dict, handlers: dict):
        if not self.allow_global or sys.platform != "win32":
            return
        self._thread = threading.Thread(target=self._loop, args=(mapping, handlers), daemon=True)
        self._thread.start()
    def _loop(self, mapping, handlers):
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        hwnd = kernel32.GetConsoleWindow() or 0
        next_id = 1
        for name, seq in mapping.items():
            if not seq:
                continue
            mask, vk, _ = parse(seq)
            if vk is None:
                continue
            if user32.RegisterHotKey(hwnd, next_id, mask, vk):
                self.global_ids.append((next_id, name)); next_id += 1
        msg = wintypes.MSG()
        while not self._stop.is_set():
            r = user32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1)
            if r:
                user32.TranslateMessage(ctypes.byref(msg)); user32.DispatchMessageW(ctypes.byref(msg))
                if msg.message == 0x0312:                     # WM_HOTKEY
                    for hid, nm in self.global_ids:
                        if hid == msg.wParam and nm in handlers:
                            try:
                                handlers[nm]()
                            except Exception:
                                pass
            time.sleep(0.05)
        for hid, _ in self.global_ids:
            user32.UnregisterHotKey(hwnd, hid)
        self.global_ids.clear()
    def unbind_all(self):
        self._stop.set()
        for seq in self.local.values():
            try:
                self.root.unbind(seq)
            except Exception:
                pass
        self.local.clear()