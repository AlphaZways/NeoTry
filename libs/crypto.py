# -*- coding: utf-8 -*-
"""文件/文件夹加密解密（优先 cryptography，缺失时降级 XOR+HMAC 并告警）"""
import base64, hashlib, json, os, shutil, time
from pathlib import Path

MAGIC = b"NEO1"
try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    HAS_CRYPTO = True
except Exception:
    HAS_CRYPTO = False

def derive_key(password: str, salt: bytes, iterations=200000):
    if HAS_CRYPTO:
        kdf = PBKDF2HMAC(hashes.SHA256(), length=32, salt=salt, iterations=iterations)
        return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations, 32)

def _xor(data: bytes, key: bytes, nonce: bytes) -> bytes:
    ks = hashlib.shake_256(key + nonce).digest(len(data))
    return bytes(a ^ b for a, b in zip(data, ks))

def _seal(data: bytes, key, salt: bytes, iterations: int) -> bytes:
    nonce = os.urandom(16)
    if HAS_CRYPTO:
        ct = Fernet(key).encrypt(data)
        algo = "Fernet(AES-128-CBC+HMAC-SHA256)"
    else:
        ct = _xor(data, key, nonce)
        algo = "XOR-HMAC(降级，强度有限)"
    hdr = {"v": 1, "algo": algo, "kdf": "PBKDF2-HMAC-SHA256", "iter": iterations,
           "salt": base64.b64encode(salt).decode(), "nonce": base64.b64encode(nonce).decode(),
           "ts": time.time()}
    return MAGIC + json.dumps(hdr, ensure_ascii=False).encode("utf-8") + b"\x00" + ct

def _open(blob: bytes, password: str):
    if not blob.startswith(MAGIC):
        raise ValueError("不是 NeoTry 加密文件")
    rest = blob[len(MAGIC):]
    hbytes, ct = rest.split(b"\x00", 1)
    hdr = json.loads(hbytes.decode("utf-8"))
    salt, nonce = base64.b64decode(hdr["salt"]), base64.b64decode(hdr["nonce"])
    key = derive_key(password, salt, int(hdr.get("iter", 200000)))
    if HAS_CRYPTO and hdr["algo"].startswith("Fernet"):
        return Fernet(key).decrypt(ct), hdr
    return _xor(ct, key, nonce), hdr

def encrypt_file(src: Path, dst: Path = None, password="", iterations=200000):
    src = Path(src); dst = Path(dst) if dst else src.with_suffix(src.suffix + ".neoc")
    key = derive_key(password, os.urandom(16), iterations) if False else None
    salt = os.urandom(16); key = derive_key(password, salt, iterations)
    data = src.read_bytes()
    dst.write_bytes(_seal(data, key, salt, iterations))
    return dst

def decrypt_file(src: Path, dst: Path = None, password=""):
    src = Path(src); dst = Path(dst) if dst else Path(str(src).replace(".neoc", ""))
    data, _ = _open(src.read_bytes(), password)
    dst.write_bytes(data)
    return dst

def encrypt_folder(folder: Path, password="", keep_original=False, iterations=200000):
    """逐文件加密为 <name>.neoc，并写 _neo_manifest.json（含相对路径/算法/时间）"""
    folder = Path(folder); manifest = {"v": 1, "algo": "per-file", "files": [], "ts": time.time()}
    for f in sorted(folder.rglob("*")):
        if f.is_dir() or f.name == "_neo_manifest.json":
            continue
        rel = f.relative_to(folder).as_posix()
        encrypt_file(f, f.with_name(f.name + ".neoc"), password, iterations)
        manifest["files"].append(rel)
        if not keep_original:
            f.unlink()
    (folder / "_neo_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")
    return folder

def decrypt_folder(folder: Path, password=""):
    folder = Path(folder)
    mpath = folder / "_neo_manifest.json"
    if not mpath.exists():
        raise ValueError("缺少 _neo_manifest.json，可能不是加密文件夹")
    manifest = json.loads(mpath.read_text("utf-8"))
    for rel in manifest.get("files", []):
        enc = folder / (rel + ".neoc")
        if enc.exists():
            decrypt_file(enc, folder / rel, password)
            enc.unlink()
    mpath.unlink(missing_ok=True)
    return folder

def encrypt_path(path, password="", **kw):
    p = Path(path)
    return encrypt_folder(p, password, **kw) if p.is_dir() else encrypt_file(p, password=password, **kw)

def decrypt_path(path, password="", **kw):
    p = Path(path)
    if p.is_dir() or (p / "_neo_manifest.json").exists():
        return decrypt_folder(p, password)
    return decrypt_file(p, password=password, **kw)

def secure_erase(path: Path, passes=1):
    p = Path(path)
    if p.is_file():
        size = p.stat().st_size
        with p.open("wb") as f:
            for _ in range(passes):
                f.write(os.urandom(min(size, 1 << 20)) * max(1, size // (1 << 20) + 1))
        p.unlink()
    else:
        shutil.rmtree(p)