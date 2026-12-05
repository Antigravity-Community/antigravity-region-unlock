"""Verify the real gate verdict from the client's own log.

A TCP probe cannot see the region gate (every exit answers 401/400 alike). The
only trustworthy signals, straight from Antigravity's log, are:
    'streamGenerateContent ... ResponseID:'   -> the model answered (unlocked)
    'User location is not supported'          -> still region-blocked
This mirrors confeden's `ls_log` attribution.
"""
from __future__ import annotations
import os, sys, glob, re

SUCCESS = re.compile(rb"streamGenerateContent.*ResponseID", re.S)
BLOCKED = re.compile(rb"User location is not supported", re.I)
ELIG_FAIL = re.compile(rb"Eligibility check failed|Unable to verify account eligibility", re.I)


def log_dirs() -> list[str]:
    home = os.path.expanduser("~")
    cands = []
    if sys.platform == "darwin":
        cands += [os.path.join(home, "Library", "Application Support", "Antigravity", "logs"),
                  os.path.join(home, "Library", "Logs", "Antigravity")]
    elif os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        cands += [os.path.join(la, "Programs", "antigravity", "logs"),
                  os.path.join(la, "Antigravity", "logs")]
    else:
        cfg = os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config"))
        cands += [os.path.join(cfg, "Antigravity", "logs"), os.path.join(home, ".antigravity", "logs")]
    return [d for d in cands if os.path.isdir(d)]


def recent_logs(limit: int = 6) -> list[str]:
    files = []
    for d in log_dirs():
        files += glob.glob(os.path.join(d, "**", "*.log"), recursive=True)
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files[:limit]


def last_verdict() -> dict:
    files = recent_logs(1)
    if not files:
        return {"ok": None, "detail": "no Antigravity log found (open the app and send a message first)"}
    data = open(files[0], "rb").read()[-400_000:]
    # last occurrence wins
    last_ok = max((m.start() for m in SUCCESS.finditer(data)), default=-1)
    last_block = max((m.start() for m in BLOCKED.finditer(data)), default=-1)
    last_elig = max((m.start() for m in ELIG_FAIL.finditer(data)), default=-1)
    if last_ok > last_block and last_ok >= 0:
        return {"ok": True, "detail": f"model answered (see {os.path.basename(files[0])})"}
    if last_block >= 0 and last_block > last_ok:
        return {"ok": False, "detail": "still 'User location is not supported' — needs a permitted-region exit (network.py)"}
    if last_elig >= 0:
        return {"ok": False, "detail": "local eligibility check still failing — run `patch`"}
    return {"ok": None, "detail": "no verdict yet in the latest log"}
