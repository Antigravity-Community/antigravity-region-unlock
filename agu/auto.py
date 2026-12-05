"""One-shot automation: quit the app, patch, re-sign, relaunch, attempt L2, verify.

No step needs a human. L2 (permitted-region exit) is only auto-applied when a
route is actually available (a proxy URL in ~/.agu_proxy or $AG_LS_PROXY, or
passwordless sudo for the hosts pin); otherwise it is reported as the one thing
still missing rather than faked.
"""
from __future__ import annotations
import os, sys, time, subprocess, json
from . import discovery, binary, network, health, logger


def _sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def quit_app(wait_s: int = 15) -> str:
    if not binary.app_running():
        return "not running"
    if sys.platform == "darwin":
        _sh(["osascript", "-e", 'tell application "Antigravity" to quit'])
    elif os.name == "nt":
        _sh(["taskkill", "/IM", "Antigravity.exe", "/T"])
    else:
        _sh(["pkill", "-TERM", "-f", "Antigravity"])
    deadline = time.time() + wait_s
    while time.time() < deadline:
        if not binary.app_running():
            return "quit cleanly"
        time.sleep(0.5)
    # graceful SIGTERM before SIGKILL so Electron/SQLite can flush state
    if sys.platform == "darwin":
        _sh(["pkill", "-TERM", "-f", "/Applications/Antigravity.app"])
        time.sleep(2.5)
        if not binary.app_running():
            return "quit cleanly (SIGTERM)"
        _sh(["pkill", "-9", "-f", "/Applications/Antigravity.app"])
    elif os.name == "nt":
        _sh(["taskkill", "/IM", "Antigravity.exe", "/T", "/F"])
    else:
        _sh(["pkill", "-9", "-f", "Antigravity"])
    time.sleep(1)
    return "force-killed" if not binary.app_running() else "still running (needs manual close)"


def relaunch(ag_ls_proxy: str | None = None) -> str:
    apps = discovery.find_app()
    if not apps:
        return "no app to launch"
    network.clean_stale_env()
    clean_env = network.clean_child_env(ag_ls_proxy=ag_ls_proxy)
    if sys.platform == "darwin":
        _sh(["open", "-a", apps[0].path], env=clean_env)
    elif os.name == "nt":
        subprocess.Popen([os.path.join(apps[0].path, "Antigravity.exe")], env=clean_env)
    else:
        subprocess.Popen([apps[0].path], env=clean_env)
    return f"launched {apps[0].path}"


def _proxy_url() -> str | None:
    env_px = (os.environ.get("AG_LS_PROXY") or "").strip()
    if env_px and not network.is_ephemeral_ls_proxy(env_px):
        return env_px
    p = os.path.expanduser("~/.agu_proxy")
    if os.path.isfile(p):
        v = open(p, encoding="utf-8").read().strip()
        if v and not network.is_ephemeral_ls_proxy(v):
            return v
    return None


def _save_proxy(url: str) -> None:
    try:
        with open(os.path.expanduser("~/.agu_proxy"), "w", encoding="utf-8") as f:
            f.write(url.strip() + "\n")
    except OSError:
        pass


def attempt_l2() -> dict:
    """Best-effort permitted-region routing with zero human steps. Trusts nothing
    on port-open: the proxy must complete a Google TLS handshake to the gate."""
    explicit = _proxy_url()
    explicit_err = None
    if explicit:
        proof = network.proxy_reaches_gate(explicit)
        if proof["ok"]:
            _save_proxy(explicit)
            return {"ok": True, "proxy": explicit, "detail": network.set_proxy_var(explicit), "proof": proof}
        explicit_err = proof.get("detail", "failed")

    url, proof = network.pick_working_proxy()
    if url:
        _save_proxy(url)
        return {"ok": True, "proxy": url, "detail": network.set_proxy_var(url), "proof": proof}

    # no proxy: try a hosts pin only with passwordless sudo (never prompt)
    if os.name != "nt" and _sh(["sudo", "-n", "true"]).returncode == 0:
        plan = network.plan_hosts()
        if plan:
            return {"ok": True, "detail": "hosts: " + network.install_hosts(plan), "proxy": None}
        return {"ok": False, "detail": "hosts: no reachable permitted-region address (blocked network)"}
    detail = f"no working local proxy ({proof.get('detail', '')}); set ~/.agu_proxy"
    if explicit_err:
        detail = f"configured proxy failed ({explicit_err}); fallback: {detail}"
    return {"ok": False, "detail": detail}


def run(localize_lang: str | None = None, lang: str = "en") -> dict:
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
            if ap:
                bak = ap + ".orig"
                if not os.path.exists(bak):
                    import shutil; shutil.copy2(ap, bak)
                res = localizer.apply(ap, os.path.join(os.path.dirname(__file__), "..", "assets", f"{localize_lang}.json"))
                if res.get("changed") and sys.platform == "darwin":
                    res["resign"] = binary._resign_macos(ap)
                log["localize"] = res

    log["l2"] = attempt_l2()
    log["relaunch"] = relaunch(ag_ls_proxy=log["l2"].get("proxy"))
    time.sleep(4)
    log["verify"] = health.last_verdict(lang)
    ok = all("FAILED" not in p for p in patched)
    try:
        from . import update as upd
        upd.capture_patch_prefs(save=True)
    except Exception:
        pass
    try:
        logger.get_logger().info("auto.run ok=%s log=%s", ok, json.dumps(log, ensure_ascii=False))
    except Exception:
        pass
    return {"ok": ok, "log": log}


def reset_all() -> dict:
    """Revert all L1/IDE/VS Code/UI patches, clear proxy config, and clean stale env vars."""
    from . import ide_patch, localizer
    log = {}
    if binary.app_running():
        log["quit"] = quit_app()

    l1_res = []
    for t in discovery.find_language_server():
        try:
            st = binary.restore(t.path, resign=True)
            l1_res.append({"path": t.path, "ok": True, "patched": st.patched})
        except Exception as e:
            l1_res.append({"path": t.path, "ok": False, "error": str(e)})
    log["l1"] = l1_res

    ide_res = []
    for t in discovery.find_ide_main_js():
        try:
            st = ide_patch.restore_ide_main(t.path)
            ide_res.append({"path": t.path, "ok": True, "patched": st.patched})
        except Exception as e:
            ide_res.append({"path": t.path, "ok": False, "error": str(e)})
    log["ide"] = ide_res

    vsc_res = []
    for t in discovery.find_vscode_extensions():
        try:
            st = ide_patch.restore_vscode_ext(t.path)
            vsc_res.append({"path": t.path, "ok": True, "patched": st.patched})
        except Exception as e:
            vsc_res.append({"path": t.path, "ok": False, "error": str(e)})
    log["vscode"] = vsc_res

    apps = discovery.find_app()
    if apps:
        ap = discovery.asar_in(apps[0].path)
        if ap:
            bak = ap + ".orig"
            if os.path.exists(bak):
                import shutil
                shutil.copy2(bak, ap)
                localizer._sync_asar_integrity(ap)
                localizer._clear_preload_cache()
                log["localize"] = {"ok": True, "detail": f"restored from {bak}"}
            else:
                log["localize"] = localizer.restore(ap)

    pfile = os.path.expanduser("~/.agu_proxy")
    if os.path.isfile(pfile):
        try:
            os.unlink(pfile)
            log["proxy_file"] = "removed"
        except OSError as e:
            log["proxy_file"] = str(e)
    log["clean_env"] = network.clean_stale_env()
    return {"ok": True, "log": log}
