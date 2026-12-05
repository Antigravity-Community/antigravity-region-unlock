"""Verify the real gate verdict from Antigravity's own logs.

A TCP probe cannot see the region gate (every exit answers 401/400 alike). The
only trustworthy signals are in the client's logs:
    'streamGenerateContent ... ResponseID'      -> the model answered (unlocked)
    'User location is not supported'            -> still region-blocked
    'ineligible' / 'verify account'             -> local auth gate still firing
    'ECONNRESET' / 'ECONNREFUSED' on cloudcode  -> network/proxy path broken

Logs live in two places on macOS:
    ~/Library/Logs/Antigravity/*.log                      (active)
    ~/Library/Application Support/Antigravity/logs/<ts>/  (per-session)
"""
from __future__ import annotations
import os, sys, glob, re

PATTERNS = {
    "success": re.compile(rb"streamGenerateContent|ResponseID", re.I),
    "blocked": re.compile(rb"location is not supported", re.I),
    "auth":    re.compile(rb"ineligible|verify account|eligibility|not eligible", re.I),
    "neterr":  re.compile(rb"ECONNRESET|ECONNREFUSED|ETIMEDOUT|socket hang up", re.I),
    "gate":    re.compile(rb"cloudcode-pa", re.I),
}


def _dir_mtime(p: str) -> float:
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0.0


def log_files(limit: int = 8, fresh_hours: float = 6.0) -> list[str]:
    home = os.path.expanduser("~")
    files = []
    if sys.platform == "darwin":
        files += glob.glob(os.path.join(home, "Library", "Logs", "Antigravity", "*.log"))
        base = os.path.join(home, "Library", "Application Support", "Antigravity", "logs")
        for d in sorted(glob.glob(os.path.join(base, "*")), key=_dir_mtime, reverse=True)[:3]:
            files += glob.glob(os.path.join(d, "*.log"))
    elif os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        files += glob.glob(os.path.join(la, "Programs", "antigravity", "logs", "**", "*.log"), recursive=True)
        files += glob.glob(os.path.join(la, "Antigravity", "logs", "**", "*.log"), recursive=True)
    else:
        cfg = os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config"))
        files += glob.glob(os.path.join(cfg, "Antigravity", "logs", "**", "*.log"), recursive=True)
    # only fresh logs - a stale months-old ECONNRESET must not be read as current
    import time as _t
    cutoff = _t.time() - fresh_hours * 3600
    files = [f for f in files
             if os.path.getsize(f) < 50_000_000 and os.path.getmtime(f) >= cutoff]
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files[:limit]


VKEYS = {"no Antigravity log found - launch the app first": "v_no_log",
         "'User location is not supported' present - needs a permitted-region exit": "v_blocked",
         "model answered (streamGenerateContent/ResponseID) - unlocked": "v_ok",
         "local auth gate still firing - run `agu patch`": "v_auth",
         "network error on cloudcode-pa - proxy path not reaching Google end-to-end": "v_net",
         "no decisive verdict yet - send one message in the Antigravity chat, then re-run": "v_none"}


def last_verdict(lang: str = "en") -> dict:
    from . import i18n
    r = _last_verdict_raw()
    k = VKEYS.get(r.get("detail"))
    if k:
        r = dict(r, detail=i18n.tr(k, lang), key=k)
    return r


def _last_verdict_raw() -> dict:
    files = log_files()
    if not files:
        return {"ok": None, "detail": "no Antigravity log found - launch the app first"}
    blob, used = b"", []
    for f in files:
        try:
            with open(f, "rb") as fh:
                blob += fh.read()[-500_000:]
                used.append(os.path.basename(f))
        except OSError:
            continue
    has = {k: bool(p.search(blob)) for k, p in PATTERNS.items()}

    def last(k):
        return max((m.start() for m in PATTERNS[k].finditer(blob)), default=-1)

    ok_pos, blk_pos = last("success"), last("blocked")
    src = ",".join(used[:3])
    if has["blocked"] and blk_pos > ok_pos:
        return {"ok": False, "detail": "'User location is not supported' present - needs a permitted-region exit", "logs": src}
    if has["success"] and ok_pos >= 0:
        return {"ok": True, "detail": "model answered (streamGenerateContent/ResponseID) - unlocked", "logs": src}
    if has["auth"]:
        return {"ok": False, "detail": "local auth gate still firing - run `agu patch`", "logs": src}
    if has["neterr"] and has["gate"]:
        return {"ok": None, "detail": "network error on cloudcode-pa - proxy path not reaching Google end-to-end", "logs": src}
    return {"ok": None, "detail": "no decisive verdict yet - send one message in the Antigravity chat, then re-run", "logs": src}
