"""Safe update + auto-repatch: keep L1/L2/localization/IDE patches intact across updates.

After an app update the patched bundle is replaced, and macOS Squirrel/Electron
auto-update refuses to run once app.asar no longer carries Google's signature
('Code signature did not pass validation'). This module provides:
  1. `safe_update()`: snapshot active patches, quit app, install staged update,
     re-apply all previously active patches, re-sign, and relaunch cleanly.
  2. `repatch_from_prefs()`: idempotent re-patch after any external update
     (DMG, Homebrew, or installer).
  3. macOS `LaunchAgent` (`com.agu.repatch`) watching Antigravity's binary and
     `app.asar` so any external update is automatically re-patched.
"""
from __future__ import annotations

import glob
import json
import os
import plistlib
import shutil
import subprocess
import sys

from . import binary, discovery, ide_patch, localizer, logger

PREFS_PATH = os.path.expanduser("~/.agu_prefs.json")
WATCHER_LABEL = "com.agu.repatch"


def find_pending() -> list[str]:
    home = os.path.expanduser("~")
    cands = []
    if sys.platform == "darwin":
        cands += glob.glob(os.path.join(home, "Library", "Caches", "*ntigravity*", "pending", "*.zip"))
        cands += glob.glob(os.path.join(home, "Library", "Caches", "*antigravity*", "pending", "*.zip"))
        cands += glob.glob(os.path.join(home, "Library", "Caches", "com.google.antigravity.ShipIt", "update.*", "*.zip"))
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


def capture_patch_prefs(save: bool = True) -> dict:
    """Snapshot which patches are currently active so an update can restore them."""
    bins = [binary.status(t.path) for t in discovery.find_language_server()]
    apps = discovery.find_app()
    loc_lang = None
    if apps:
        ap = discovery.asar_in(apps[0].path)
        if ap and localizer.status(ap).get("patched"):
            loc_lang = "fa"
    ide_patched = any(ide_patch.ide_main_status(t.path).patched for t in discovery.find_ide_main_js())
    vsc_patched = any(ide_patch.vscode_ext_status(t.path).patched for t in discovery.find_vscode_extensions())
    prefs = {
        "l1": any(s.patched for s in bins) or not bins,
        "proxy_route": any(s.proxy_route for s in bins) or not bins,
        "localize_lang": loc_lang,
        "ide_main": ide_patched,
        "vscode_ext": vsc_patched,
    }
    if save:
        try:
            with open(PREFS_PATH, "w", encoding="utf-8") as f:
                json.dump(prefs, f, indent=2)
        except OSError:
            pass
    return prefs


def load_patch_prefs() -> dict:
    default = {"l1": True, "proxy_route": True, "localize_lang": None, "ide_main": False, "vscode_ext": False}
    if not os.path.isfile(PREFS_PATH):
        return default
    try:
        data = json.load(open(PREFS_PATH, encoding="utf-8"))
        if isinstance(data, dict):
            default.update(data)
    except Exception:
        pass
    return default


def repatch_from_prefs(prefs: dict | None = None) -> dict:
    """Re-apply saved patches (L1, localizer, IDE, VS Code) idempotently."""
    cfg = prefs if prefs is not None else load_patch_prefs()
    out: dict = {"ok": True, "l1": [], "localize": None, "ide_main": [], "vscode_ext": []}
    if cfg.get("l1", True):
        for t in discovery.find_language_server():
            try:
                st = binary.patch(t.path, proxy_route=bool(cfg.get("proxy_route", True)), resign=True)
                out["l1"].append({"path": t.path, "patched": st.patched, "proxy_route": st.proxy_route, "note": st.note})
            except Exception as e:
                out["ok"] = False
                out["l1"].append({"path": t.path, "error": str(e)})
    loc = cfg.get("localize_lang")
    if loc:
        apps = discovery.find_app()
        if apps:
            ap = discovery.asar_in(apps[0].path)
            if ap:
                bak = ap + ".orig"
                if not os.path.exists(bak):
                    shutil.copy2(ap, bak)
                dict_path = os.path.join(os.path.dirname(__file__), "..", "assets", f"{loc}.json")
                if os.path.isfile(dict_path):
                    res = localizer.apply(ap, dict_path)
                    if res.get("changed") and sys.platform == "darwin":
                        res["resign"] = binary._resign_macos(ap)
                    out["localize"] = res
    if cfg.get("ide_main"):
        for t in discovery.find_ide_main_js():
            out["ide_main"].append(ide_patch.patch_ide_main(t.path).__dict__)
    if cfg.get("vscode_ext"):
        for t in discovery.find_vscode_extensions():
            out["vscode_ext"].append(ide_patch.patch_vscode_ext(t.path).__dict__)
    try:
        logger.get_logger().info("repatch_from_prefs ok=%s out=%s", out["ok"], json.dumps(out, ensure_ascii=False))
    except Exception:
        pass
    return out


def safe_update(pkg_path: str | None = None, lang: str = "en") -> dict:
    """Snapshot active patches, quit Antigravity, install staged update, re-patch, and relaunch."""
    from . import auto
    pkg = pkg_path or (find_pending()[0] if find_pending() else None)
    if not pkg:
        return {"ok": False, "detail": "no staged update found"}
    prefs = capture_patch_prefs(save=True)
    log: dict = {"package": pkg, "prefs": prefs}
    log["quit"] = auto.quit_app()
    if "still running" in log["quit"]:
        return {"ok": False, "log": log, "detail": "Antigravity would not close; aborting update"}

    if sys.platform == "darwin":
        res = apply_macos(pkg)
    elif os.name == "nt":
        res = apply_windows(pkg, os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Antigravity"))
    else:
        res = apply_linux(pkg)
    log["install"] = res
    if not res.get("ok"):
        return {"ok": False, "log": log, "detail": res.get("detail", "install failed")}

    log["repatch"] = repatch_from_prefs(prefs)
    log["l2"] = auto.attempt_l2()
    log["relaunch"] = auto.relaunch(ag_ls_proxy=log["l2"].get("proxy"))
    ok = bool(res.get("ok") and log["repatch"].get("ok"))
    try:
        logger.get_logger().info("safe_update ok=%s log=%s", ok, json.dumps(log, ensure_ascii=False))
    except Exception:
        pass
    return {"ok": ok, "log": log}


def watcher_plist_path() -> str:
    return os.path.expanduser(f"~/Library/LaunchAgents/{WATCHER_LABEL}.plist")


def render_watcher_plist(python_exe: str, repo_root: str, watch_paths: list[str]) -> bytes:
    payload = {
        "Label": WATCHER_LABEL,
        "ProgramArguments": [python_exe, "-m", "agu", "update", "--repatch"],
        "WorkingDirectory": repo_root,
        "WatchPaths": watch_paths,
        "RunAtLoad": False,
        "ThrottleInterval": 5,
    }
    return plistlib.dumps(payload)


def watcher_status() -> dict:
    if sys.platform != "darwin":
        return {"supported": False, "installed": False, "path": None}
    p = watcher_plist_path()
    return {"supported": True, "installed": os.path.isfile(p), "path": p}


def install_watcher() -> dict:
    if sys.platform != "darwin":
        return {"ok": False, "detail": "LaunchAgent watcher is macOS-only"}
    capture_patch_prefs(save=True)
    watch_paths = [t.path for t in discovery.find_language_server()]
    apps = discovery.find_app()
    if apps:
        ap = discovery.asar_in(apps[0].path)
        if ap:
            watch_paths.append(ap)
    if not watch_paths:
        return {"ok": False, "detail": "no Antigravity target paths found to watch"}
    plist_path = watcher_plist_path()
    os.makedirs(os.path.dirname(plist_path), exist_ok=True)
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data = render_watcher_plist(sys.executable, repo_root, watch_paths)
    with open(plist_path, "wb") as f:
        f.write(data)
    subprocess.run(["launchctl", "unload", plist_path], capture_output=True)
    r = subprocess.run(["launchctl", "load", plist_path], capture_output=True, text=True)
    return {"ok": r.returncode == 0, "installed": True, "path": plist_path, "watching": watch_paths, "detail": f"launchctl load rc={r.returncode}"}


def remove_watcher() -> dict:
    if sys.platform != "darwin":
        return {"ok": False, "detail": "LaunchAgent watcher is macOS-only"}
    plist_path = watcher_plist_path()
    if os.path.isfile(plist_path):
        subprocess.run(["launchctl", "unload", plist_path], capture_output=True)
        os.unlink(plist_path)
    return {"ok": True, "installed": False, "path": plist_path}
