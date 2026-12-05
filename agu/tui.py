"""Interactive terminal menu & setup wizard for agu (stdlib only)."""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

from . import __version__, accounts, binary, discovery, health, i18n, localizer, network, ui


def _clear():
    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def _snapshot(lang: str) -> list[str]:
    bins = [t.path for t in discovery.find_language_server()]
    if bins:
        states = [binary.status(p) for p in bins]
        patched_n = sum(1 for s in states if s.patched)
        l1 = (
            ui.badge(f"{patched_n}/{len(states)} patched", "ok")
            if patched_n == len(states)
            else ui.badge(f"{patched_n}/{len(states)} patched", "warn")
        )
    else:
        l1 = ui.badge(i18n.tr("none_bin", lang), "bad")

    proxy_val = os.environ.get("AG_LS_PROXY", "").strip()
    if not proxy_val:
        pfile = os.path.expanduser("~/.agu_proxy")
        if os.path.isfile(pfile):
            try:
                proxy_val = open(pfile, encoding="utf-8").read().strip()
            except OSError:
                proxy_val = ""
    l2 = ui.badge(proxy_val, "info") if proxy_val else ui.badge("not configured", "dim")

    apps = discovery.find_app()
    asar_badge = ui.badge("not found", "dim")
    if apps:
        ap = discovery.asar_in(apps[0].path)
        if ap:
            ls = localizer.status(ap)
            asar_badge = ui.badge("injected" if ls.get("patched") else "original", "ok" if ls.get("patched") else "dim")

    v = health.last_verdict(lang if "lang" in dir() else "en")
    verdict_badge = (
        ui.badge("OK", "ok")
        if v["ok"] is True
        else (ui.badge("BLOCKED", "bad") if v["ok"] is False else ui.badge("UNKNOWN", "warn"))
    )

    return [
        f"{ui.bold('L1 Binary :')}  {l1}",
        f"{ui.bold('L2 Proxy  :')}  {l2}",
        f"{ui.bold('UI Asar   :')}  {asar_badge}",
        f"{ui.bold('Verdict   :')}  {verdict_badge}  {ui.dim(v.get('detail', ''))}",
    ]


def _wizard_proxy(lang: str):
    print()
    print(ui.info("Example: http://127.0.0.1:7890  (leave empty to cancel)"))
    url = input(ui.bold("Proxy URL: ")).strip()
    if not url:
        return
    with ui.Spinner("Testing TLS handshake to gate..."):
        proof = network.proxy_reaches_gate(url)
    if proof["ok"]:
        print(ui.badge("Proxy verified", "ok"), proof.get("detail", ""))
        print(network.set_proxy_var(url))
        try:
            with open(os.path.expanduser("~/.agu_proxy"), "w", encoding="utf-8") as f:
                f.write(url + "\n")
        except OSError:
            pass
    else:
        print(ui.badge("Proxy check failed", "bad"), proof.get("detail", ""))


def _wizard_accounts(lang: str, handlers: dict):
    while True:
        print()
        all_rows = []
        for sc in accounts.SCOPES:
            info = accounts.list_profiles(sc)
            for p in info["profiles"]:
                all_rows.append((sc, p["name"], p["active"]))
        if all_rows:
            trows = [
                [str(i), sc, ("● " if act else "  ") + nm, ui.ok("active") if act else ui.dim("saved")]
                for i, (sc, nm, act) in enumerate(all_rows, 1)
            ]
            print(ui.table(["#", "Scope", "Profile", "State"], trows))
        else:
            print(ui.dim("No saved accounts yet."))
        print()
        print("  1. + Login with Google (add account)")
        print("  2. Switch active account")
        print("  3. ⚡ Auto-switch to best available account")
        print("  4. Save current live session")
        print("  5. Delete saved account")
        print("  6. Check live quota / usage")
        choice = input(ui.bold("Accounts action (Enter to go back): ")).strip()
        if not choice:
            return
        if choice == "1" and "login" in handlers:
            nm = input(ui.bold("Profile name (optional, Enter for email): ")).strip() or None
            handlers["login"](SimpleNamespace(lang=lang, name=nm, no_browser=False, no_activate=False, json=False, quiet=False))
        elif choice == "2":
            if not all_rows:
                print(ui.warn("No saved profiles to switch."))
                continue
            idx = input(ui.bold("Enter # to switch: ")).strip()
            if idx.isdigit() and 1 <= int(idx) <= len(all_rows):
                sc, nm, _ = all_rows[int(idx) - 1]
                try:
                    accounts.switch_profile(sc, nm)
                    print(ui.ok(f"Switched {sc} -> {nm}"))
                except Exception as e:
                    print(ui.bad(str(e)))
        elif choice == "3":
            try:
                res = accounts.switch_best_profile("cli-manager")
                print(ui.ok(f"Active best account: {res['active']} (score={res['score']}%)"))
            except Exception as e:
                print(ui.bad(str(e)))
        elif choice == "4":
            sc = input(ui.bold("Scope (cli-manager / ide) [cli-manager]: ")).strip() or "cli-manager"
            nm = input(ui.bold("Profile name: ")).strip()
            if nm:
                try:
                    accounts.save_profile(sc, nm)
                    print(ui.ok(f"Saved {sc} -> {nm}"))
                except Exception as e:
                    print(ui.bad(str(e)))
        elif choice == "5":
            if not all_rows:
                continue
            idx = input(ui.bold("Enter # to delete: ")).strip()
            if idx.isdigit() and 1 <= int(idx) <= len(all_rows):
                sc, nm, _ = all_rows[int(idx) - 1]
                try:
                    accounts.delete_profile(sc, nm)
                    print(ui.ok(f"Deleted {sc} -> {nm}"))
                except Exception as e:
                    print(ui.bad(str(e)))
        elif choice == "6" and "quota" in handlers:
            handlers["quota"](SimpleNamespace(lang=lang, scope=None, name=None, json=False, quiet=False))


def _wizard_lang(lang: str) -> str:
    print()
    codes = list(i18n.LANGS)
    for idx, code in enumerate(codes, 1):
        mark = ui.ok(" *") if code == lang else ""
        print(f"  {ui.info(str(idx))}. {i18n.NAMES[code]} ({code}){mark}")
    choice = input(ui.bold("Select language number/code (Enter to cancel): ")).strip()
    if not choice:
        return lang
    if choice.isdigit() and 1 <= int(choice) <= len(codes):
        choice = codes[int(choice) - 1]
    if choice in i18n.TR:
        print(i18n.save(choice))
        return choice
    print(ui.bad(f"unknown language: {choice}"))
    return lang


def run(lang: str, handlers: dict) -> int:
    """Launch the interactive control center loop."""
    while True:
        _clear()
        print(ui.banner("agu", i18n.tr("desc", lang), __version__))
        print()
        print(ui.card(i18n.tr("menu_title", lang), _snapshot(lang), tone="accent"))
        print()

        items = [
            ("1", "auto", i18n.tr("h_auto", lang) if "h_auto" in i18n.EN else "one-shot: quit, patch, relaunch, L2, verify"),
            ("2", "status", i18n.tr("h_status", lang)),
            ("3", "doctor", i18n.tr("h_doctor", lang)),
            ("4", "proxy", i18n.tr("h_proxy", lang)),
            ("5", "patch", i18n.tr("h_patch", lang)),
            ("6", "localize", i18n.tr("h_localize", lang)),
            ("7", "verify", i18n.tr("h_verify", lang)),
            ("8", "lang", f"{i18n.NAMES[lang]} ({lang})"),
            ("9", "ui", i18n.tr("h_ui", lang)),
            ("10", "ide", i18n.tr("m_ide", lang)),
            ("11", "vscode", i18n.tr("m_vscode", lang)),
            ("12", "accounts", i18n.tr("m_accounts", lang) + " / " + i18n.tr("m_login", lang)),
            ("13", "quota", i18n.tr("m_quota", lang)),
            ("14", "clean-env", i18n.tr("m_clean_env", lang)),
            ("15", "reset", i18n.tr("web_reset_all", lang)),
        ]
        rows = [[ui.bold(ui.info(num)), ui.bold(cmd), desc] for num, cmd, desc in items]
        print(ui.table(["#", "Command", "Description"], rows, alignments=["right", "left", "left"]))
        print()

        try:
            raw = input(ui.bold(i18n.tr("menu_prompt", lang))).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if raw in ("q", "quit", "exit"):
            return 0
        if raw in ("r", "refresh", ""):
            continue

        print()
        if raw == "1":
            handlers["auto"](SimpleNamespace(lang=lang, ui_lang=lang if lang in ("fa",) else None, json=False, quiet=False))
        elif raw == "2":
            handlers["status"](SimpleNamespace(lang=lang, json=False, quiet=False))
        elif raw == "3":
            handlers["doctor"](SimpleNamespace(lang=lang, json=False, quiet=False))
        elif raw == "4":
            _wizard_proxy(lang)
        elif raw == "5":
            handlers["patch"](SimpleNamespace(lang=lang, proxy=True, no_resign=False, force=False, json=False, quiet=False))
        elif raw == "6":
            handlers["localize"](SimpleNamespace(lang=lang, ui_lang="fa", json=False, quiet=False))
        elif raw == "7":
            handlers["verify"](SimpleNamespace(lang=lang, json=False, quiet=False))
        elif raw == "8":
            lang = _wizard_lang(lang)
        elif raw == "9":
            handlers["ui"](SimpleNamespace(lang=lang, port=0, no_browser=False, json=False, quiet=False))
        elif raw == "10" and "ide" in handlers:
            handlers["ide"](SimpleNamespace(lang=lang, restore=False, path=None, json=False, quiet=False))
        elif raw == "11" and "vscode" in handlers:
            handlers["vscode"](SimpleNamespace(lang=lang, restore=False, path=None, json=False, quiet=False))
        elif raw == "12":
            _wizard_accounts(lang, handlers)
        elif raw == "13" and "quota" in handlers:
            handlers["quota"](SimpleNamespace(lang=lang, scope=None, name=None, json=False, quiet=False))
        elif raw == "14" and "clean_env" in handlers:
            handlers["clean_env"](SimpleNamespace(lang=lang, json=False, quiet=False))
        elif raw == "15" and "reset" in handlers:
            handlers["reset"](SimpleNamespace(lang=lang, json=False, quiet=False))
        else:
            print(ui.warn(f"Unknown option: {raw}"))

        print()
        try:
            input(ui.dim(i18n.tr("menu_press_enter", lang)))
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
