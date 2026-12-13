# -*- coding: utf-8 -*-
""".don 批量脚本引擎
语法（# 或 // 为注释）:
  SET k = v            UNSET k
  COPY  src [dst]      MOVE src [dst]      DELETE src...
  RENAME src new       MKDIR path          TOUCH path
  HASH  path [md5|sha256]
  ENCRYPT path pass=xxx     DECRYPT path pass=xxx
  COMPRESS zip|tar.gz out src...           EXTRACT arc [out]
  OPEN  path [app]     RUN exe [args...]
  DOWNLOAD url out [sha256]
  FOR glob DO 单行命令                     # 或 FOR glob ... END
  IF EXISTS path DO 单行命令
  LOG 文本
展开: {var}  %ENV%  @appdir @date @time @sel  ~  通配 * ? **
"""
import os, re, shlex, time, datetime, glob as _glob
from pathlib import Path

KEYWORDS = {"SET", "UNSET", "COPY", "MOVE", "DELETE", "RENAME", "MKDIR", "TOUCH", "HASH",
            "ENCRYPT", "DECRYPT", "COMPRESS", "EXTRACT", "OPEN", "RUN", "DOWNLOAD",
            "FOR", "END", "IF", "DO", "LOG"}

def expand(s, ctx):
    s = os.path.expanduser(s)
    s = re.sub(r"%([A-Za-z_][A-Za-z0-9_]*)%", lambda m: os.environ.get(m.group(1), m.group(0)), s)
    s = s.replace("@appdir", str(ctx.get("appdir", ""))).replace("@sel", str(ctx.get("sel", "")))
    s = s.replace("@date", datetime.date.today().isoformat()).replace("@time", time.strftime("%H%M%S"))
    return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", lambda m: str(ctx.get(m.group(1), m.group(0))), s)

def resolve(pattern, ctx):
    """通配展开（支持 ** 递归）"""
    p = expand(pattern, ctx)
    if any(c in p for c in "*?"):
        hits = sorted(_glob.glob(p, recursive=True))
        return [Path(h) for h in hits] or [Path(p)]
    return [Path(p)]

class DonEngine:
    def __init__(self, cfg=None, ctx=None):
        self.cfg = cfg
        self.ctx = {"appdir": Path(__file__).resolve().parents[1]}
        self.ctx.update(ctx or {})
        self.log, self.ok, self.fail = [], 0, 0
    # ---------- 解析 ----------
    def run_file(self, path: Path):
        return self.run_text(Path(path).read_text("utf-8"))
    def run_text(self, text: str):
        lines = [l.rstrip() for l in text.splitlines()]
        i = 0
        while i < len(lines):
            raw = lines[i]; i += 1
            line = re.sub(r"(#|//).*$", "", raw).strip()
            if not line:
                continue
            try:
                if line.upper().startswith("FOR "):
                    i = self._for(lines, i, line)
                elif line.upper().startswith("IF "):
                    self._if(line)
                else:
                    self._exec(line)
            except Exception as e:
                self.fail += 1; self.log.append(f"[ERR] {raw!r}: {e}")
        return {"ok": self.ok, "fail": self.fail, "log": self.log}
    def _for(self, lines, i, line):
        m = re.match(r"FOR\s+(.+?)\s+DO\s+(.+)$", line, re.I)
        if m:                                     # 单行 FOR
            for p in resolve(m.group(1), self.ctx):
                self._exec(m.group(2), extra={"item": str(p)})
            return i
        pat = re.match(r"FOR\s+(.+)$", line, re.I).group(1)
        body = []
        while i < len(lines):
            l = re.sub(r"(#|//).*$", "", lines[i]).strip(); i += 1
            if l.upper() == "END":
                break
            body.append(l)
        for p in resolve(pat, self.ctx):
            for b in body:
                self._exec(b, extra={"item": str(p)})
        return i
    def _if(self, line):
        m = re.match(r"IF\s+EXISTS\s+(.+?)\s+DO\s+(.+)$", line, re.I)
        if m and any(p.exists() for p in resolve(m.group(1), self.ctx)):
            self._exec(m.group(2))
    # ---------- 执行 ----------
    def _exec(self, line, extra=None):
        from . import fscore, crypto, archiver, hasher, opener, runtime, crawler
        ctx = dict(self.ctx); ctx.update(extra or {})
        parts = shlex.split(line)
        cmd, args = parts[0].upper(), parts[1:]
        if cmd == "SET":
            k, _, v = " ".join(args).partition("=")
            self.ctx[k.strip()] = expand(v.strip(), ctx); self.ok += 1; return
        if cmd == "UNSET":
            self.ctx.pop(args[0], None); self.ok += 1; return
        if cmd == "LOG":
            self.log.append("[LOG] " + expand(" ".join(args), ctx)); self.ok += 1; return
        if cmd == "MKDIR":
            fscore.create_folder(resolve(args[0], ctx)[0]); self.ok += 1; return
        if cmd == "TOUCH":
            fscore.create_file(resolve(args[0], ctx)[0]); self.ok += 1; return
        if cmd == "COPY":
            dst = resolve(args[1], ctx)[0] if len(args) > 1 else Path.cwd()
            for p in resolve(args[0], ctx):
                fscore.copy([p], dst); self.ok += 1
            return
        if cmd == "MOVE":
            dst = resolve(args[1], ctx)[0] if len(args) > 1 else Path.cwd()
            for p in resolve(args[0], ctx):
                fscore.move([p], dst); self.ok += 1
            return
        if cmd == "DELETE":
            for p in resolve(args[0], ctx):
                fscore.delete([p], use_recycle=True); self.ok += 1
            return
        if cmd == "RENAME":
            tgt = fscore.rename(resolve(args[0], ctx)[0], expand(args[1], ctx)); self.ok += 1; return
        if cmd == "HASH":
            p = resolve(args[0], ctx)[0]
            for algo in (args[1:] or ["md5", "sha256"]):
                self.log.append(f"[HASH] {p.name} {algo}={hasher.hash_file(p, algo)}")
            self.ok += 1; return
        if cmd in ("ENCRYPT", "DECRYPT"):
            kw = dict(a.split("=", 1) for a in args[1:] if "=" in a)
            p = resolve(args[0], ctx)[0]
            (crypto.encrypt_path if cmd == "ENCRYPT" else crypto.decrypt_path)(p, kw.get("pass", ""))
            self.ok += 1; return
        if cmd == "COMPRESS":
            fmt, out = args[0], resolve(args[1], ctx)[0]
            srcs = [p for a in args[2:] for p in resolve(a, ctx)]
            archiver.compress(srcs, out, fmt); self.ok += 1; return
        if cmd == "EXTRACT":
            arc = resolve(args[0], ctx)[0]
            out = resolve(args[1], ctx)[0] if len(args) > 1 else arc.with_suffix("")
            archiver.extract(arc, out); self.ok += 1; return
        if cmd == "OPEN":
            opener.open_file(resolve(args[0], ctx)[0], args[1] if len(args) > 1 else None, cfg=self.cfg)
            self.ok += 1; return
        if cmd == "RUN":
            import subprocess
            subprocess.Popen([expand(args[0], ctx)] + [expand(a, ctx) for a in args[1:]]); self.ok += 1; return
        if cmd == "DOWNLOAD":
            url, out = expand(args[0], ctx), resolve(args[1], ctx)[0]
            crawler.download(url, out, expected_sha256=args[2] if len(args) > 2 else None)
            self.ok += 1; return
        if cmd == "RUNTIME":
            runtime.resolve(args[0] if args else None); self.ok += 1; return
        raise ValueError(f"未知命令 {cmd}")