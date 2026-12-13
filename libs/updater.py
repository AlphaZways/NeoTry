# -*- coding: utf-8 -*-
"""更新体系：包结构 main.py + resources/ + iconfig.con
流程: scan(同目录/updates 找包) -> validate(结构+版本合法) -> stage(解包暂存)
      -> run(执行包内 main.py 安装器替换原代码) -> finalize(自检/清理/回滚)
"""
import json, os, re, shutil, subprocess, sys, time, zipfile, hashlib
from dataclasses import dataclass, field
from pathlib import Path
from . import config as C

REQUIRED = ("main.py", "resources", "iconfig.con")

@dataclass
class Package:
    path: Path
    version: str = ""
    released: str = ""
    ok: bool = False
    error: str = ""
    entries: list = field(default_factory=list)

def _root_prefix(names):
    """zip 内若全部位于单一顶层目录，返回该前缀"""
    tops = {n.split("/")[0] for n in names if n.strip()}
    if len(tops) == 1 and any(n.startswith(list(tops)[0] + "/iconfig.con") for n in names):
        return list(tops)[0] + "/"
    return ""

def read_meta(p: Path):
    if p.is_dir():
        cfg = p / "iconfig.con"
        return json.loads(cfg.read_text("utf-8")) if cfg.exists() else None
    with zipfile.ZipFile(p) as z:
        pre = _root_prefix(z.namelist())
        try:
            return json.loads(z.read(pre + "iconfig.con").decode("utf-8"))
        except Exception:
            return None

def scan(pkg_dir: Path):
    """识别同目录(及 updates/)下的更新包：*.zip / 含 main.py 的目录"""
    out = []
    for base in (pkg_dir, pkg_dir.parent):
        if not base.exists():
            continue
        for p in sorted(base.iterdir()):
            if p.is_file() and p.suffix.lower() == ".zip":
                out.append(_wrap(p))
            elif p.is_dir() and (p / "main.py").exists() and (p / "iconfig.con").exists():
                out.append(_wrap(p))
    return [x for x in out if x.ok]

def _wrap(p: Path):
    pkg = Package(path=p)
    try:
        meta = read_meta(p) or {}
        pkg.version = meta.get("meta", {}).get("version", "")
        pkg.released = meta.get("meta", {}).get("released", "")
        pkg.ok, pkg.error = validate(p, pkg.version)
    except Exception as e:
        pkg.error = str(e)
    return pkg

def validate(p: Path, version: str):
    vt, _ = C.parse_version(version)
    if vt is None:
        return False, f"版本号非法(需 1.x.x.x;[yy/m/d]): {version!r}"
    if p.is_dir():
        miss = [r for r in REQUIRED if not (p / r).exists()]
        return (False, "缺少: " + ",".join(miss)) if miss else (True, "")
    with zipfile.ZipFile(p) as z:
        names, pre = z.namelist(), _root_prefix(z.namelist())
        miss = [r for r in REQUIRED if pre + r not in names and not any(n.startswith(pre + r + "/") for n in names)]
        return (False, "缺少: " + ",".join(miss)) if miss else (True, "")

def stage(pkg: Package):
    """解包到 .staging/<version>，返回暂存目录"""
    dst = C.Paths.staging / re.sub(r"[^\d.]", "_", pkg.version or "unknown")
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    if pkg.path.is_dir():
        shutil.copytree(pkg.path, dst, dirs_exist_ok=True)
    else:
        with zipfile.ZipFile(pkg.path) as z:
            pre = _root_prefix(z.namelist())
            for n in z.namelist():
                if not n.startswith(pre):
                    continue
                rel = n[len(pre):]
                if not rel:
                    continue
                t = dst / rel
                if n.endswith("/"):
                    t.mkdir(parents=True, exist_ok=True)
                else:
                    t.parent.mkdir(parents=True, exist_ok=True)
                    t.write_bytes(z.read(n))
    return dst

# ---- 包内安装器（写入更新包的 main.py）：负责真正替换原代码 ----
INSTALLER = '''# -*- coding: utf-8 -*-
"""NeoTry 更新包安装器：python main.py --apply --pkg <包目录> --target <安装目录>"""
import json, shutil, subprocess, sys, time
from pathlib import Path

def main(pkg, target, restart=True):
    pkg, tgt = Path(pkg).resolve(), Path(target).resolve()
    meta = json.loads((pkg / "iconfig.con").read_text("utf-8"))
    ver = meta.get("meta", {}).get("version", "")
    stamp = time.strftime("%Y%m%d%H%M%S")
    bak = tgt / ".backup" / stamp
    bak.mkdir(parents=True, exist_ok=True)
    # 1) 备份将被替换内容
    for rel in ["main.py", "libs", "mods", "helps", "resources", "iconfig.con", "neo.icon", "donate.html"]:
        s = tgt / rel
        if s.is_dir(): shutil.copytree(s, bak / rel)
        elif s.exists(): shutil.copy2(s, bak / rel)
    # 2) resources/ 增量覆盖安装目录
    res = pkg / "resources"
    if res.exists():
        for it in res.rglob("*"):
            if it.is_dir(): continue
            d = tgt / it.relative_to(res); d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(it, d)
    # 3) 合并配置：保留用户 ui/hotkeys/openwith 等，更新 meta
    cp = tgt / "iconfig.con"
    old = json.loads(cp.read_text("utf-8")) if cp.exists() else {}
    new = json.loads((pkg / "iconfig.con").read_text("utf-8"))
    for k in ("ui", "hotkeys", "openwith", "openwith_apps", "update", "network", "security", "hash", "runtime"):
        if k in old: new.setdefault(k, {}).update(old[k]) if isinstance(old[k], dict) else new.setdefault(k, old[k])
    new.setdefault("meta", {})["updated_at"] = stamp
    cp.write_text(json.dumps(new, ensure_ascii=False, indent=2), "utf-8")
    # 4) 记录待完成，供主程序自检/回滚
    (tgt / ".update_pending.json").write_text(
        json.dumps({"version": ver, "backup": str(bak), "stamp": stamp}, ensure_ascii=False), "utf-8")
    if restart:
        subprocess.Popen([sys.executable, str(tgt / "main.py"), "--after-update", ver], cwd=str(tgt))
    return 0

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--pkg" in a and "--target" in a:
        sys.exit(main(a[a.index("--pkg") + 1], a[a.index("--target") + 1]))
    print("用法: main.py --apply --pkg <包目录> --target <安装目录>")
    sys.exit(1)
'''

def run_package(staged: Path, restart=True):
    """运行更新包内的 main.py 完成替换"""
    return subprocess.call([sys.executable, str(staged / "main.py"), "--apply",
                            "--pkg", str(staged), "--target", str(C.Paths.root),
                            "--restart", "1" if restart else "0"])

def apply_local(cfg):
    """无子进程场景：直接在当前进程内执行安装逻辑（等价 INSTALLER.main）"""
    pend = C.Paths.root / ".staging_pending.json"
    if not pend.exists():
        print("无待应用更新"); return 1
    staged = Path(json.loads(pend.read_text("utf-8"))["staged"])
    ns = {}
    exec((staged / "main.py").read_text("utf-8"), ns)
    return ns["main"](str(staged), str(C.Paths.root), restart=False)

def finalize(cfg, ver):
    """升级后自检：校验版本、清理暂存、裁剪旧备份"""
    root = C.Paths.root
    pend = root / ".update_pending.json"
    if pend.exists():
        info = json.loads(pend.read_text("utf-8"))
        cur = C.Config(C.Paths.config).load().version
        if C.is_newer(cur, "0.0.0.0") and cur != info.get("version") and ver != cur:
            print(f"警告: 期望 {info.get('version')} 实际 {cur}（可手动回滚 {info.get('backup')}）")
        pend.unlink(missing_ok=True)
    for d in (root / ".staging").glob("*"):
        shutil.rmtree(d, ignore_errors=True)
    keep = int(cfg.get("update.keep_backup", 5))
    baks = sorted((root / ".backup").iterdir()) if (root / ".backup").exists() else []
    for d in baks[:-keep] if keep > 0 else []:
        shutil.rmtree(d, ignore_errors=True)

def check_and_apply(app, cfg):
    """GUI 入口：发现更新→确认→暂存→执行包内安装器"""
    from tkinter import messagebox
    pkg_dir = C.Paths.root / cfg.get("update.package_dir", "updates")
    pkgs = [p for p in scan(pkg_dir) if C.is_newer(f"{p.version};[{p.released}]",
                                                  f"{cfg.version};[{cfg.released}]")]
    cfg.set("update.last_check", time.strftime("%Y-%m-%d %H:%M:%S"))
    if not pkgs:
        return None
    best = max(pkgs, key=lambda p: C.version_key(f"{p.version};[{p.released}]"))
    if not messagebox.askyesno("发现更新", f"NeoTry {best.version} 可用（当前 {cfg.version}）。\n"
                                          f"包: {best.path.name}\n是否立即更新？"):
        return best
    try:
        staged = stage(best)
        (C.Paths.root / ".staging_pending.json").write_text(
            json.dumps({"staged": str(staged), "version": best.version}, ensure_ascii=False), "utf-8")
        messagebox.showinfo("更新中", "正在替换程序文件，应用将自动重启…")
        run_package(staged)
        app.destroy()
    except Exception as e:
        messagebox.showerror("更新失败", str(e))
    return best

def pack(version, released, out_dir: Path):
    """开发用：把当前工程打成更新包（main.py=安装器, resources/=新代码, iconfig.con=版本）"""
    out_dir.mkdir(parents=True, exist_ok=True)
    build = out_dir / f"neotry-{version}"
    if build.exists():
        shutil.rmtree(build)
    (build / "resources").mkdir(parents=True)
    for rel in ["main.py", "libs", "mods", "helps", "neo.icon", "donate.html", "neotry.bat"]:
        s = C.Paths.root / rel
        if s.is_dir():
            shutil.copytree(s, build / "resources" / rel, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        elif s.exists():
            shutil.copy2(s, build / "resources" / rel)
    (build / "main.py").write_text(INSTALLER, "utf-8")
    meta = {"meta": {"name": C.APP, "version": version, "released": released, "channel": "stable"}}
    (build / "iconfig.con").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    zip_path = out_dir / f"neotry-update-{version}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for it in build.rglob("*"):
            if it.is_file():
                z.write(it, it.relative_to(build.parent))
    shutil.rmtree(build)
    return zip_path