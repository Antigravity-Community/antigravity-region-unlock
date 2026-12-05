#!/usr/bin/env python3
"""Assert-based self-checks. Run: python3 tests/test_agu.py"""
import os, sys, tempfile, hashlib, shutil, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agu import binary, network, localizer, ui, i18n, cli, web, logger
from agu.asar import Asar
import io, json, contextlib, socket


def test_rename_roundtrip():
    blob = bytearray(b"xxineligibleyyineligible_tierszz")
    n = binary._replace_all(blob, b"ineligible", b"inexigible")
    assert n == 2, n
    # reverse must restore exactly
    binary._replace_all(blob, b"inexigible", b"ineligible")
    assert bytes(blob) == b"xxineligibleyyineligible_tierszz"
    # length invariant holds for every declared rename
    for f, t in binary.RENAMES + binary.PROXY_RENAMES:
        assert len(f) == len(t)


def test_hosts_idempotent():
    p = {"cloudcode-pa.googleapis.com": "1.2.3.4", "aicode.googleapis.com": "5.6.7.8"}
    base = "127.0.0.1 localhost\n::1 localhost\n"
    m1 = network.merge_block(base, p)
    m2 = network.merge_block(m1, p)
    assert m1 == m2, "second merge must not duplicate"
    assert m1.count(network.HOSTS_TAG) == 2
    assert network.strip_block(m1).strip() == base.strip()


def test_asar_roundtrip():
    hdr = {"files": {"dist": {"files": {"preload.js": {
        "size": 5,
        "offset": "0",
        "integrity": {
            "algorithm": "SHA256",
            "hash": hashlib.sha256(b"ORIG!").hexdigest(),
            "blockSize": 4194304,
            "blocks": [hashlib.sha256(b"ORIG!").hexdigest()],
        },
    }}}}}
    a = Asar(hdr, b"ORIG!")
    a.write("dist/preload.js", b"PATCHED")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "t.asar")
    with open(path, "wb") as f:
        f.write(a.dump())
    b = Asar.load(path)
    assert b.read("dist/preload.js") == b"PATCHED"
    meta = b._node("dist/preload.js")
    assert isinstance(meta["offset"], str)
    expected_hash = hashlib.sha256(b"PATCHED").hexdigest()
    assert meta["integrity"]["hash"] == expected_hash
    assert meta["integrity"]["blocks"] == [expected_hash]
    assert b.exists("dist/preload.js") and not b.exists("nope.js")


def test_localizer_inject_strip():
    payload = localizer._payload({"Goals": "اهداف"})
    assert payload.startswith(localizer.MARK)
    assert localizer.TERM in payload
    assert b"CODE|PRE|SCRIPT|STYLE|TEXTAREA" in payload
    original = b'"use strict";\n'
    combined = payload + original
    idx = combined.find(localizer.TERM)
    assert combined[idx + len(localizer.TERM):] == original
    if shutil.which("node"):
        with tempfile.NamedTemporaryFile(suffix=".js", delete=False) as f:
            f.write(combined)
            tmp_js = f.name
        try:
            r = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
        finally:
            os.unlink(tmp_js)


def test_localizer_syncs_asar_integrity():
    import plistlib
    with tempfile.TemporaryDirectory() as td:
        contents = os.path.join(td, "Antigravity.app", "Contents")
        res_dir = os.path.join(contents, "Resources")
        os.makedirs(res_dir)
        ap = os.path.join(res_dir, "app.asar")
        a = Asar({"files": {"dist": {"files": {"preload.js": {"size": 14, "offset": 0}}}}}, b'"use strict";\n')
        with open(ap, "wb") as f:
            f.write(a.dump())
        orig_hash = localizer._asar_header_sha256(ap)
        plist_path = os.path.join(contents, "Info.plist")
        with open(plist_path, "wb") as f:
            plistlib.dump({
                "ElectronAsarIntegrity": {
                    "Resources/app.asar": {"algorithm": "SHA256", "hash": orig_hash}
                }
            }, f)
        dict_path = os.path.join(td, "fa.json")
        with open(dict_path, "w", encoding="utf-8") as f:
            json.dump({"Goals": "اهداف"}, f)
        res = localizer.apply(ap, dict_path)
        assert res["ok"] and res["changed"]
        with open(plist_path, "rb") as f:
            pl = plistlib.load(f)
        assert pl["ElectronAsarIntegrity"]["Resources/app.asar"]["hash"] == localizer._asar_header_sha256(ap)
        assert pl["ElectronAsarIntegrity"]["Resources/app.asar"]["hash"] != orig_hash
        res2 = localizer.restore(ap)
        assert res2["ok"] and res2["changed"]
        with open(plist_path, "rb") as f:
            pl2 = plistlib.load(f)
        assert pl2["ElectronAsarIntegrity"]["Resources/app.asar"]["hash"] == localizer._asar_header_sha256(ap)


def test_localizer_all_languages_and_web_selector():
    assets_dir = os.path.join(os.path.dirname(__file__), "..", "assets")
    for code in localizer.SUPPORTED_LANGS:
        p = os.path.join(assets_dir, f"{code}.json")
        assert os.path.isfile(p), f"missing {p}"
        d = json.load(open(p, encoding="utf-8"))
        assert len(d) >= 150, code
        payload = localizer._payload(d, lang=code)
        if code in localizer.RTL_LANGS:
            assert b"setAttribute('dir','rtl')" in payload, code
        else:
            assert b"setAttribute('dir','rtl')" not in payload, code
        if shutil.which("node"):
            with tempfile.NamedTemporaryFile(suffix=".js", delete=False) as f:
                f.write(payload)
                tmp_js = f.name
            try:
                r = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True)
                assert r.returncode == 0, f"{code}: {r.stderr}"
            finally:
                os.unlink(tmp_js)
    html = web._render_html("tok", "en")
    assert 'id="uiLocLang"' in html
    for code in i18n.LANGS:
        assert f'value="{code}"' in html, code


def test_ui_width_and_components():
    colored = "\033[32mOK\033[0m"
    assert ui.strip_ansi(colored) == "OK"
    assert ui.display_width(colored) == 2
    padded = ui.pad(colored, 6)
    assert ui.display_width(padded) == 6
    c = ui.card("Title", ["line 1", "line 2"], width=30)
    assert "Title" in c and "line 1" in c
    tbl = ui.table(["Col1", "Col2"], [["a", "b"], ["cc", "ddd"]])
    assert "Col1" in tbl and "ddd" in tbl
    assert "100%" in ui.progress_bar(5, 5, "done")


def test_i18n_all_languages_complete():
    for k in i18n.KEYS:
        assert len(i18n.CAT[k]) == len(i18n.LANGS), k
        assert all(isinstance(x, str) and x for x in i18n.CAT[k]), k


def test_cli_json_status_and_lang():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(["status", "--json"])
    assert rc == 0
    data = json.loads(buf.getvalue())
    assert "version" in data and "binaries" in data

    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        rc2 = cli.main(["lang", "--json"])
    assert rc2 == 0
    data2 = json.loads(buf2.getvalue())
    assert data2["lang"] in i18n.LANGS


def test_web_render_html_rtl():
    html = web._render_html("tok123", "fa")
    assert 'dir="rtl"' in html and "tok123" in html
    assert "Vazirmatn" in html and "switchLang" in html
    html_en = web._render_html("tok123", "en")
    assert 'dir="ltr"' in html_en and '<option value="en" selected>' in html_en
    assert 'dir="ltr"' in html_en


def test_sha256_and_socks5_handshake():
    d = tempfile.mkdtemp()
    p = os.path.join(d, "sample.bin")
    with open(p, "wb") as f:
        f.write(b"abc")
    assert binary.sha256_file(p) == hashlib.sha256(b"abc").hexdigest()

    c_sock, s_sock = socket.socketpair()
    try:
        s_sock.sendall(b"\x05\x00\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")
        ok_s5, msg = network._socks5_connect(c_sock, "cloudcode-pa.googleapis.com", 443)
        assert ok_s5 and msg == "OK", msg
    finally:
        c_sock.close()
        s_sock.close()


def test_cli_logs_json():
    logger.get_logger().info("test_cli_logs_json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(["logs", "--json", "-n", "5"])
    assert rc == 0
    data = json.loads(buf.getvalue())
    assert "path" in data and isinstance(data["lines"], list)


def test_dashboard_js_parses():
    """The injected dashboard JS must be syntactically valid (no stray braces)."""
    import shutil, subprocess, tempfile
    from agu import web, i18n
    node = shutil.which("node")
    if not node:
        return  # node absent: covered by the ref/brace assertions below
    for lang in i18n.LANGS:
        h = web._render_html("tok", lang)
        js_src = h[h.rindex("<script>") + 8:h.rindex("</script>")]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js_src)
            path = f.name
        r = subprocess.run([node, "--check", path], capture_output=True, text=True)
        assert r.returncode == 0, (lang, r.stderr[:300])


def test_web_api_lang_query():
    """GET /api/status must accept a ?lang= query (the dashboard sends it)."""
    import re, subprocess, sys, time
    from agu import web, i18n
    assert 'api/status?lang=' in web._render_html("t", "fa")
    # route match must ignore the query string
    src = open(web.__file__, encoding="utf-8").read()
    assert 'parsed.path == "/api/status"' in src
    assert "collect_state(i18n.resolve(q))" in src


def test_web_localized_refs():
    import re, json
    from agu import web, i18n
    for lang in i18n.LANGS:
        h = web._render_html("tok", lang)
        assert "\u2014" not in h, lang
        m = re.search(r"const L = (\{.*?\});", h, re.S)
        assert m, lang
        D = json.loads(m.group(1))
        used = set(re.findall(r"L\.(\w+)", h))
        assert used <= set(D), (lang, used - set(D))
        assert all(D.values()), lang


def test_i18n_coverage():
    from agu import i18n
    for k in i18n.KEYS:
        assert len(i18n.CAT[k]) == len(i18n.LANGS), k
        for v in i18n.CAT[k]:
            assert v and "\u2014" not in v, (k, v)
    # every help string is translated, not English-copied, for fa/ar/ps
    for lang in ("fa", "ar", "ps"):
        for k in i18n.KEYS:
            assert i18n.TR[lang][k], (lang, k)
    assert i18n.tr("patched_ok", "fa", note="n", p="p").startswith("وصله شد")
    assert i18n.resolve("zh") == "zh" and i18n.is_rtl("ps") and not i18n.is_rtl("ko")


def test_ide_main_patch_and_restore():
    from agu import ide_patch
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "main.js")
        orig = "function f(){return resetIsTierGCPTos(),this.foo.isGoogleInternal?1:0;}"
        with open(p, "w", encoding="utf-8") as f:
            f.write(orig)
        assert not ide_patch.ide_main_status(p).patched
        st = ide_patch.patch_ide_main(p, resign=False)
        assert st.patched and os.path.isfile(p + ".orig")
        assert "resetIsTierGCPTos(),true?1:0" in open(p, encoding="utf-8").read()
        st2 = ide_patch.restore_ide_main(p, resign=False)
        assert not st2.patched and not os.path.exists(p + ".orig")
        assert open(p, encoding="utf-8").read() == orig


def test_vscode_ext_patch_and_restore():
    from agu import ide_patch
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "extension.js")
        orig = (
            "async function run(){"
            "outputChannel.appendLine('[INSTALL] Checking Antigravity releases...');"
            "const isChannelChanged = manifestFetched && lastInstalledUrl !== releaseBaseUrl;"
            "}"
        )
        with open(p, "w", encoding="utf-8") as f:
            f.write(orig)
        assert not ide_patch.vscode_ext_status(p).patched
        st = ide_patch.patch_vscode_ext(p)
        assert st.patched and ide_patch.vscode_ext_status(p).patched
        st2 = ide_patch.restore_vscode_ext(p)
        assert not st2.patched and open(p, encoding="utf-8").read() == orig


def test_smart_relay_allowlist():
    import socket
    from agu import proxy_server
    relay = proxy_server.SmartRelay(port=0)
    port = relay.start(background=True)
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2.0) as s:
            s.sendall(b"CONNECT evil.example.com:443 HTTP/1.1\r\nHost: evil.example.com:443\r\n\r\n")
            resp = s.recv(1024)
            assert b"403 Forbidden" in resp, resp
        with socket.create_connection(("127.0.0.1", port), timeout=2.0) as s:
            s.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
            resp = s.recv(1024)
            assert b"405 Method Not Allowed" in resp, resp
    finally:
        relay.stop()


def test_accounts_quota_parser_and_clean_env():
    from agu import accounts
    sample = {
        "response": {
            "groups": [
                {
                    "displayName": "Gemini Models",
                    "buckets": [
                        {"window": "5h", "remainingFraction": 0.75, "resetTime": "2026-12-05T18:00:00Z"},
                        {"window": "weekly", "remainingFraction": 0.5, "disabled": False},
                    ],
                },
                {
                    "displayName": "Claude & GPT",
                    "buckets": [
                        {"window": "5h", "remainingFraction": 0.0, "disabled": True},
                    ],
                },
            ]
        }
    }
    groups = accounts.parse_quota_summary(sample)
    assert len(groups) == 2
    assert groups[0]["name"] == "Gemini Models"
    assert groups[0]["windows"]["5h"]["percent"] == 75
    assert groups[0]["windows"]["weekly"]["percent"] == 50
    assert groups[1]["windows"]["5h"]["percent"] == 0
    assert groups[1]["windows"]["5h"]["disabled"] is True

    res = network.clean_stale_env()
    assert res["ok"] is True


def test_cli_new_commands_json():
    for argv in (
        ["status", "--json"],
        ["clean-env", "--json"],
        ["accounts", "cli-manager", "list", "--json"],
    ):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(argv)
        assert rc == 0, argv
        data = json.loads(buf.getvalue())
        assert isinstance(data, dict)
    # Verify status includes new ide_main and vscode_ext keys
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli.main(["status", "--json"])
    st = json.loads(buf.getvalue())
    assert "ide_main" in st and "vscode_ext" in st


def test_ephemeral_proxy_detection_and_clean_child_env():
    fake_env = {
        "PATH": "/usr/bin",
        "AG_LS_PROXY": "http://127.0.0.1:58664",
        "HTTPS_PROXY": "http://127.0.0.1:58664",
        "HTTP_PROXY": "http://127.0.0.1:58664",
        "SSL_CERT_FILE": "/var/folders/x/T/proxy_cert_12345.pem",
        "NODE_EXTRA_CA_CERTS": "/var/folders/x/T/proxy_cert_12345.pem",
    }
    assert network.is_ephemeral_ls_proxy("http://127.0.0.1:58664", fake_env) is True
    assert network.is_ephemeral_ls_proxy("http://127.0.0.1:10810", fake_env) is False
    assert network.is_ephemeral_ls_proxy("http://127.0.0.1:58664", {"PATH": "/usr/bin"}) is False

    cleaned = network.clean_child_env(fake_env, ag_ls_proxy="http://127.0.0.1:10810")
    assert cleaned["AG_LS_PROXY"] == "http://127.0.0.1:10810"
    assert "HTTPS_PROXY" not in cleaned
    assert "HTTP_PROXY" not in cleaned
    assert "SSL_CERT_FILE" not in cleaned
    assert "NODE_EXTRA_CA_CERTS" not in cleaned

    cleaned_none = network.clean_child_env(fake_env, ag_ls_proxy=None)
    assert "AG_LS_PROXY" not in cleaned_none


def test_auto_proxy_url_ignores_ephemeral():
    from agu import auto
    old_env = dict(os.environ)
    try:
        os.environ["AG_LS_PROXY"] = "http://127.0.0.1:58664"
        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:58664"
        os.environ["SSL_CERT_FILE"] = "/tmp/proxy_cert_999.pem"
        # Should NOT return the ephemeral port 58664
        px = auto._proxy_url()
        assert px != "http://127.0.0.1:58664", px
    finally:
        os.environ.clear()
        os.environ.update(old_env)


def test_accounts_issue_classification_and_reset_countdown():
    from agu import accounts
    assert accounts.format_reset_countdown(1000 + 27 * 60, now=1000) == "27m"
    assert accounts.format_reset_countdown(1000 + 2 * 3600 + 15 * 60, now=1000) == "2h 15m"
    assert accounts.format_reset_countdown(1000 + 3 * 86400 + 4 * 3600, now=1000) == "3d 4h"
    assert accounts.format_reset_countdown(900, now=1000) == "now"

    assert accounts.classify_account_issue("HTTP 403: VALIDATION_REQUIRED verify account")[0] == "verify"
    assert accounts.classify_account_issue("HTTP 400: User location is not supported")[0] == "region"
    assert accounts.classify_account_issue("HTTP 401: invalid_grant")[0] == "reauth"
    assert accounts.classify_account_issue("HTTP 429: RESOURCE_EXHAUSTED")[0] == "limited"
    assert accounts.classify_account_issue("Network or response error")[0] == "network"

    h_lim = accounts._summarize_groups_health([
        {"name": "Gemini", "windows": {"5h": {"percent": 0, "reset": time.time() + 1200, "disabled": False}}}
    ])
    assert h_lim["status"] == "limited" and h_lim["next_reset_in"] is not None

    h_ver = accounts._summarize_groups_health([
        {"name": "Gemini", "windows": {"5h": {"percent": 0, "reset": None, "disabled": True}}}
    ])
    assert h_ver["status"] == "verify"


def test_web_server_endpoints_and_ephemeral_rejection():
    import threading, urllib.request, urllib.error
    srv, tok = web.create_server(port=0, lang="fa")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        # Unauthorized API call returns 403
        try:
            urllib.request.urlopen(f"{base}/api/status")
            assert False, "expected 403"
        except urllib.error.HTTPError as e:
            assert e.code == 403

        req = urllib.request.Request(f"{base}/api/status?lang=fa", headers={"X-AGU-Token": tok})
        with urllib.request.urlopen(req, timeout=5) as r:
            st = json.loads(r.read().decode("utf-8"))
        assert "binaries" in st and "profiles" in st

        req_acc = urllib.request.Request(f"{base}/api/accounts", headers={"X-AGU-Token": tok})
        with urllib.request.urlopen(req_acc, timeout=20) as r:
            acc = json.loads(r.read().decode("utf-8"))
        assert acc["ok"] is True and "quota" in acc
    finally:
        srv.shutdown()
        srv.server_close()


def test_auto_attempt_l2_fallback():
    from unittest import mock
    from agu import auto
    with mock.patch.object(auto, "_proxy_url", return_value="http://127.0.0.1:59999"), \
         mock.patch.object(network, "proxy_reaches_gate", return_value={"ok": False, "detail": "refused"}), \
         mock.patch.object(network, "pick_working_proxy", return_value=("http://127.0.0.1:10810", {"ok": True})), \
         mock.patch.object(network, "set_proxy_var", return_value="ok"), \
         mock.patch.object(auto, "_save_proxy"):
        res = auto.attempt_l2()
    assert res["ok"] is True and res["proxy"] == "http://127.0.0.1:10810"


def test_update_watcher_plist_and_safe_update():
    import plistlib
    from unittest import mock
    from agu import update as upd, auto
    raw = upd.render_watcher_plist("/usr/bin/python3", "/tmp/repo", ["/Applications/Antigravity.app/Contents/Resources/app.asar"])
    pl = plistlib.loads(raw)
    assert pl["Label"] == upd.WATCHER_LABEL
    assert pl["ProgramArguments"] == ["/usr/bin/python3", "-m", "agu", "update", "--repatch"]
    assert "/Applications/Antigravity.app/Contents/Resources/app.asar" in pl["WatchPaths"]

    with mock.patch.object(upd, "capture_patch_prefs", return_value={"l1": True, "proxy_route": True, "localize_lang": None, "ide_main": False, "vscode_ext": False}), \
         mock.patch.object(auto, "quit_app", return_value="quit cleanly"), \
         mock.patch.object(upd, "apply_macos", return_value={"ok": True, "detail": "ditto rc=0"}), \
         mock.patch.object(upd, "apply_windows", return_value={"ok": True, "detail": "ok"}), \
         mock.patch.object(upd, "apply_linux", return_value={"ok": True, "detail": "ok"}), \
         mock.patch.object(upd, "repatch_from_prefs", return_value={"ok": True, "l1": ["ok"]}), \
         mock.patch.object(auto, "attempt_l2", return_value={"ok": True, "proxy": "http://127.0.0.1:10810"}), \
         mock.patch.object(auto, "relaunch", return_value="launched"):
        res = upd.safe_update(pkg_path="/tmp/fake.zip")
    assert res["ok"] is True and res["log"]["repatch"]["ok"] is True


def test_accounts_oauth_and_profile_lifecycle():
    import tempfile
    from urllib.parse import urlparse, parse_qs
    from unittest import mock
    from agu import accounts

    with mock.patch.dict(os.environ, {"AGU_OAUTH_CLIENT_ID": "test-cid", "AGU_OAUTH_CLIENT_SECRET": "test-csec"}):
        url, st, ver = accounts.build_oauth_url("http://127.0.0.1:12345/oauth/callback")
    qs = parse_qs(urlparse(url).query)
    assert qs["state"][0] == st
    assert qs["code_challenge_method"][0] == "S256"
    assert "select_account" in qs["prompt"][0]
    assert len(ver) >= 40

    with tempfile.TemporaryDirectory() as td, mock.patch("os.path.expanduser", side_effect=lambda p: p.replace("~", td, 1)):
        res = accounts.create_profile_from_tokens(
            {
                "access_token": "ya29.test-access",
                "refresh_token": "1//test-refresh",
                "expiry_ts": time.time() + 3600,
                "email": "user@example.com",
            },
            activate=True,
        )
        assert res["ok"] is True
        assert res["name"] == "user-example.com"
        lp = accounts.list_profiles("cli-manager")
        assert lp["active"] == "user-example.com"
        assert len(lp["profiles"]) == 1

        accounts.rename_profile("cli-manager", "user-example.com", "work")
        lp2 = accounts.list_profiles("cli-manager")
        assert lp2["active"] == "work"
        accounts.delete_profile("cli-manager", "work")
        assert accounts.list_profiles("cli-manager")["profiles"] == []


def test_web_oauth_login_flow():
    import threading, tempfile, urllib.request
    from unittest import mock
    from agu import accounts

    srv, tok = web.create_server(port=0, lang="en")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with mock.patch.dict(os.environ, {"AGU_OAUTH_CLIENT_ID": "test-cid", "AGU_OAUTH_CLIENT_SECRET": "test-csec"}):
            req = urllib.request.Request(
                f"{base}/api/accounts/login/start",
                data=json.dumps({"name": "demo"}).encode("utf-8"),
                headers={"X-AGU-Token": tok, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                start = json.loads(r.read().decode("utf-8"))
        assert start["ok"] is True and start["state"]

        with tempfile.TemporaryDirectory() as td, \
             mock.patch("os.path.expanduser", side_effect=lambda p: p.replace("~", td, 1)), \
             mock.patch.object(accounts, "exchange_oauth_code", return_value={
                 "access_token": "ya29.mock",
                 "refresh_token": "1//mock",
                 "expiry_ts": time.time() + 3600,
                 "email": "demo@example.com",
             }):
            with urllib.request.urlopen(f"{base}/oauth/callback?code=abc&state={start['state']}", timeout=5) as r:
                assert r.status == 200

        st_req = urllib.request.Request(
            f"{base}/api/accounts/login/status?state={start['state']}",
            headers={"X-AGU-Token": tok},
        )
        with urllib.request.urlopen(st_req, timeout=5) as r:
            st = json.loads(r.read().decode("utf-8"))
        assert st["status"] == "done" and st["result"]["name"] == "demo"

        # Test SmartDNS relay start/status/stop endpoints
        r_start = urllib.request.urlopen(urllib.request.Request(f"{base}/api/relay/start", data=b"{}", headers={"X-AGU-Token": tok}, method="POST"), timeout=5)
        d_start = json.loads(r_start.read().decode("utf-8"))
        assert d_start["ok"] is True and d_start["running"] is True and d_start["port"] > 0

        r_stop = urllib.request.urlopen(urllib.request.Request(f"{base}/api/relay/stop", data=b"{}", headers={"X-AGU-Token": tok}, method="POST"), timeout=5)
        d_stop = json.loads(r_stop.read().decode("utf-8"))
        assert d_stop["ok"] is True and d_stop["running"] is False
    finally:
        srv.shutdown()
        srv.server_close()


def test_accounts_auto_switch_and_export_import():
    import tempfile
    from unittest import mock
    from agu import accounts

    with tempfile.TemporaryDirectory() as td, mock.patch("os.path.expanduser", side_effect=lambda p: p.replace("~", td, 1)):
        accounts.create_profile_from_tokens(
            {"access_token": "ya29.a", "refresh_token": "1//a", "expiry_ts": time.time() + 3600, "email": "low@example.com"},
            name="low",
            activate=True,
        )
        accounts.create_profile_from_tokens(
            {"access_token": "ya29.b", "refresh_token": "1//b", "expiry_ts": time.time() + 3600, "email": "high@example.com"},
            name="high",
            activate=False,
        )
        fake_quota = {
            "cli-manager": [
                {"name": "low", "active": True, "ok": True, "status": "limited", "groups": [{"name": "G", "windows": {"5h": {"percent": 0, "disabled": False}}}]},
                {"name": "high", "active": False, "ok": True, "status": "ok", "groups": [{"name": "G", "windows": {"5h": {"percent": 90, "disabled": False}}}]},
            ]
        }
        with mock.patch.object(accounts, "fetch_quota", return_value=fake_quota):
            sw = accounts.switch_best_profile("cli-manager")
        assert sw["ok"] is True and sw["active"] == "high"

        exp = accounts.export_profiles()
        assert "low" in exp["profiles"]["cli-manager"] and "high" in exp["profiles"]["cli-manager"]
        accounts.delete_profile("cli-manager", "low")
        imp = accounts.import_profiles(exp)
        assert "cli-manager:low" in imp["imported"]
        assert "cli-manager:high" in imp["skipped"]


import unittest
import time


class AguTestSuite(unittest.TestCase):
    pass


for _name, _fn in list(globals().items()):
    if _name.startswith("test_") and callable(_fn):
        setattr(AguTestSuite, _name, staticmethod(_fn))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("PASS", name)
    print("all checks OK")
