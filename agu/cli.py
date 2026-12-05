#!/usr/bin/env python3
"""agu - Antigravity region-unlock CLI (multilingual, stdlib-only).

  agu                        open interactive control center
  agu status                 show targets and patch state
  agu patch   [--proxy]      L1 string-patch the Go binaries (--proxy: also the route var)
  agu restore                revert the L1 patch
  agu doctor                 plan a permitted-region route for the gate hosts (L2)
  agu hosts   [--apply|--remove]   pin gate hosts to permitted-region addresses (root)
  agu proxy   <url>          point language_server at a permitted-region proxy (no root)
  agu localize [--lang fa]   inject the UI translator into app.asar
  agu unlocalize             remove the translator
  agu verify                 read the client's own log for the real gate verdict
  agu update [--apply]       install a staged update, then re-run `patch`
  agu auto   [--lang fa]     one-shot: quit, patch, relaunch, L2, verify
  agu lang   [code]          show or set the interface language
  agu ui     [--port N]      open the local web dashboard

Language: --lang > $AGU_LANG > ~/.agu_lang > $LC_ALL/$LANG > en.
Colour: TTY only, honours NO_COLOR and AGU_COLOR=0|1.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

from . import __version__, accounts, binary, discovery, health, i18n, ide_patch, localizer, logger, network, proxy_server, tui, ui, update as upd, web


def _bins():
    return [t.path for t in discovery.find_language_server()]


def _t(key, lang, **kw):
    return i18n.tr(key, lang, **kw)


def _emit_json(data: dict):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_status(args):
    lang = args.lang
    tg = discovery.all_targets()
    bins = _bins()
    bin_rows = []
    bin_json = []
    for p in bins:
        st = binary.status(p)
        tag = ui.badge(_t("tag_patched", lang), "ok") if st.patched else ui.badge(_t("tag_original", lang), "dim")
        proxy = ui.info("+AG_LS_PROXY") if st.proxy_route else ui.dim("-")
        bin_rows.append([st.note, tag, proxy, ui.dim(ui.truncate(p, 52))])
        bin_json.append({"path": p, "patched": st.patched, "proxy_route": st.proxy_route, "note": st.note})

    asar_info = None
    if tg["app"]:
        ap = discovery.asar_in(tg["app"][0].path)
        if ap:
            asar_info = {"path": ap, **localizer.status(ap)}

    ide_json = []
    for t in tg.get("ide_main", []):
        st = ide_patch.ide_main_status(t.path)
        ide_json.append({"path": t.path, "patched": st.patched, "note": st.note})
    vsc_json = []
    for t in tg.get("vscode_ext", []):
        st = ide_patch.vscode_ext_status(t.path)
        vsc_json.append({"path": t.path, "patched": st.patched, "note": st.note})

    if getattr(args, "json", False):
        _emit_json({
            "version": __version__,
            "apps": [t.path for t in tg["app"]],
            "binaries": bin_json,
            "ide_main": ide_json,
            "vscode_ext": vsc_json,
            "asar": asar_info,
        })
        return 0

    if getattr(args, "quiet", False):
        return 0

    print(ui.banner("agu", _t("desc", lang), __version__))
    print()

    app_lines = [f"{ui.badge('app', 'info')}  {t.path}" for t in tg["app"]] or [ui.dim(_t("no_app", lang))]
    if asar_info:
        badge = ui.badge(asar_info["detail"], "ok" if asar_info.get("patched") else "dim")
        app_lines.append(f"{ui.badge('asar', 'accent')} {badge}  {ui.dim(asar_info['path'])}")
    print(ui.card(_t("status_title", lang), app_lines, tone="info"))
    print()

    print(ui.bold(_t("status_bins", lang)))
    if bin_rows:
        print(ui.table(["Size", "L1 State", "Route", "Binary Path"], bin_rows))
    else:
        print(ui.warn("  " + _t("none_bin", lang)))
    for item in ide_json:
        tag = ui.badge(_t("tag_patched", lang), "ok") if item["patched"] else ui.badge(_t("tag_original", lang), "dim")
        print(f"  {ui.badge('ide', 'accent')} {tag}  {ui.dim(ui.truncate(item['path'], 58))}")
    for item in vsc_json:
        tag = ui.badge(_t("tag_patched", lang), "ok") if item["patched"] else ui.badge(_t("tag_original", lang), "dim")
        print(f"  {ui.badge('vscode', 'info')} {tag}  {ui.dim(ui.truncate(item['path'], 58))}")
    return 0


def cmd_patch(args):
    lang = args.lang
    bins = _bins()
    if not bins:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": _t("no_ls", lang)})
        else:
            print(ui.bad(_t("no_ls", lang)), file=sys.stderr)
        return 2
    if binary.app_running() and not args.force:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": _t("running", lang)})
        else:
            print(ui.warn(_t("running", lang)))
        return 3
    results = []
    for p in bins:
        try:
            st = binary.patch(p, proxy_route=args.proxy, resign=not args.no_resign)
            results.append({"path": p, "ok": True, "note": st.note})
            if not getattr(args, "json", False) and not getattr(args, "quiet", False):
                print(ui.ok(_t("patched_ok", lang, note=st.note, p=p)))
        except Exception as e:
            results.append({"path": p, "ok": False, "error": str(e)})
            if not getattr(args, "json", False):
                print(ui.bad(_t("failed", lang, p=p, e=e)), file=sys.stderr)
    if getattr(args, "json", False):
        _emit_json({"ok": all(r["ok"] for r in results), "results": results})
    return 0


def cmd_restore(args):
    lang = args.lang
    rc = 0
    results = []
    for p in _bins():
        try:
            st = binary.restore(p, resign=not args.no_resign)
            results.append({"path": p, "ok": True, "patched": st.patched})
            if not getattr(args, "json", False) and not getattr(args, "quiet", False):
                print(ui.ok(_t("restored_ok", lang, p=p, st=st.patched)))
        except Exception as e:
            results.append({"path": p, "ok": False, "error": str(e)})
            if not getattr(args, "json", False):
                print(ui.bad(_t("failed", lang, p=p, e=e)), file=sys.stderr)
            rc = 1
    if getattr(args, "json", False):
        _emit_json({"ok": rc == 0, "results": results})
    return rc


def cmd_doctor(args):
    lang = args.lang
    is_json = getattr(args, "json", False)
    rows = []
    json_hosts = []

    def _probe_all():
        for host in network.GATE_HOSTS:
            ips = network.doh_resolve(host)
            src = "DoH"
            if not ips:
                ips = network.resolvable(host)
                src = "system-DNS"
            if not ips:
                rows.append([ui.bold(host), ui.dim("-"), ui.bad(_t("doctor_unres", lang)), ui.dim("-")])
                json_hosts.append({"host": host, "ip": None, "sec": None, "source": src, "candidates": 0})
                continue
            ranked = sorted(
                ((ip, network.probe_tcp(ip)) for ip in ips),
                key=lambda x: (x[1] is None, x[1] or 9e9),
            )
            ip, sec = ranked[0]
            rows.append([
                ui.bold(host),
                ui.info(ip),
                ui.latency_bar(sec),
                ui.dim(f"{src} ({len(ips)})"),
            ])
            json_hosts.append({"host": host, "ip": ip, "sec": sec, "source": src, "candidates": len(ips)})

    if is_json:
        _probe_all()
        _emit_json({"hosts": json_hosts})
        return 0

    with ui.Spinner(_t("doctor_resolving", lang)):
        _probe_all()

    print(ui.table(["Gate Host", "Best IP", "Latency", "Resolver"], rows))
    print()
    print(ui.dim(_t("doctor_notes", lang)))
    return 0


def cmd_hosts(args):
    lang = args.lang
    if args.remove:
        res = network.remove_hosts()
        if getattr(args, "json", False):
            _emit_json({"ok": True, "removed": res})
        else:
            print(ui.ok(_t("hosts_removed", lang)))
            print(res)
        return 0
    plan = network.plan_hosts()
    if not plan:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": _t("hosts_nores", lang)})
        else:
            print(ui.bad(_t("hosts_nores", lang)), file=sys.stderr)
        return 1
    if getattr(args, "json", False):
        applied = network.install_hosts(plan) if args.apply else None
        _emit_json({"ok": True, "plan": plan, "applied": applied})
        return 0
    print(ui.bold(_t("hosts_plan", lang)), json.dumps(plan, indent=2, ensure_ascii=False))
    if args.apply:
        print(network.install_hosts(plan))
    else:
        print(ui.warn(_t("hosts_dry", lang)))
    return 0


def cmd_proxy(args):
    lang = args.lang
    url = args.url
    if not url:
        print(ui.warn(_t("proxy_usage", lang)), file=sys.stderr)
        return 2
    if network.is_ephemeral_ls_proxy(url):
        msg = "refusing ephemeral Antigravity MITM proxy URL; use your real upstream proxy (e.g. http://127.0.0.1:10810)"
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": msg})
        else:
            print(ui.bad(msg), file=sys.stderr)
        return 2
    res = network.set_proxy_var(url)
    try:
        with open(os.path.expanduser("~/.agu_proxy"), "w", encoding="utf-8") as f:
            f.write(url.strip() + "\n")
    except OSError:
        pass
    if getattr(args, "json", False):
        _emit_json({"ok": True, "proxy": url, "detail": res})
    else:
        print(res)
        print(ui.info(_t("proxy_restart", lang)))
    return 0


def cmd_localize(args):
    lang = args.lang
    apps = discovery.find_app()
    if not apps:
        print(ui.bad(_t("no_app", lang)), file=sys.stderr)
        return 2
    ap = discovery.asar_in(apps[0].path)
    if not ap:
        print(ui.bad(_t("no_asar", lang)), file=sys.stderr)
        return 2
    bak = ap + ".orig"
    if not os.path.exists(bak):
        shutil.copy2(ap, bak)
    dict_path = os.path.join(os.path.dirname(__file__), "..", "assets", f"{args.ui_lang}.json")
    r = localizer.apply(ap, dict_path)
    if getattr(args, "json", False):
        _emit_json(r)
    else:
        print(ui.ok(r["detail"]) if r["ok"] else ui.bad(r["detail"]))
    return 0 if r["ok"] else 1


def cmd_unlocalize(args):
    lang = args.lang
    apps = discovery.find_app()
    if not apps:
        print(ui.bad(_t("no_app", lang)), file=sys.stderr)
        return 2
    ap = discovery.asar_in(apps[0].path)
    bak = ap + ".orig"
    if os.path.exists(bak):
        shutil.copy2(bak, ap)
        localizer._sync_asar_integrity(ap)
        localizer._clear_preload_cache()
        if getattr(args, "json", False):
            _emit_json({"ok": True, "detail": f"restored app.asar from {bak}"})
        else:
            print(ui.ok(f"restored app.asar from {bak}"))
        return 0
    r = localizer.restore(ap)
    if getattr(args, "json", False):
        _emit_json(r)
    else:
        print(ui.ok(r["detail"]) if r["ok"] else ui.bad(r["detail"]))
    return 0 if r["ok"] else 1


def cmd_verify(args):
    v = health.last_verdict(lang)
    ok = v["ok"]
    if getattr(args, "json", False):
        _emit_json(v)
        return 0 if ok else (1 if ok is False else 3)

    tone = "ok" if ok is True else ("bad" if ok is False else "warn")
    label = "OK" if ok is True else ("BLOCKED" if ok is False else "UNKNOWN")
    lines = [f"{ui.badge(label, tone)}  {v['detail']}"]
    if v.get("logs"):
        lines.append(ui.dim(f"logs: {v['logs']}"))
    print(ui.card("Log Verdict", lines, tone=tone))
    return 0 if ok else (1 if ok is False else 3)


def cmd_update(args):
    lang = args.lang
    if getattr(args, "watch_install", False):
        r = upd.install_watcher()
        if getattr(args, "json", False):
            _emit_json(r)
        else:
            print(ui.ok(r["detail"]) if r.get("ok") else ui.bad(r.get("detail", "failed")))
        return 0 if r.get("ok") else 1
    if getattr(args, "watch_remove", False):
        r = upd.remove_watcher()
        if getattr(args, "json", False):
            _emit_json(r)
        else:
            print(ui.ok("watcher removed") if r.get("ok") else ui.bad(r.get("detail", "failed")))
        return 0 if r.get("ok") else 1
    if getattr(args, "repatch", False):
        r = upd.repatch_from_prefs()
        if getattr(args, "json", False):
            _emit_json(r)
        else:
            print(ui.ok("re-patched from saved preferences") if r.get("ok") else ui.bad("re-patch had errors"))
        return 0 if r.get("ok") else 1

    pend = upd.find_pending()
    if not pend:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": _t("no_upd", lang), "watcher": upd.watcher_status()})
        else:
            print(ui.bad(_t("no_upd", lang)), file=sys.stderr)
        return 1
    if not args.apply:
        if getattr(args, "json", False):
            _emit_json({"staged": pend[0], "applied": False, "watcher": upd.watcher_status()})
        else:
            print(f"staged: {pend[0]}")
            print(ui.warn(_t("upd_dry", lang)))
        return 0
    r = upd.safe_update(pend[0], lang=lang)
    if getattr(args, "json", False):
        _emit_json(r)
    else:
        detail = r.get("detail") or f"updated + repatched: {pend[0]}"
        print(ui.ok(detail) if r.get("ok") else ui.bad(detail))
    return 0 if r.get("ok") else 1


def cmd_auto(args):
    from . import auto
    if getattr(args, "json", False):
        r = auto.run(localize_lang=args.ui_lang, lang=args.lang)
        _emit_json(r)
        return 0 if r.get("ok") else 1

    with ui.Spinner("Running auto-unlock sequence..."):
        r = auto.run(localize_lang=args.ui_lang)
    log_data = r.get("log", {})
    steps = ("quit", "patch", "localize", "l2", "relaunch", "verify")
    lines = []
    present = [k for k in steps if k in log_data]
    for idx, k in enumerate(present, 1):
        lines.append(ui.progress_bar(idx, len(present), f"{ui.bold(k)}: {log_data[k]}"))
    if not r.get("ok") and r.get("detail"):
        lines.append(ui.warn(r["detail"]))
    print(ui.card("Auto Unlock", lines, tone="ok" if r.get("ok") else "warn"))
    return 0 if r.get("ok") else 1


def cmd_lang(args):
    lang = args.lang
    if args.code:
        if args.code not in i18n.TR:
            print(ui.bad(f"unknown language: {args.code}"), file=sys.stderr)
            return 2
        msg = i18n.save(args.code)
        lang = args.code
        if not getattr(args, "json", False):
            print(ui.dim(msg))
    if getattr(args, "json", False):
        _emit_json({"lang": lang, "name": i18n.NAMES[lang], "available": list(i18n.LANGS)})
        return 0
    print(ui.ok(_t("lang_now", lang, l=i18n.NAMES[lang], n=lang)))
    print(ui.dim("  " + " | ".join(f"{i18n.NAMES[c]}:{c}" for c in i18n.LANGS)))
    return 0


def cmd_ui(args):
    return web.serve(port=args.port, lang=args.lang, open_browser=not args.no_browser)


def cmd_logs(args):
    lines = logger.tail(args.lines)
    if getattr(args, "json", False):
        _emit_json({"path": logger.log_path(), "lines": lines})
        return 0
    if not lines:
        print(ui.dim(f"No logs yet at {logger.log_path()}"))
        return 0
    print(ui.card(f"agu logs ({logger.log_path()})", lines, tone="info"))
    return 0


def cmd_ide(args):
    lang = args.lang
    paths = [args.path] if getattr(args, "path", None) else [t.path for t in discovery.find_ide_main_js()]
    if not paths:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": "Antigravity IDE main.js not found"})
        else:
            print(ui.warn("Antigravity IDE main.js not found"))
        return 2
    res = []
    for p in paths:
        try:
            st = ide_patch.restore_ide_main(p) if getattr(args, "restore", False) else ide_patch.patch_ide_main(p)
            res.append({"path": p, "ok": True, "patched": st.patched, "note": st.note})
            if not getattr(args, "json", False):
                print(ui.ok(f"IDE {st.note}: {p}"))
        except Exception as e:
            res.append({"path": p, "ok": False, "error": str(e)})
            if not getattr(args, "json", False):
                print(ui.bad(f"IDE failed ({p}): {e}"), file=sys.stderr)
    if getattr(args, "json", False):
        _emit_json({"ok": all(r["ok"] for r in res), "results": res})
    return 0 if all(r["ok"] for r in res) else 1


def cmd_vscode(args):
    paths = [args.path] if getattr(args, "path", None) else [t.path for t in discovery.find_vscode_extensions()]
    if not paths:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "detail": "VS Code Antigravity extension not found"})
        else:
            print(ui.warn("VS Code Antigravity extension not found"))
        return 2
    res = []
    for p in paths:
        try:
            st = ide_patch.restore_vscode_ext(p) if getattr(args, "restore", False) else ide_patch.patch_vscode_ext(p)
            res.append({"path": p, "ok": True, "patched": st.patched, "note": st.note})
            if not getattr(args, "json", False):
                print(ui.ok(f"VS Code ext {st.note}: {p}"))
        except Exception as e:
            res.append({"path": p, "ok": False, "error": str(e)})
            if not getattr(args, "json", False):
                print(ui.bad(f"VS Code ext failed ({p}): {e}"), file=sys.stderr)
    if getattr(args, "json", False):
        _emit_json({"ok": all(r["ok"] for r in res), "results": res})
    return 0 if all(r["ok"] for r in res) else 1


def cmd_accounts(args):
    scope = getattr(args, "scope", "cli-manager")
    action = getattr(args, "action", "list")
    name = getattr(args, "name", None)
    new_name = getattr(args, "new_name", None)
    try:
        if action in ("list", "ls"):
            out = accounts.list_profiles(scope)
        elif action == "save":
            if not name:
                raise accounts.AccountError("Missing profile name")
            out = accounts.save_profile(scope, name)
        elif action in ("use", "switch"):
            if not name:
                raise accounts.AccountError("Missing profile name")
            out = accounts.switch_profile(scope, name)
        elif action == "rename":
            if not name or not new_name:
                raise accounts.AccountError("Usage: accounts <scope> rename <old> <new>")
            out = accounts.rename_profile(scope, name, new_name)
        elif action in ("rm", "remove"):
            if not name:
                raise accounts.AccountError("Missing profile name")
            out = accounts.delete_profile(scope, name)
        elif action == "logout":
            out = accounts.logout_scope(scope)
        elif action == "login":
            if scope != "cli-manager":
                raise accounts.AccountError("Interactive Google OAuth login is supported for 'cli-manager' scope")
            out = accounts.login_oauth(
                name=name,
                activate=not getattr(args, "no_activate", False),
                open_browser=not getattr(args, "no_browser", False),
                on_url=lambda u: None if getattr(args, "json", False) else print(ui.info(f"Open in browser:\n  {u}")),
            )
        elif action == "auto-switch":
            out = accounts.switch_best_profile(scope)
        elif action == "export":
            data = accounts.export_profiles()
            if name:
                with open(name, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                out = {"ok": True, "path": name}
            else:
                out = data
        elif action == "import":
            if not name or not os.path.isfile(name):
                raise accounts.AccountError("Usage: accounts <scope> import <file.json>")
            with open(name, "r", encoding="utf-8") as f:
                payload = json.load(f)
            out = accounts.import_profiles(payload)
        elif action == "oauth-config":
            if not name or not new_name:
                raise accounts.AccountError("Usage: accounts <scope> oauth-config <client_id> <client_secret>")
            out = accounts.save_oauth_client(name, new_name)
        else:
            raise accounts.AccountError(f"Unknown action: {action}")
    except Exception as e:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "error": str(e)})
        else:
            print(ui.bad(str(e)), file=sys.stderr)
        return 1

    if getattr(args, "json", False):
        _emit_json(out)
        return 0
    if action in ("list", "ls"):
        rows = [[("● " if p["active"] else "  ") + p["name"], "active" if p["active"] else "saved"] for p in out["profiles"]]
        if rows:
            print(ui.table([f"Profile ({scope})", "State"], rows))
        else:
            print(ui.dim(f"No saved profiles for {scope} (live session: {out['has_live_session']})"))
    else:
        print(ui.ok(json.dumps(out, ensure_ascii=False)))
    return 0


def cmd_login(args):
    try:
        out = accounts.login_oauth(
            name=getattr(args, "name", None),
            activate=not getattr(args, "no_activate", False),
            open_browser=not getattr(args, "no_browser", False),
            on_url=lambda u: None if getattr(args, "json", False) else print(ui.info(f"Open in browser to sign in with Google:\n  {u}")),
        )
    except Exception as e:
        if getattr(args, "json", False):
            _emit_json({"ok": False, "error": str(e)})
        else:
            print(ui.bad(str(e)), file=sys.stderr)
        return 1
    if getattr(args, "json", False):
        _emit_json(out)
        return 0
    print(ui.ok(f"Logged in as {out.get('email') or out['name']} (profile: {out['name']}, active={out['activated']})"))
    return 0


def cmd_quota(args):
    lang = getattr(args, "lang", "en")
    data = accounts.fetch_quota(scope=getattr(args, "scope", None), name=getattr(args, "name", None), lang=lang)
    if getattr(args, "json", False):
        _emit_json(data)
        return 0
    for sc, rows in data.items():
        print(ui.bold(f"[{sc}]"))
        if not rows:
            print(ui.dim("  no active or saved sessions"))
            continue
        trows = []
        for r in rows:
            mark = "● " if r.get("active") else "  "
            label = i18n.tr("web_unsaved", lang) if r.get("name") == "__UNSAVED__" else r["name"]
            if not r.get("ok"):
                st = r.get("status") or "error"
                msg = r.get("issue") or r.get("error") or "error"
                badge = ui.warn(st) if st in ("limited", "network") else ui.bad(st)
                trows.append([mark + label, badge, msg])
                continue
            st = r.get("status", "ok")
            st_badge = ui.ok("ok") if st == "ok" else (ui.warn(f"limited ({r.get('next_reset_in') or '?'})") if st == "limited" else ui.bad(st))
            parts = []
            for g in r["groups"]:
                w5 = g["windows"].get("5h")
                ww = g["windows"].get("weekly")
                p5 = f"{w5['percent']}%" + (f" ({w5['reset_in']})" if w5 and w5.get("reset_in") else "") if w5 and w5.get("percent") is not None else "-"
                pw = f"{ww['percent']}%" + (f" ({ww['reset_in']})" if ww and ww.get("reset_in") else "") if ww and ww.get("percent") is not None else "-"
                parts.append(f"{g['name']}: 5h={p5} wk={pw}")
            trows.append([mark + label, st_badge, " | ".join(parts)])
        print(ui.table(["Account", "Status", "Quotas"], trows))
    return 0


def cmd_serve_proxy(args):
    relay = proxy_server.SmartRelay(
        host="127.0.0.1",
        port=args.port,
        upstream=getattr(args, "upstream", None),
    )
    port = relay.start(background=True)
    if getattr(args, "json", False):
        _emit_json({"ok": True, "url": f"http://127.0.0.1:{port}", "port": port})
        relay.stop()
        return 0
    print(ui.ok(f"SmartDNS CONNECT relay listening on http://127.0.0.1:{port} (Ctrl+C to stop)"))
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        relay.stop()
    return 0


def cmd_clean_env(args):
    res = network.clean_stale_env()
    if getattr(args, "json", False):
        _emit_json(res)
        return 0
    if res["removed"]:
        print(ui.ok("Removed stale proxy vars: " + ", ".join(res["removed"])))
    else:
        print(ui.dim("No stale HTTPS_PROXY/HTTP_PROXY vars found."))
    return 0


def cmd_reset(args):
    from . import auto
    res = auto.reset_all()
    if getattr(args, "json", False):
        _emit_json(res)
        return 0
    print(ui.ok("All patches, localization, and proxy settings reverted."))
    return 0


def _add_common(p):
    p.add_argument("--lang", default=None, help="interface language")
    p.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p.add_argument("-q", "--quiet", action="store_true", help="suppress non-essential output")
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="agu",
        description="Antigravity region-unlock toolkit (clean-room, stdlib-only)",
    )
    ap.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--lang", default=None, help="interface language")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument("-q", "--quiet", action="store_true", help="suppress non-essential output")

    sub = ap.add_subparsers(dest="cmd", required=False)

    _add_common(sub.add_parser("status", help="show targets and patch state")).set_defaults(fn=cmd_status)
    p = _add_common(sub.add_parser("patch", help="L1: string-patch Go binaries"))
    p.add_argument("--proxy", action="store_true")
    p.add_argument("--no-resign", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_patch)
    p = _add_common(sub.add_parser("restore", help="revert L1 patch"))
    p.add_argument("--no-resign", action="store_true")
    p.set_defaults(fn=cmd_restore)
    _add_common(sub.add_parser("doctor", help="L2: probe gate hosts")).set_defaults(fn=cmd_doctor)
    p = _add_common(sub.add_parser("hosts", help="L2: pin gate hosts in /etc/hosts"))
    p.add_argument("--apply", action="store_true")
    p.add_argument("--remove", action="store_true")
    p.set_defaults(fn=cmd_hosts)
    p = _add_common(sub.add_parser("proxy", help="L2: configure AG_LS_PROXY"))
    p.add_argument("url", nargs="?")
    p.set_defaults(fn=cmd_proxy)
    p = _add_common(sub.add_parser("localize", help="UI: inject translator into app.asar"))
    p.add_argument("--ui-lang", default="fa")
    p.set_defaults(fn=cmd_localize)
    _add_common(sub.add_parser("unlocalize", help="UI: restore pristine app.asar")).set_defaults(fn=cmd_unlocalize)
    _add_common(sub.add_parser("verify", help="read client logs for real verdict")).set_defaults(fn=cmd_verify)
    p = _add_common(sub.add_parser("update", help="apply staged update and auto-repatch"))
    p.add_argument("--apply", action="store_true")
    p.add_argument("--repatch", action="store_true", help="re-apply saved patches after an external update")
    p.add_argument("--watch-install", action="store_true", help="install macOS LaunchAgent to auto-repatch after updates")
    p.add_argument("--watch-remove", action="store_true", help="remove macOS auto-repatch LaunchAgent")
    p.set_defaults(fn=cmd_update)
    p = _add_common(sub.add_parser("auto", help="one-shot: quit, patch, relaunch, L2, verify"))
    p.add_argument("--ui-lang", default=None)
    p.set_defaults(fn=cmd_auto)
    p = _add_common(sub.add_parser("lang", help="show or set interface language"))
    p.add_argument("code", nargs="?", choices=list(i18n.LANGS))
    p.set_defaults(fn=cmd_lang)
    p = _add_common(sub.add_parser("ui", help="open local web dashboard"))
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--no-browser", action="store_true")
    p.set_defaults(fn=cmd_ui)
    p = _add_common(sub.add_parser("logs", help="show recent agu diagnostic logs"))
    p.add_argument("-n", "--lines", type=int, default=30)
    p.set_defaults(fn=cmd_logs)
    p = _add_common(sub.add_parser("ide", help="patch or restore Antigravity IDE main.js"))
    p.add_argument("--restore", action="store_true")
    p.add_argument("--path", default=None)
    p.set_defaults(fn=cmd_ide)
    p = _add_common(sub.add_parser("vscode", help="patch or restore Antigravity VS Code extension"))
    p.add_argument("--restore", action="store_true")
    p.add_argument("--path", default=None)
    p.set_defaults(fn=cmd_vscode)
    p = _add_common(sub.add_parser("accounts", help="manage multi-account profiles"))
    p.add_argument("scope", choices=list(accounts.SCOPES))
    p.add_argument("action", choices=["list", "ls", "login", "save", "use", "switch", "auto-switch", "rename", "rm", "remove", "logout", "export", "import", "oauth-config"])
    p.add_argument("name", nargs="?")
    p.add_argument("new_name", nargs="?")
    p.add_argument("--no-browser", action="store_true", help="print OAuth URL instead of opening browser")
    p.add_argument("--no-activate", action="store_true", help="save account without switching to it immediately")
    p.set_defaults(fn=cmd_accounts)
    p = _add_common(sub.add_parser("login", help="sign in with Google and save/activate account"))
    p.add_argument("name", nargs="?", help="optional profile name (defaults to Google email)")
    p.add_argument("--no-browser", action="store_true", help="print OAuth URL instead of opening browser")
    p.add_argument("--no-activate", action="store_true", help="save account without switching to it immediately")
    p.set_defaults(fn=cmd_login)
    p = _add_common(sub.add_parser("quota", help="show live 5h/weekly model quota"))
    p.add_argument("--scope", choices=list(accounts.SCOPES), default=None)
    p.add_argument("--name", default=None)
    p.set_defaults(fn=cmd_quota)
    p = _add_common(sub.add_parser("serve-proxy", help="run local SmartDNS CONNECT relay"))
    p.add_argument("--port", type=int, default=proxy_server.DEFAULT_PORT)
    p.add_argument("--upstream", default=None)
    p.set_defaults(fn=cmd_serve_proxy)
    _add_common(sub.add_parser("clean-env", help="remove stale HTTPS_PROXY/HTTP_PROXY vars")).set_defaults(fn=cmd_clean_env)
    _add_common(sub.add_parser("reset", help="revert all L1/IDE/UI patches and proxy config")).set_defaults(fn=cmd_reset)

    args = ap.parse_args(argv)
    args.explicit_lang = getattr(args, "lang", None)
    args.lang = i18n.resolve(args.explicit_lang)

    if not args.cmd:
        handlers = {
            "auto": cmd_auto,
            "status": cmd_status,
            "doctor": cmd_doctor,
            "patch": cmd_patch,
            "ide": cmd_ide,
            "vscode": cmd_vscode,
            "login": cmd_login,
            "accounts": cmd_accounts,
            "quota": cmd_quota,
            "clean_env": cmd_clean_env,
            "reset": cmd_reset,
            "localize": cmd_localize,
            "verify": cmd_verify,
            "ui": cmd_ui,
        }
        return tui.run(args.lang, handlers)

    logger.get_logger().info("cmd=%s lang=%s", args.cmd, args.lang)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
