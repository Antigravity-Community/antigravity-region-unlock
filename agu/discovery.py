"""Locate Antigravity install targets across macOS / Windows / Linux."""
from __future__ import annotations
import os, sys, glob
from dataclasses import dataclass


@dataclass
class Target:
    kind: str          # 'app' | 'cli' | 'ide' | 'extension'
    path: str
    exists: bool


def _dedup_newest(paths):
    seen, out = set(), []
    for p in sorted({p for p in paths if os.path.exists(p)},
                    key=os.path.getmtime, reverse=True):
        k = os.path.realpath(p)
        if k not in seen:
            seen.add(k); out.append(p)
    return out


def _glob(*parts):
    hits = []
    for root in parts:
        hits += glob.glob(root)
    return hits


def find_app() -> list[Target]:
    """The Electron Antigravity 2.0 app bundle / install dir."""
    out = []
    if sys.platform == "darwin":
        for p in ("/Applications", os.path.expanduser("~/Applications")):
            out += glob.glob(os.path.join(p, "*ntigravity*.app"))
    elif os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        for p in (os.path.join(la, "Programs", "*ntigravity*"),
                  os.path.join(os.environ.get("ProgramFiles", ""), "*ntigravity*")):
            out += glob.glob(p)
    else:
        for pat in (
            "/opt/*ntigravity*",
            "/usr/lib/*ntigravity*",
            "/usr/share/*ntigravity*",
            "/snap/*ntigravity*/current",
            os.path.expanduser("~/.local/share/*ntigravity*"),
            os.path.expanduser("~/.local/share/flatpak/app/*ntigravity*/current/active/files"),
            "/var/lib/flatpak/app/*ntigravity*/current/active/files",
        ):
            out += glob.glob(pat)
    return [Target("app", p, True) for p in _dedup_newest(out)]


def language_server_in(app_path: str) -> str | None:
    """Path to the Go language_server inside an app bundle/install."""
    if sys.platform == "darwin":
        p = os.path.join(app_path, "Contents", "Resources", "bin", "language_server")
    elif os.name == "nt":
        p = os.path.join(app_path, "resources", "bin", "language_server.exe")
    else:
        p = os.path.join(app_path, "resources", "bin", "language_server")
    return p if os.path.isfile(p) else None


def asar_in(app_path: str) -> str | None:
    if sys.platform == "darwin":
        p = os.path.join(app_path, "Contents", "Resources", "app.asar")
    else:
        p = os.path.join(app_path, "resources", "app.asar")
    return p if os.path.isfile(p) else None


def find_language_server() -> list[Target]:
    """All Go language_server binaries (app + IDE extension + cli)."""
    hits = []
    for t in find_app():
        ls = language_server_in(t.path)
        if ls:
            hits.append(ls)
    # standalone CLI / IDE hub
    for name in ("agy", "language_server"):
        for d in (os.path.expanduser("~/.gemini/bin"), os.path.expanduser("~/.local/bin"),
                  "/usr/local/bin", "/opt/homebrew/bin",
                  os.path.join(os.environ.get("LOCALAPPDATA", ""), "agy", "bin")):
            for cand in (os.path.join(d, name), os.path.join(d, name + ".exe")):
                if os.path.isfile(cand):
                    hits.append(cand)
    return [Target("cli", p, True) for p in _dedup_newest(hits)]


def find_ide_main_js() -> list[Target]:
    """Locate Antigravity IDE main.js files inside discovered apps."""
    hits = []
    for t in find_app():
        cands = (
            [os.path.join(t.path, "Contents", "Resources", "app", "out", "main.js")]
            if sys.platform == "darwin"
            else [os.path.join(t.path, "resources", "app", "out", "main.js")]
        )
        for p in cands:
            if os.path.isfile(p):
                hits.append(p)
    if os.name == "nt":
        scoop = os.path.join(os.path.expanduser("~"), "scoop", "apps", "antigravity-ide", "current", "resources", "app", "out", "main.js")
        if os.path.isfile(scoop):
            hits.append(scoop)
    return [Target("ide", p, True) for p in _dedup_newest(hits)]


def find_ide_extension_js() -> list[Target]:
    """Locate Antigravity IDE built-in antigravity extension.js files."""
    hits = []
    for t in find_app():
        cands = (
            [os.path.join(t.path, "Contents", "Resources", "app", "extensions", "antigravity", "dist", "extension.js")]
            if sys.platform == "darwin"
            else [os.path.join(t.path, "resources", "app", "extensions", "antigravity", "dist", "extension.js")]
        )
        for p in cands:
            if os.path.isfile(p):
                hits.append(p)
    return [Target("ide_ext", p, True) for p in _dedup_newest(hits)]


def find_vscode_extensions() -> list[Target]:
    """Locate google.google-antigravity-* extension.js in VS Code / Cursor / Antigravity."""
    home = os.path.expanduser("~")
    ext_roots = [
        os.path.join(home, ".vscode", "extensions"),
        os.path.join(home, ".vscode-insiders", "extensions"),
        os.path.join(home, ".cursor", "extensions"),
        os.path.join(home, ".antigravity", "extensions"),
    ]
    hits = []
    for root in ext_roots:
        if os.path.isdir(root):
            hits += glob.glob(os.path.join(root, "google.google-antigravity-*", "dist", "extension.js"))
    return [Target("extension", p, True) for p in _dedup_newest(hits)]


def all_targets() -> dict:
    return {
        "app": find_app(),
        "language_server": find_language_server(),
        "ide_main": find_ide_main_js(),
        "ide_ext": find_ide_extension_js(),
        "vscode_ext": find_vscode_extensions(),
    }
