"""Patchers for Antigravity IDE (main.js) and VS Code Antigravity Extension (extension.js).

Covers:
  - Antigravity IDE `resources/app/out/main.js`: neutralizes `isGoogleInternal`
    eligibility gate and clears Electron CachedData / Code Cache/js so the
    patched JS is compiled fresh.
  - VS Code `google.google-antigravity` `dist/extension.js`: skips binary
    re-download when already installed and pins `isChannelChanged = false`
    so the patched `~/.gemini/bin/agy` binary is not overwritten.

All writes keep a pristine `.orig` backup (never overwritten) and use atomic
temp-file replacement.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass

IDE_RE = re.compile(r"(resetIsTierGCPTos\(\),)this\.[A-Za-z_$0-9]+\.isGoogleInternal")
IDE_DONE = "resetIsTierGCPTos(),true"

VSCODE_PART1_ANCHOR = "outputChannel.appendLine('[INSTALL] Checking Antigravity releases...');"
VSCODE_PART1_RE = re.compile(
    r"(outputChannel\s*\.\s*appendLine\s*\(\s*"
    r"(['\"])\[INSTALL\]\s*Checking Antigravity releases[^'\"]*\2"
    r"\s*\)\s*;?)"
)
VSCODE_PART1_INJECT = (
    "{const __primary=options.targetPathOverride||getInstalledTargetPath();"
    "const __candidates=[__primary,"
    "(0,path_1.join)((0,path_1.dirname)(__primary),'antigravity'+((0,path_1.extname)(__primary)||''))];"
    "for(const __p of __candidates){if(__p&&await pathExists(__p)){"
    "outputChannel.appendLine('[INSTALL] Existing binary found at '+__p+'. "
    "Skipping version check and re-download.');return __p;}}}"
)
VSCODE_PART2_RE = re.compile(
    r"const\s+isChannelChanged\s*=\s*"
    r"manifestFetched\s*&&\s*lastInstalledUrl\s*!==\s*releaseBaseUrl\s*;"
)
VSCODE_PART2_DONE_RE = re.compile(r"const\s+isChannelChanged\s*=\s*false\s*;")
VSCODE_PART2_REPLACEMENT = "const isChannelChanged = false;"


@dataclass
class JsState:
    path: str
    exists: bool
    patched: bool
    has_backup: bool
    note: str = ""


def _atomic_write_text(path: str, content: str) -> None:
    d = os.path.dirname(os.path.realpath(path))
    fd, tmp = tempfile.mkstemp(prefix=".agu-js-", dir=d)
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _backup_once(path: str) -> str:
    bak = path + ".orig"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
    return bak


def _restore_from_backup(path: str) -> JsState:
    bak = path + ".orig"
    if not os.path.isfile(bak):
        raise FileNotFoundError(f"no backup at {bak}")
    with open(bak, "r", encoding="utf-8", errors="replace") as f:
        orig = f.read()
    _atomic_write_text(path, orig)
    os.unlink(bak)
    return JsState(path, True, False, False, "restored from .orig")


def _ide_cache_dirs() -> list[str]:
    home = os.path.expanduser("~")
    if os.name == "nt":
        bases = [
            os.path.expandvars(r"%USERPROFILE%\scoop\persist\antigravity-ide\data\user-data"),
            os.path.expandvars(r"%APPDATA%\Antigravity IDE"),
        ]
    elif sys.platform == "darwin":
        bases = [os.path.join(home, "Library", "Application Support", "Antigravity IDE")]
    else:
        cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
        bases = [os.path.join(cfg, "Antigravity IDE")]
    dirs = []
    for base in bases:
        dirs.append(os.path.join(base, "CachedData"))
        dirs.append(os.path.join(base, "Code Cache", "js"))
    return dirs


def clear_ide_caches() -> list[str]:
    cleared = []
    for d in _ide_cache_dirs():
        if os.path.isdir(d):
            try:
                shutil.rmtree(d)
                cleared.append(d)
            except OSError:
                pass
    return cleared


def _resign_enclosing_app_macos(path: str) -> str:
    if sys.platform != "darwin":
        return ""
    parts = os.path.realpath(path).split(os.sep)
    if "Contents" not in parts:
        return ""
    bundle = os.sep.join(parts[:parts.index("Contents")])
    r = subprocess.run(["codesign", "-f", "-s", "-", bundle], capture_output=True, text=True)
    subprocess.run(["xattr", "-cr", bundle], capture_output=True)
    return f"codesign app rc={r.returncode}"


# ---------- Antigravity IDE main.js ----------

def ide_main_status(path: str) -> JsState:
    if not os.path.isfile(path):
        return JsState(path, False, False, False, "not found")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    patched = (IDE_DONE in content) and not IDE_RE.search(content)
    return JsState(path, True, patched, os.path.isfile(path + ".orig"),
                   "patched" if patched else "original")


def patch_ide_main(path: str, resign: bool = True) -> JsState:
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    if (IDE_DONE in content) and not IDE_RE.search(content):
        return JsState(path, True, True, os.path.isfile(path + ".orig"), "already patched")
    new_content, count = IDE_RE.subn(r"\1true", content)
    if count == 0:
        raise ValueError("IDE gate pattern (isGoogleInternal) not found in main.js")
    _backup_once(path)
    _atomic_write_text(path, new_content)
    cleared = clear_ide_caches()
    note = f"{count} replacement(s)"
    if cleared:
        note += f"; cleared {len(cleared)} cache dir(s)"
    if resign and sys.platform == "darwin":
        note += "; " + _resign_enclosing_app_macos(path)
    return JsState(path, True, True, True, note)


def restore_ide_main(path: str, resign: bool = True) -> JsState:
    st = _restore_from_backup(path)
    clear_ide_caches()
    if resign and sys.platform == "darwin":
        st.note += "; " + _resign_enclosing_app_macos(path)
    return st


# ---------- VS Code Antigravity Extension extension.js ----------

def vscode_ext_status(path: str) -> JsState:
    if not os.path.isfile(path):
        return JsState(path, False, False, False, "not found")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    patched = (VSCODE_PART1_INJECT in content) and bool(VSCODE_PART2_DONE_RE.search(content))
    return JsState(path, True, patched, os.path.isfile(path + ".orig"),
                   "patched" if patched else "original")


def patch_vscode_ext(path: str) -> JsState:
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    if (VSCODE_PART1_INJECT in content) and bool(VSCODE_PART2_DONE_RE.search(content)):
        return JsState(path, True, True, os.path.isfile(path + ".orig"), "already patched")

    new_content = content
    parts_done = []

    if VSCODE_PART1_INJECT not in new_content:
        m = VSCODE_PART1_RE.search(new_content)
        if m:
            idx = m.end(1)
            new_content = new_content[:idx] + VSCODE_PART1_INJECT + new_content[idx:]
            parts_done.append("skip-redownload")
        else:
            idx = new_content.find(VSCODE_PART1_ANCHOR)
            if idx != -1:
                ins = idx + len(VSCODE_PART1_ANCHOR)
                new_content = new_content[:ins] + VSCODE_PART1_INJECT + new_content[ins:]
                parts_done.append("skip-redownload")

    if not VSCODE_PART2_DONE_RE.search(new_content) or VSCODE_PART2_RE.search(new_content):
        new_content, n = VSCODE_PART2_RE.subn(VSCODE_PART2_REPLACEMENT, new_content)
        if n:
            parts_done.append("pin-channel")

    if new_content == content:
        raise ValueError("VS Code extension patterns not found in extension.js")

    _backup_once(path)
    _atomic_write_text(path, new_content)
    return JsState(path, True, True, True, ", ".join(parts_done) or "patched")


def restore_vscode_ext(path: str) -> JsState:
    return _restore_from_backup(path)
