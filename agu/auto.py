"""One-shot automation: quit the app, patch, re-sign, relaunch, attempt L2, verify.

No step needs a human. L2 (permitted-region exit) is only auto-applied when a
route is actually available (a proxy URL in ~/.agu_proxy or $AG_LS_PROXY, or
passwordless sudo for the hosts pin); otherwise it is reported as the one thing
still missing rather than faked.
"""
from __future__ import annotations
import os, sys, time, subprocess, json
from . import discovery, binary, network, health


def _sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def quit_app(wait_s: int = 15) -> str:
    if not binary.app_running():
        return "not running"
    if sys.platform == "darwin":
        _sh(["osascript", "-e", 'tell application "Antigravity" to quit'])
    elif os.name == "nt":
        _sh(["taskkill", "/IM", "Antigravity.exe", "/T", "/F"])
    else:
        _sh(["pkill", "-f", "Antigravity"])
    deadline = time.time() + wait_s
    while time.time() < deadline:
        if not binary.app_running():
            return "quit cleanly"
        time.sleep(0.5)
    # force
    if sys.platform == "darwin":
        _sh(["pkill", "-9", "-f", "Antigravity"])
    elif os.name == "nt":
        _sh(["taskkill", "/IM", "Antigravity.exe", "/T", "/F"])
    else:
        _sh(["pkill", "-9", "-f", "Antigravity"])
    time.sleep(1)
    return "force-killed" if not binary.app_running() else "still running (needs manual close)"


def relaunch() -> str:
    apps = discovery.find_app()
    if not apps:
        return "no app to launch"
    if sys.platform == "darwin":
        _sh(["open", "-a", apps[0].path])
    elif os.name == "nt":
        subprocess.Popen([os.path.join(apps[0].path, "Antigravity.exe")])
    else:
        subprocess.Popen([apps[0].path])
    return f"launched {apps[0].path}"


def _proxy_url() -> str | None:
    if os.environ.get("AG_LS_PROXY"):
        return os.environ["AG_LS_PROXY"]
    p = os.path.expanduser("~/.agu_proxy")
    if os.path.isfile(p):
        v = open(p).read().strip()
        return v or None
    return None


def attempt_l2() -> dict:
    """Best-effort permitted-region routing with zero human steps. Trusts nothing
    on port-open: the proxy must complete a Google TLS handshake to the gate."""
    explicit = _proxy_url()
    if explicit:
        proof = network.proxy_reaches_gate(explicit)
        if proof["ok"]:
            open(os.path.expanduser("~/.agu_proxy"), "w").write(explicit)
            return {"ok": True, "proxy": explicit, "detail": network.set_proxy_var(explicit), "proof": proof}
        return {"ok": False, "detail": f"configured proxy failed proof: {proof['detail']}"}

    url, proof = network.pick_working_proxy()
    if url:
        open(os.path.expanduser("~/.agu_proxy"), "w").write(url)
        return {"ok": True, "proxy": url, "detail": network.set_proxy_var(url), "proof": proof}

    # no proxy: try a hosts pin only with passwordless sudo (never prompt)
    if os.name != "nt" and _sh(["sudo", "-n", "true"]).returncode == 0:
        plan = network.plan_hosts()
        if plan:
            return {"ok": True, "detail": "hosts: " + network.install_hosts(plan), "proxy": None}
        return {"ok": False, "detail": "hosts: no reachable permitted-region address (blocked network)"}
    return {"ok": False, "detail": f"no working local proxy ({proof.get('detail','')}); set ~/.agu_proxy"}


def run(localize_lang: str | None = None) -> dict:
    log = {}
    log["quit"] = quit_app()
    if "still running" in log["quit"]:
        return {"ok": False, "log": log, "detail": "app would not close; aborting to avoid a broken session"}

    patched = []
    for p in [t.path for t in discovery.find_language_server()]:
        try:
            st = binary.patch(p, proxy_route=True, resign=True)
            patched.append(f"{p} ({st.note})")
        except Exception as e:
            patched.append(f"{p} FAILED: {e}")
    log["patch"] = patched

    if localize_lang:
        apps = discovery.find_app()
        if apps:
            from . import localizer
            ap = discovery.asar_in(apps[0].path)
            bak = ap + ".orig"
            if ap and not os.path.exists(bak):
                import shutil; shutil.copy2(ap, bak)
            if ap:
                log["localize"] = localizer.apply(ap, os.path.join(os.path.dirname(__file__), "..", "assets", f"{localize_lang}.json"))

    log["l2"] = attempt_l2()
    log["relaunch"] = relaunch()
    time.sleep(4)
    log["verify"] = health.last_verdict()
    ok = all("FAILED" not in p for p in patched)
    return {"ok": ok, "log": log}
