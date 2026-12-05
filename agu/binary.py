"""Layer 1: same-length string rename inside the Go `language_server` binary.

Two 10-char field rename rewrites (matching confeden/Antigravity):
    ineligible      -> inexigible        (protobuf field name + Go json tag)
    ineligible_tiers-> inexigible_tiers  (kept via the plural rule below)
Because every replacement is byte-for-byte equal length, PE/Mach-O/ELF offsets,
relocations and code signatures-of-layout are untouched and the revert is exact.
The client then no longer receives an `ineligible` field it can gate on.
"""
from __future__ import annotations
import hashlib, os, sys, shutil, subprocess, tempfile
from dataclasses import dataclass

# from -> to, all equal length (asserted at import).
RENAMES = [
    (b"ineligible", b"inexigible"),
    (b"ineligible_tiers", b"inexigible_tiers"),
]
for _f, _t in RENAMES:
    assert len(_f) == len(_t), (_f, _t)

PROXY_RENAMES = [(b"https_proxy", b"AG_LS_PROXY")]  # optional local-proxy route
for _f, _t in PROXY_RENAMES:
    assert len(_f) == len(_t)


def _replace_all(data: bytearray, frm: bytes, to: bytes) -> int:
    n, start = 0, 0
    while True:
        i = data.find(frm, start)
        if i < 0:
            break
        data[i:i + len(frm)] = to
        n += 1
        start = i + len(frm)
    return n


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def app_running() -> bool:
    """True if any Antigravity / language_server process is alive."""
    if os.name == "nt":
        try:
            r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True)
            out = r.stdout.lower()
            return ("antigravity.exe" in out) or ("language_server.exe" in out)
        except OSError:
            return False
    try:
        r = subprocess.run(["pgrep", "-fl", "Antigravity|language_server"],
                           capture_output=True, text=True)
        return r.returncode == 0 and bool(r.stdout.strip())
    except OSError:
        return False


def is_macho(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            m = f.read(4)
        return m in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce")
    except OSError:
        return False


@dataclass
class State:
    path: str
    exists: bool
    patched: bool      # field rename present
    proxy_route: bool  # proxy var rename present
    note: str = ""


def status(path: str) -> State:
    if not os.path.isfile(path):
        return State(path, False, False, False, "not found")
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        data = f.read()
    patched = (b"inexigible" in data) or (b"inexigible_tiers" in data)
    proxy = b"AG_LS_PROXY" in data
    return State(path, True, patched, proxy, f"{size} bytes")


def _resign_macos(path: str) -> str:
    """Ad-hoc sign the binary, then the enclosing .app, strip quarantine."""
    log = []
    bundle = None
    parts = os.path.realpath(path).split(os.sep)
    if "Contents" in parts:
        bundle = os.sep.join(parts[:parts.index("Contents")])
    for cmd in (["codesign", "-f", "-s", "-", path],):
        r = subprocess.run(cmd, capture_output=True, text=True)
        log.append(f"codesign bin rc={r.returncode} {r.stderr.strip()[:120]}")
    if bundle:
        r = subprocess.run(["codesign", "-f", "-s", "-", bundle], capture_output=True, text=True)
        log.append(f"codesign app rc={r.returncode}")
        subprocess.run(["xattr", "-cr", bundle], capture_output=True)
    return "; ".join(log)


def _atomic_write(path: str, data: bytes, resign: bool) -> str:
    d = os.path.dirname(os.path.realpath(path))
    fd, tmp = tempfile.mkstemp(prefix=".agu-", dir=d)
    os.close(fd)
    try:
        with open(tmp, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, os.stat(path).st_mode)
        if resign and is_macho(tmp):
            subprocess.run(["codesign", "-f", "-s", "-", tmp], capture_output=True)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def patch(path: str, proxy_route: bool = False, resign: bool = True) -> State:
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, "rb") as f:
        data = bytearray(f.read())
    size0 = len(data)

    counts = {}
    for frm, to in RENAMES:
        counts[frm.decode()] = _replace_all(data, frm, to)
    if proxy_route:
        for frm, to in PROXY_RENAMES:
            _replace_all(data, frm, to)

    if len(data) != size0:  # cannot happen; guard against a future bad RENAME
        raise AssertionError("length changed - refusing to write")

    if not any(counts.values()) and not proxy_route:
        return status(path)  # nothing matched (unsupported build)

    # already in the target state? skip the 210 MB rewrite
    st0 = status(path)
    if st0.patched and (st0.proxy_route or not proxy_route) and not any(counts.values()):
        return st0

    _atomic_write(path, bytes(data), resign and sys.platform == "darwin")
    if resign and sys.platform == "darwin":
        _resign_macos(path)
    st = status(path)
    st.note = f"renames={counts}"
    return st


def restore(path: str, resign: bool = True) -> State:
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, "rb") as f:
        data = bytearray(f.read())
    for frm, to in RENAMES:
        _replace_all(data, to, frm)          # reverse
    for frm, to in PROXY_RENAMES:
        _replace_all(data, to, frm)
    _atomic_write(path, bytes(data), resign and sys.platform == "darwin")
    if resign and sys.platform == "darwin":
        _resign_macos(path)
    return status(path)
