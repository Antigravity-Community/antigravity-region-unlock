"""Manual update: after an app update the patched bundle is replaced, and macOS
Squirrel/Electron auto-update refuses to run once the app.asar no longer carries
Google's signature ('Code signature did not pass validation'). This installs a
staged update by hand and tells you to re-run `patch`.

It never fabricates success: it prints the exact command and returns its real
exit code.
"""
from __future__ import annotations
import os, sys, glob, subprocess


def find_pending() -> list[str]:
    home = os.path.expanduser("~")
    cands = []
    if sys.platform == "darwin":
        cands += glob.glob(os.path.join(home, "Library", "Caches", "*ntigravity*", "pending", "*.zip"))
        cands += glob.glob(os.path.join(home, "Library", "Caches", "*antigravity*", "pending", "*.zip"))
    elif os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        cands += glob.glob(os.path.join(la, "*ntigravity*", "pending", "*.zip"))
        cands += glob.glob(os.path.join(la, "Programs", "*ntigravity*", "pending", "*.zip"))
    else:
        cands += glob.glob(os.path.join(home, ".cache", "*ntigravity*", "pending", "*.zip"))
    return sorted(cands, key=os.path.getmtime, reverse=True)


def apply_macos(zip_path: str, dest: str = "/Applications") -> dict:
    if sys.platform != "darwin":
        return {"ok": False, "detail": "macOS only"}
    cmd = ["ditto", "-xk", zip_path, dest + os.sep]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return {"ok": r.returncode == 0, "detail": f"ditto rc={r.returncode} {r.stderr.strip()[:200]}"}


def apply_windows(zip_path: str, dest: str) -> dict:
    cmd = ["powershell", "-NoProfile", "-Command",
           f"Expand-Archive -LiteralPath '{zip_path}' -DestinationPath '{dest}' -Force"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return {"ok": r.returncode == 0, "detail": f"Expand-Archive rc={r.returncode}"}


def apply_linux(deb: str) -> dict:
    r = subprocess.run(["sudo", "dpkg", "-i", deb], capture_output=True, text=True)
    return {"ok": r.returncode == 0, "detail": f"dpkg rc={r.returncode}"}
