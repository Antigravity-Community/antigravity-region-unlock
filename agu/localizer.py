"""UI localization: inject a guarded DOM translator into the renderer.

Antigravity 2.0's UI is served remotely into a webview, so there is no static
HTML in app.asar to edit. The reliable hook is `dist/preload.js`, which runs in
every renderer frame. We prepend a self-contained translator (MutationObserver
that swaps visible text nodes via a dictionary) fenced by a marker so it is
applied once and removed cleanly.

Best-effort: survives relaunch, reverts from the pristine asar backup.
"""
from __future__ import annotations
import os, json
from .asar import Asar

MARK = b"/*[AGU_LOCALIZE]*/"
PRELOAD = "/dist/preload.js"


TERM = b"}}catch(e){}})();\n"


def _payload(dictionary: dict) -> bytes:
    return (
        MARK + b"\n;(function(){try{"
        b"var D=" + json.dumps(dictionary, ensure_ascii=False).encode("utf-8") + b";"
        b"function tr(t){var k=t&&t.trim();return (k&&D[k])?D[k]:t;}"
        b"function walk(n){if(n.nodeType===3){var v=tr(n.nodeValue);if(v!==n.nodeValue)n.nodeValue=v;}"
        b"else if(n.nodeType===1&&n.childNodes&&!/^(CODE|PRE|SCRIPT|STYLE|TEXTAREA)$/.test(n.tagName)){"
        b"for(var i=0;i<n.childNodes.length;i++)walk(n.childNodes[i]);}}"
        b"function run(){walk(document.body);}"
        b"document.addEventListener('DOMContentLoaded',run);"
        b"new MutationObserver(function(ms){ms.forEach(function(m){m.addedNodes.forEach(walk);});})"
        b".observe(document.documentElement,{childList:true,subtree:true});"
        + TERM
    )


def status(asar_path: str) -> dict:
    if not os.path.isfile(asar_path):
        return {"ok": False, "detail": "app.asar not found"}
    a = Asar.load(asar_path)
    if not a.exists(PRELOAD):
        return {"ok": False, "detail": "preload.js missing in asar"}
    present = MARK in a.read(PRELOAD)
    return {"ok": True, "patched": present, "detail": "injected" if present else "original"}


def apply(asar_path: str, dictionary_path: str) -> dict:
    dictionary = json.load(open(dictionary_path, encoding="utf-8"))
    a = Asar.load(asar_path)
    pre = a.read(PRELOAD)
    if MARK in pre:
        return {"ok": True, "changed": False, "detail": "already localized"}
    # keep original as first comment so restore is exact
    a.write(PRELOAD, _payload(dictionary) + pre)
    tmp = asar_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(a.dump())
    os.replace(tmp, asar_path)
    return {"ok": True, "changed": True, "detail": f"{len(dictionary)} strings injected"}


def restore(asar_path: str) -> dict:
    a = Asar.load(asar_path)
    pre = a.read(PRELOAD)
    if MARK not in pre:
        return {"ok": True, "changed": False, "detail": "not localized"}
    idx = pre.find(TERM)
    if idx == -1:
        return {"ok": False, "changed": False, "detail": "cannot locate injected block"}
    body = pre[idx + len(TERM):]
    a.write(PRELOAD, body)
    tmp = asar_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(a.dump())
    os.replace(tmp, asar_path)
    return {"ok": True, "changed": True, "detail": "restored"}
