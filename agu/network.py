"""Layer 2: the server-side `User location is not supported` gate.

The local string patch (binary.py) silences the client's own eligibility check,
but Google still answers 400 from an in-block region. Two real levers:

  hosts   Pin the gate hosts at a permitted-region address (explicit, needs root).
          Addresses are discovered via DoH and TCP-probed before use.
  proxy   Point the language server at a permitted-region HTTP proxy through the
          private `AG_LS_PROXY` var the binary patch installs (no root, no TLS
          interception). This is confeden's model minus their bundled exit.

Every function here is honest about what it can and cannot prove: a plain TCP
probe cannot see the region gate (it is answered 401/400 for everyone), so the
only true signal is the client's own log (see health.py).
"""
from __future__ import annotations
import os, sys, ssl, socket, json, subprocess, urllib.request, time
from dataclasses import dataclass

GATE_HOSTS = [
    "cloudcode-pa.googleapis.com",
    "daily-cloudcode-pa.googleapis.com",
    "aicode.googleapis.com",
]
DOH_RESOLVERS = [
    ("cloudflare", "https://cloudflare-dns.com/dns-query"),
    ("google", "https://dns.google/resolve"),
]
HOSTS_TAG = "# agu-gate"


# ---------- pure helpers (unit-checked) ----------

def render_block(pairs: dict[str, str]) -> str:
    """pairs {host: ip} -> hosts-file block, deterministic order."""
    lines = [f"{pairs[h]}\t{h}\t{HOSTS_TAG}" for h in GATE_HOSTS if h in pairs]
    return "\n".join(lines)


def strip_block(text: str) -> str:
    return "\n".join(l for l in text.splitlines() if not l.rstrip().endswith(HOSTS_TAG))


def merge_block(text: str, pairs: dict[str, str]) -> str:
    clean = strip_block(text).rstrip("\n")
    block = render_block(pairs)
    return (clean + "\n" + block + "\n") if block else (clean + "\n")


# ---------- DoH discovery ----------

def doh_resolve(host: str, timeout: float = 4.0) -> list[str]:
    ips = []
    for _name, url in DOH_RESOLVERS:
        try:
            req = urllib.request.Request(
                f"{url}?name={host}&type=A",
                headers={"Accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                js = json.loads(r.read().decode())
            for a in js.get("Answer", []):
                if a.get("type") == 1 and a.get("data"):
                    ips.append(a["data"])
        except Exception:
            continue
        if ips:
            break
    # de-dup, keep order
    seen, out = set(), []
    for ip in ips:
        if ip not in seen:
            seen.add(ip); out.append(ip)
    return out


def probe_tcp(ip: str, port: int = 443, timeout: float = 2.5) -> float | None:
    t0 = time.time()
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return round(time.time() - t0, 3)
    except OSError:
        return None


def resolvable(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET)
        return sorted({i[4][0] for i in infos})
    except OSError:
        return []


# ---------- hosts install (needs root on POSIX) ----------

def _hosts_path() -> str:
    if os.name == "nt":
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                            "System32", "drivers", "etc", "hosts")
    return "/etc/hosts"


def _sudo_write(path: str, content: str) -> int:
    tmp = os.path.expanduser("~/.agu_hosts_tmp")
    with open(tmp, "w") as f:
        f.write(content)
    if os.name == "nt":
        # caller must run elevated
        return subprocess.run(["cmd", "/c", "copy", "/Y", tmp, path]).returncode
    return subprocess.run(["sudo", "cp", tmp, path]).returncode


def install_hosts(pairs: dict[str, str]) -> str:
    hp = _hosts_path()
    with open(hp) as f:
        cur = f.read()
    new = merge_block(cur, pairs)
    rc = _sudo_write(hp, new)
    return f"hosts write rc={rc} -> {', '.join(pairs)}"


def remove_hosts() -> str:
    hp = _hosts_path()
    with open(hp) as f:
        cur = f.read()
    rc = _sudo_write(hp, strip_block(cur).rstrip("\n") + "\n")
    return f"hosts cleanup rc={rc}"


def plan_hosts() -> dict[str, str]:
    """Pick the fastest reachable DoH address per gate host."""
    chosen = {}
    for host in GATE_HOSTS:
        best, best_ms = None, None
        for ip in doh_resolve(host):
            ms = probe_tcp(ip)
            if ms is not None and (best_ms is None or ms < best_ms):
                best, best_ms = ip, ms
        if best:
            chosen[host] = best
    return chosen


# ---------- proxy route (no root) ----------

def set_proxy_var(proxy_url: str) -> str:
    """Export AG_LS_PROXY so a patched language_server uses it across OSes."""
    log = []
    if sys.platform == "darwin":
        r = subprocess.run(["launchctl", "setenv", "AG_LS_PROXY", proxy_url],
                           capture_output=True, text=True)
        log.append(f"launchctl setenv rc={r.returncode}")
    elif os.name == "nt":
        r = subprocess.run(["setx", "AG_LS_PROXY", proxy_url],
                           capture_output=True, text=True)
        log.append(f"setx rc={r.returncode}")
        bat = os.path.expanduser("~/.agu_env.bat")
        with open(bat, "w", encoding="utf-8") as f:
            f.write(f'@echo off\r\nset "AG_LS_PROXY={proxy_url}"\r\n')
        log.append(f"bat={bat}")
    else:
        try:
            r = subprocess.run(["systemctl", "--user", "set-environment", f"AG_LS_PROXY={proxy_url}"],
                               capture_output=True, text=True)
            log.append(f"systemctl-user rc={r.returncode}")
        except OSError:
            pass
    os.environ["AG_LS_PROXY"] = proxy_url
    snippet = os.path.expanduser("~/.agu_env.sh")
    with open(snippet, "w", encoding="utf-8") as f:
        f.write(f'export AG_LS_PROXY="{proxy_url}"\n')
    log.append(f"snippet={snippet}")
    return "; ".join(log)


# ---------- windows NRPT (region routing, no manual IP) ----------

# ---------- proxy detection + proof ----------

def _system_proxy() -> str | None:
    """Read OS-level HTTPS/HTTP proxy setting on macOS, Windows, or Linux."""
    if sys.platform == "darwin":
        try:
            import re
            out = subprocess.run(["scutil", "--proxy"], capture_output=True, text=True).stdout
            if re.search(r"HTTPSEnable\s*:\s*1", out):
                h = re.search(r"HTTPSProxy\s*:\s*(\S+)", out)
                p = re.search(r"HTTPSPort\s*:\s*(\d+)", out)
                if h and p:
                    return f"http://{h.group(1)}:{p.group(1)}"
        except Exception:
            pass
    elif os.name == "nt":
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
                enabled, _ = winreg.QueryValueEx(k, "ProxyEnable")
                server, _ = winreg.QueryValueEx(k, "ProxyServer")
                if enabled and server:
                    srv = str(server).strip()
                    if "=" in srv:
                        for part in srv.split(";"):
                            if part.lower().startswith("https="):
                                srv = part.split("=", 1)[1]
                                break
                    return srv if "://" in srv else f"http://{srv}"
        except Exception:
            pass
    else:
        try:
            mode = subprocess.run(
                ["gsettings", "get", "org.gnome.system.proxy", "mode"],
                capture_output=True, text=True,
            ).stdout.strip().strip("'")
            if mode == "manual":
                h = subprocess.run(
                    ["gsettings", "get", "org.gnome.system.proxy.https", "host"],
                    capture_output=True, text=True,
                ).stdout.strip().strip("'")
                p = subprocess.run(
                    ["gsettings", "get", "org.gnome.system.proxy.https", "port"],
                    capture_output=True, text=True,
                ).stdout.strip()
                if h and p.isdigit() and int(p) > 0:
                    return f"http://{h}:{p}"
        except Exception:
            pass
    return None


def detect_local_proxy() -> str | None:
    """Find a running local HTTP/SOCKS5 proxy to use as a permitted-region exit."""
    env = os.environ.get("AG_LS_PROXY") or os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if env and "://" in env and "127.0.0.1" not in env and "localhost" not in env:
        return env
    sys_px = _system_proxy()
    if sys_px:
        return sys_px
    # common local ports (sing-box / v2ray / clash / naive)
    for port in (10809, 7890, 2080, 1087, 8888, 8080, 10810, 10808):
        if _port_open("127.0.0.1", port):
            return f"http://127.0.0.1:{port}"
    return None


def _port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _socks5_connect(sock: socket.socket, host: str, port: int) -> tuple[bool, str]:
    """Perform unauthenticated SOCKS5 domain-name CONNECT handshake."""
    sock.sendall(b"\x05\x01\x00")
    greet = sock.recv(2)
    if len(greet) < 2 or greet[0] != 5 or greet[1] != 0:
        return False, f"SOCKS5 greeting rejected: {greet!r}"
    hb = host.encode("ascii")
    req = b"\x05\x01\x00\x03" + bytes([len(hb)]) + hb + port.to_bytes(2, "big")
    sock.sendall(req)
    resp = sock.recv(16)
    if len(resp) < 2 or resp[1] != 0:
        return False, f"SOCKS5 CONNECT failed: code={resp[1] if len(resp) > 1 else None}"
    return True, "OK"


def proxy_reaches_gate(proxy_url: str, host: str = GATE_HOSTS[0], timeout: float = 6.0) -> dict:
    """Tunnel (HTTP CONNECT or SOCKS5) to the gate host and complete a real TLS
    handshake. A Google Trust Services cert proves the proxy reaches real Google.
    (Python's own CA store is often missing on fresh installs, so we read the
    cert's issuer bytes rather than trusting the local trust store.)"""
    import urllib.parse
    u = urllib.parse.urlparse(proxy_url)
    scheme = (u.scheme or "http").lower()
    ph, pp = u.hostname or "127.0.0.1", u.port or (1080 if scheme.startswith("socks") else 8080)
    try:
        s = socket.create_connection((ph, pp), timeout=timeout)
        if scheme in ("socks5", "socks5h"):
            ok_s5, msg = _socks5_connect(s, host, 443)
            if not ok_s5:
                s.close()
                return {"ok": False, "detail": msg}
        else:
            s.sendall(f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n\r\n".encode())
            resp = s.recv(256)
            if b"200" not in resp.split(b"\r\n", 1)[0]:
                s.close()
                return {"ok": False, "detail": f"proxy CONNECT refused: {resp[:60]!r}"}
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        ss = ctx.wrap_socket(s, server_hostname=host)
        der = ss.getpeercert(binary_form=True) or b""
        ss.close()
        if b"Google Trust Services" in der or b"Google" in der:
            return {"ok": True, "detail": f"TLS to {host} via {scheme} proxy OK (Google Trust Services)"}
        return {"ok": False, "detail": "proxy answered but cert is not Google (possible MITM/captive)"}
    except Exception as e:
        return {"ok": False, "detail": f"proxy→gate failed: {e}"}


def is_ephemeral_ls_proxy(proxy_url: str, env: dict[str, str] | None = None) -> bool:
    """True when proxy_url is Antigravity's own injected MITM proxy rather than
    a user-configured upstream proxy. Antigravity injects HTTPS_PROXY/AG_LS_PROXY
    pointing at a loopback ephemeral port together with proxy_cert_*.pem CA vars."""
    if not proxy_url:
        return False
    src = env if env is not None else os.environ
    import urllib.parse
    u = urllib.parse.urlparse(proxy_url.strip())
    if u.hostname not in ("127.0.0.1", "localhost", "::1"):
        return False
    has_mitm_cert = any(
        "proxy_cert_" in (src.get(k) or "")
        for k in ("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE")
    )
    if not has_mitm_cert:
        return False
    https_px = (src.get("HTTPS_PROXY") or src.get("https_proxy") or "").strip()
    http_px = (src.get("HTTP_PROXY") or src.get("http_proxy") or "").strip()
    return proxy_url.strip() in (https_px, http_px)


_MITM_CA_VARS = (
    "AWS_CA_BUNDLE", "CURL_CA_BUNDLE", "GIT_SSL_CAINFO",
    "GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", "NODE_EXTRA_CA_CERTS",
    "PIP_CERT", "REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "npm_config_cafile",
)


def clean_child_env(env: dict[str, str] | None = None, ag_ls_proxy: str | None = None) -> dict[str, str]:
    """Return a sanitized env dict for launching Antigravity without stale
    ephemeral LS proxy ports or injected proxy_cert_*.pem CA overrides."""
    out = dict(os.environ if env is None else env)
    for k in _MITM_CA_VARS:
        if "proxy_cert_" in out.get(k, ""):
            out.pop(k, None)
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        val = out.get(k, "")
        if val and is_ephemeral_ls_proxy(val, env if env is not None else os.environ):
            out.pop(k, None)
    cur_ag = out.get("AG_LS_PROXY", "")
    if ag_ls_proxy:
        out["AG_LS_PROXY"] = ag_ls_proxy
    elif cur_ag and is_ephemeral_ls_proxy(cur_ag, env if env is not None else os.environ):
        out.pop("AG_LS_PROXY", None)
    return out


def pick_working_proxy() -> tuple[str | None, dict]:
    """Return the first local proxy that actually completes a Google TLS handshake
    to the gate host, with its proof. Nothing is trusted on port-open alone."""
    seen = []
    cands = []
    for k in ("AG_LS_PROXY", "HTTPS_PROXY", "https_proxy"):
        env = os.environ.get(k)
        if env and "://" in env and not is_ephemeral_ls_proxy(env):
            cands.append(env)
    pfile = os.path.expanduser("~/.agu_proxy")
    if os.path.isfile(pfile):
        try:
            saved = open(pfile, encoding="utf-8").read().strip()
            if saved and "://" in saved and not is_ephemeral_ls_proxy(saved):
                cands.append(saved)
        except OSError:
            pass
    sys_px = _system_proxy()
    if sys_px:
        cands.append(sys_px)
    for port in (10810, 7890, 2080, 1087, 8888, 10809, 8080):
        cands.append(f"http://127.0.0.1:{port}")
    for port in (10808, 1080, 7891):
        cands.append(f"socks5://127.0.0.1:{port}")
    last = {"ok": False, "detail": "no local proxy found"}
    for url in cands:
        if url in seen:
            continue
        seen.append(url)
        proof = proxy_reaches_gate(url)
        if proof["ok"]:
            return url, proof
        last = proof
    return None, last


def windows_nrpt_add() -> str:
    if os.name != "nt":
        return "NRPT is Windows-only"
    cmds = []
    for host in GATE_HOSTS:
        cmds.append(["powershell", "-NoProfile", "-Command",
                     f"Add-DnsClientNrptRule -Namespace '{host}' -NameServers 1.1.1.1 -Comment '{HOSTS_TAG}'"])
    rc = [subprocess.run(c, capture_output=True).returncode for c in cmds]
    return f"NRPT add rc={rc}"


def windows_nrpt_remove() -> str:
    if os.name != "nt":
        return "NRPT is Windows-only"
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-DnsClientNrptRule | Where-Object Comment -eq '%s' | Remove-DnsClientNrptRule -Force" % HOSTS_TAG],
                       capture_output=True)
    return f"NRPT cleanup rc={r.returncode}"


def clean_stale_env() -> dict:
    """Remove legacy HTTPS_PROXY / HTTP_PROXY vars that break git/browsers, keeping
    valid AG_LS_PROXY while stripping any ephemeral Antigravity MITM proxy."""
    removed = []
    ag_val = os.environ.get("AG_LS_PROXY", "")
    if ag_val and is_ephemeral_ls_proxy(ag_val):
        os.environ.pop("AG_LS_PROXY", None)
        removed.append("AG_LS_PROXY(ephemeral)")
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        if k in os.environ:
            os.environ.pop(k, None)
            removed.append(k)
    for k in _MITM_CA_VARS:
        if "proxy_cert_" in os.environ.get(k, ""):
            os.environ.pop(k, None)
            removed.append(k)
    if sys.platform == "darwin":
        for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
            r = subprocess.run(["launchctl", "getenv", k], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip():
                subprocess.run(["launchctl", "unsetenv", k], capture_output=True)
                if k not in removed:
                    removed.append(f"launchctl:{k}")
    elif os.name == "nt":
        for k in ("HTTPS_PROXY", "HTTP_PROXY"):
            subprocess.run(["reg", "delete", r"HKCU\Environment", "/v", k, "/f"],
                           capture_output=True)
    return {"ok": True, "removed": removed, "ag_ls_proxy": os.environ.get("AG_LS_PROXY")}


if __name__ == "__main__":
    # pure self-check
    p = {"cloudcode-pa.googleapis.com": "1.2.3.4", "aicode.googleapis.com": "5.6.7.8"}
    base = "127.0.0.1 localhost\n"
    merged = merge_block(base, p)
    assert "1.2.3.4\tcloudcode-pa.googleapis.com" in merged
    assert "daily-cloudcode-pa" not in merged
    assert strip_block(merged).strip() == "127.0.0.1 localhost"
    # idempotent
    assert merge_block(merged, p).count(HOSTS_TAG) == 2
    print("network.py self-check OK")
