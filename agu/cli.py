#!/usr/bin/env python3
"""agu - Antigravity region-unlock CLI.

  agu status                 show targets and patch state
  agu patch   [--proxy]      L1 string-patch the Go binaries (--proxy: also AG_LS_PROXY)
  agu restore                revert the L1 patch
  agu doctor                 plan a permitted-region route for the gate hosts (L2)
  agu hosts   [--apply|--remove]   pin gate hosts to permitted-region addresses (root)
  agu proxy   <url>          point language_server at a permitted-region proxy (no root)
  agu localize [--lang fa]   inject the UI translator into app.asar
  agu unlocalize             remove the translator
  agu verify                 read the client's own log for the real gate verdict
  agu update [--apply]       install a staged update, then re-run `patch`
"""
from __future__ import annotations
import argparse, os, sys, json
from . import discovery, binary, network, localizer, health, update as upd


def _bins():
    return [t.path for t in discovery.find_language_server()]


def cmd_status(_):
    tg = discovery.all_targets()
    print("Antigravity installs:")
    for t in tg["app"]:
        print(f"  app  {t.path}")
    print("Patchable Go binaries:")
    any_bin = False
    for p in _bins():
        any_bin = True
        st = binary.status(p)
        tag = "PATCHED" if st.patched else "original"
        proxy = " +AG_LS_PROXY" if st.proxy_route else ""
        print(f"  {st.note:>12}  {tag}{proxy}  {p}")
    if not any_bin:
        print("  (none found - is Antigravity installed?)")
    for a in tg["app"]:
        ap = discovery.asar_in(a.path)
        if ap:
            ls = localizer.status(ap)
            print(f"  asar {ap}  -> {ls['detail']}")


def cmd_patch(args):
    bins = _bins()
    if not bins:
        print("no language_server found", file=sys.stderr); return 2
    if binary.app_running() and not args.force:
        print("Antigravity is running. Close it first (avoids a broken live session),")
        print("or pass --force to patch anyway (the next launch picks it up).")
        return 3
    for p in bins:
        try:
            st = binary.patch(p, proxy_route=args.proxy, resign=not args.no_resign)
            print(f"patched: {st.note}  {p}")
        except Exception as e:
            print(f"FAILED {p}: {e}", file=sys.stderr)
    return 0


def cmd_restore(args):
    rc = 0
    for p in _bins():
        try:
            st = binary.restore(p, resign=not args.no_resign)
            print(f"restored: {p} -> patched={st.patched}")
        except Exception as e:
            print(f"FAILED {p}: {e}", file=sys.stderr); rc = 1
    return rc


def cmd_doctor(_):
    print("Resolving gate hosts (DoH, falling back to system DNS)...\n")
    for host in network.GATE_HOSTS:
        ips = network.doh_resolve(host)
        src = "DoH"
        if not ips:
            ips = network.resolvable(host)
            src = "system-DNS (may be poisoned in a blocked region)"
        if not ips:
            print(f"  {host}: unresolved"); continue
        ranked = []
        for ip in ips:
            ranked.append((ip, network.probe_tcp(ip)))
        ranked.sort(key=lambda x: (x[1] is None, x[1] or 9e9))
        ip, ms = ranked[0]
        print(f"  {host}: {ip}  ({ms if ms is not None else 'unreachable'}s)  [{src}, {len(ips)} cand]")
    print("\nNote: a TCP probe cannot see the region gate (every exit answers 401/400).")
    print("Only `agu verify` (the client's own log) proves the account actually works.")
    print("In a blocked region, DoH/system DNS both fail or lie - Layer 2 needs a")
    print("permitted-region exit: `agu proxy http://host:port` (patched with --proxy).")
    return 0


def cmd_hosts(args):
    if args.remove:
        print(network.remove_hosts()); return 0
    plan = network.plan_hosts()
    if not plan:
        print("no reachable permitted-region address found", file=sys.stderr); return 1
    print("plan:", json.dumps(plan, indent=2))
    if args.apply:
        print(network.install_hosts(plan))
    else:
        print("\n(dry run) re-run with --apply (needs sudo)")
    return 0


def cmd_proxy(args):
    url = args.url
    if not url:
        print("usage: agu proxy http://host:port", file=sys.stderr); return 2
    print(network.set_proxy_var(url))
    print("Restart Antigravity. Only a build patched with --proxy reads AG_LS_PROXY.")
    return 0


def cmd_localize(args):
    apps = discovery.find_app()
    if not apps:
        print("no Antigravity app found", file=sys.stderr); return 2
    ap = discovery.asar_in(apps[0].path)
    if not ap:
        print("app.asar not found", file=sys.stderr); return 2
    import shutil
    bak = ap + ".orig"
    if not os.path.exists(bak):
        shutil.copy2(ap, bak)
    dict_path = os.path.join(os.path.dirname(__file__), "..", "assets", f"{args.lang}.json")
    r = localizer.apply(ap, dict_path)
    print(r["detail"]); return 0 if r["ok"] else 1


def cmd_unlocalize(_):
    apps = discovery.find_app()
    if not apps:
        print("no Antigravity app found", file=sys.stderr); return 2
    ap = discovery.asar_in(apps[0].path)
    bak = ap + ".orig"
    if os.path.exists(bak):
        import shutil
        shutil.copy2(bak, ap)
        print(f"restored app.asar from {bak}")
        return 0
    r = localizer.restore(ap)
    print(r["detail"]); return 0 if r["ok"] else 1


def cmd_verify(_):
    v = health.last_verdict()
    print(json.dumps(v, ensure_ascii=False, indent=2))
    return 0 if v["ok"] else (1 if v["ok"] is False else 3)


def cmd_update(args):
    pend = upd.find_pending()
    if not pend:
        print("no staged update found", file=sys.stderr); return 1
    print("staged:", pend[0])
    if not args.apply:
        print("(dry run) re-run with --apply"); return 0
    if sys.platform == "darwin":
        r = upd.apply_macos(pend[0])
    elif os.name == "nt":
        r = upd.apply_windows(pend[0], os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Antigravity"))
    else:
        r = upd.apply_linux(pend[0])
    print(r["detail"])
    print("Re-run `agu patch` afterwards (the update restores Google's original).")
    return 0 if r["ok"] else 1


def cmd_auto(args):
    from . import auto
    r = auto.run(localize_lang=args.lang)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r["ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="agu", description="Antigravity region-unlock toolkit")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)
    p = sub.add_parser("auto"); p.add_argument("--lang", default=None); p.set_defaults(fn=cmd_auto)
    p = sub.add_parser("patch"); p.add_argument("--proxy", action="store_true"); p.add_argument("--no-resign", action="store_true"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_patch)
    p = sub.add_parser("restore"); p.add_argument("--no-resign", action="store_true"); p.set_defaults(fn=cmd_restore)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sub.add_parser("hosts"); p.add_argument("--apply", action="store_true"); p.add_argument("--remove", action="store_true"); p.set_defaults(fn=cmd_hosts)
    p = sub.add_parser("proxy"); p.add_argument("url", nargs="?"); p.set_defaults(fn=cmd_proxy)
    p = sub.add_parser("localize"); p.add_argument("--lang", default="fa"); p.set_defaults(fn=cmd_localize)
    sub.add_parser("unlocalize").set_defaults(fn=cmd_unlocalize)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    p = sub.add_parser("update"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_update)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
