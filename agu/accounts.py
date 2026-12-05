"""Cross-platform multi-account profile manager and live quota monitor (stdlib-only).

Scopes:
  - `cli-manager`: Antigravity CLI (`agy`) / Manager / Extension credentials
      * Windows: Windows Credential Manager (`advapi32` ctypes)
      * macOS / Linux: `~/.gemini/` credential files
  - `ide`: Antigravity IDE (`state.vscdb` SQLite) across Windows, macOS, and Linux

Quota inspection:
  - Queries `retrieveUserQuotaSummary` via `urllib.request` (honouring
    `AG_LS_PROXY` if configured) with in-memory OAuth token refresh.
  - Never mutates disk credentials during read-only quota checks.
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import json
import math
import os
import secrets
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import i18n

_USAGE_URL = "https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuotaSummary"
_OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_OAUTH_URL = "https://oauth2.googleapis.com/token"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
_OAUTH_SCOPES = (
    "https://www.googleapis.com/auth/cloud-platform "
    "https://www.googleapis.com/auth/userinfo.email "
    "https://www.googleapis.com/auth/userinfo.profile "
    "openid"
)
def save_oauth_client(client_id: str, client_secret: str) -> dict:
    cid = (client_id or "").strip()
    csec = (client_secret or "").strip()
    if not cid or not csec:
        raise AccountError("Both client_id and client_secret are required")
    d = os.path.join(os.path.expanduser("~"), ".agu")
    os.makedirs(d, exist_ok=True)
    cfg = os.path.join(d, "oauth_client.json")
    with open(cfg, "w", encoding="utf-8") as f:
        json.dump({"client_id": cid, "client_secret": csec}, f, indent=2)
    try:
        os.chmod(cfg, 0o600)
    except OSError:
        pass
    return {"ok": True, "path": cfg}


def _get_oauth_client() -> tuple[str, str]:
    cid = os.environ.get("AGU_OAUTH_CLIENT_ID", "").strip()
    csec = os.environ.get("AGU_OAUTH_CLIENT_SECRET", "").strip()
    if cid and csec:
        return cid, csec
    cfg = os.path.join(os.path.expanduser("~"), ".agu", "oauth_client.json")
    if os.path.isfile(cfg):
        try:
            with open(cfg, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("client_id") and data.get("client_secret"):
                return str(data["client_id"]), str(data["client_secret"])
        except Exception:
            pass
    # Fallback: read from local Antigravity installation (VS Code ext or language_server binary)
    import re
    from . import discovery
    for t in discovery.find_vscode_extensions():
        try:
            with open(t.path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            m_id = re.search(r"[0-9]{12}-[a-z0-9]{32}\.apps\.googleusercontent\.com", txt)
            m_sec = re.search(r"GOCSPX-[A-Za-z0-9_-]{24,36}", txt)
            if m_id and m_sec:
                cid, csec = m_id.group(0), m_sec.group(0)
                try:
                    save_oauth_client(cid, csec)
                except OSError:
                    pass
                return cid, csec
        except OSError:
            pass
    for t in discovery.find_language_server():
        try:
            with open(t.path, "rb") as f:
                raw = f.read()
            m_id = re.search(rb"[0-9]{12}-[a-z0-9]{32}\.apps\.googleusercontent\.com", raw)
            m_sec = re.search(rb"GOCSPX-[A-Za-z0-9_-]{24,36}", raw)
            if m_id and m_sec:
                cid = m_id.group(0).decode("ascii")
                csec = m_sec.group(0).decode("ascii")
                try:
                    save_oauth_client(cid, csec)
                except OSError:
                    pass
                return cid, csec
        except OSError:
            pass
    raise AccountError(
        "Google OAuth client credentials not found. Set AGU_OAUTH_CLIENT_ID and AGU_OAUTH_CLIENT_SECRET "
        "or configure them in ~/.agu/oauth_client.json."
    )
_USAGE_TIMEOUT = 15
_USAGE_MAX_RESPONSE = 1024 * 1024

SCOPES = ("cli-manager", "ide")
_WIN_CRED_TARGET = "antigravity_cli_auth"
_IDE_OAUTH_KEY = "antigravityUnifiedStateSync.oauthToken"
_IDE_KEYS = (
    "antigravityUnifiedStateSync.oauthToken",
    "antigravityUnifiedStateSync.userStatus",
    "antigravityAuthStatus",
)


class AccountError(Exception):
    pass


class QuotaError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _profiles_dir(scope: str) -> str:
    if scope not in SCOPES:
        raise AccountError(f"Unsupported scope: {scope} (expected one of {SCOPES})")
    d = os.path.join(os.path.expanduser("~"), ".agu", "profiles", scope)
    os.makedirs(d, exist_ok=True)
    return d


def _profile_path(scope: str, name: str) -> str:
    safe = "".join(c for c in name if c.isalnum() or c in ("-", "_", "."))
    if not safe or safe != name:
        raise AccountError(f"Invalid profile name: {name!r}")
    return os.path.join(_profiles_dir(scope), f"{safe}.json")


def _ide_state_db() -> str | None:
    home = os.path.expanduser("~")
    cands = []
    if os.name == "nt":
        app = os.environ.get("APPDATA", "")
        cands += [
            os.path.join(app, "Antigravity IDE", "User", "globalStorage", "state.vscdb"),
            os.path.join(app, "Antigravity", "User", "globalStorage", "state.vscdb"),
            os.path.join(home, "scoop", "persist", "antigravity-ide", "data", "user-data", "User", "globalStorage", "state.vscdb"),
        ]
    elif sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
        cands += [
            os.path.join(base, "Antigravity IDE", "User", "globalStorage", "state.vscdb"),
            os.path.join(base, "Antigravity", "User", "globalStorage", "state.vscdb"),
        ]
    else:
        cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
        cands += [
            os.path.join(cfg, "Antigravity IDE", "User", "globalStorage", "state.vscdb"),
            os.path.join(cfg, "Antigravity", "User", "globalStorage", "state.vscdb"),
        ]
    for p in cands:
        if os.path.isfile(p):
            return p
    return None


def _gemini_cred_files() -> list[str]:
    gdir = os.path.join(os.path.expanduser("~"), ".gemini")
    return [
        os.path.join(gdir, "oauth_creds.json"),
        os.path.join(gdir, "google_accounts.json"),
        os.path.join(gdir, "antigravity_credentials.json"),
    ]


# ---------- Windows Credential Manager helpers ----------

def _win_cred_read(target: str) -> bytes | None:
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    adv = ctypes.windll.advapi32
    pcred = ctypes.POINTER(CREDENTIAL)()
    if not adv.CredReadW(target, 1, 0, ctypes.byref(pcred)):
        return None
    try:
        sz = pcred.contents.CredentialBlobSize
        return bytes(pcred.contents.CredentialBlob[:sz])
    finally:
        adv.CredFree(pcred)


def _win_cred_write(target: str, blob: bytes, user: str = "antigravity") -> None:
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    adv = ctypes.windll.advapi32
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    cred = CREDENTIAL(
        Flags=0,
        Type=1,
        TargetName=target,
        CredentialBlobSize=len(blob),
        CredentialBlob=buf,
        Persist=2,
        UserName=user,
    )
    if not adv.CredWriteW(ctypes.byref(cred), 0):
        raise AccountError("CredWriteW failed")


def _win_cred_delete(target: str) -> None:
    if os.name != "nt":
        return
    import ctypes
    ctypes.windll.advapi32.CredDeleteW(target, 1, 0)


# ---------- Snapshot & Apply ----------

def _snapshot_live(scope: str) -> dict | None:
    if scope == "ide":
        db = _ide_state_db()
        if not db:
            return None
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5.0)
        try:
            cur = con.cursor()
            vals = {}
            for k in _IDE_KEYS:
                row = cur.execute("SELECT value FROM ItemTable WHERE key=?", (k,)).fetchone()
                if row and row[0] is not None:
                    v = row[0]
                    vals[k] = {"b": base64.b64encode(v).decode()} if isinstance(v, (bytes, bytearray)) else {"s": str(v)}
            if not vals.get(_IDE_OAUTH_KEY):
                return None
            return {"scope": "ide", "ide": vals, "saved_at": time.time()}
        finally:
            con.close()

    # cli-manager
    if os.name == "nt":
        blob = _win_cred_read(_WIN_CRED_TARGET)
        if not blob:
            return None
        return {"scope": "cli-manager", "cred": base64.b64encode(blob).decode(), "saved_at": time.time()}

    files = {}
    for p in _gemini_cred_files():
        if os.path.isfile(p):
            with open(p, "rb") as f:
                files[os.path.basename(p)] = base64.b64encode(f.read()).decode()
    if not files:
        return None
    return {"scope": "cli-manager", "files": files, "saved_at": time.time()}


def _apply_snapshot(scope: str, bundle: dict) -> None:
    if scope == "ide":
        db = _ide_state_db()
        if not db:
            raise AccountError("IDE state.vscdb not found")
        vals = bundle.get("ide", {})
        con = sqlite3.connect(db, timeout=5.0)
        try:
            cur = con.cursor()
            for k in _IDE_KEYS:
                if k in vals:
                    d = vals[k]
                    v = base64.b64decode(d["b"]) if "b" in d else d["s"]
                    cur.execute("INSERT OR REPLACE INTO ItemTable (key, value) VALUES (?, ?)", (k, v))
                else:
                    cur.execute("DELETE FROM ItemTable WHERE key=?", (k,))
            con.commit()
        finally:
            con.close()
        return

    if os.name == "nt":
        blob = base64.b64decode(bundle["cred"])
        _win_cred_write(_WIN_CRED_TARGET, blob)
        return

    gdir = os.path.join(os.path.expanduser("~"), ".gemini")
    os.makedirs(gdir, exist_ok=True)
    files = bundle.get("files", {})
    for p in _gemini_cred_files():
        bn = os.path.basename(p)
        if bn in files:
            data = base64.b64decode(files[bn])
            with open(p, "wb") as f:
                f.write(data)
            try:
                os.chmod(p, 0o600)
            except OSError:
                pass
        elif os.path.isfile(p):
            os.unlink(p)


def _bundle_fingerprint(bundle: dict) -> str:
    clean = {k: v for k, v in bundle.items() if k != "saved_at"}
    return hashlib.sha256(json.dumps(clean, sort_keys=True).encode("utf-8")).hexdigest()


# ---------- Public Profile API ----------

def list_profiles(scope: str) -> dict:
    d = _profiles_dir(scope)
    names = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json"))
    live = _snapshot_live(scope)
    live_fp = _bundle_fingerprint(live) if live else None
    items = []
    active = None
    for name in names:
        with open(_profile_path(scope, name), "r", encoding="utf-8") as f:
            b = json.load(f)
        is_active = (live_fp is not None and _bundle_fingerprint(b) == live_fp)
        if is_active:
            active = name
        items.append({"name": name, "active": is_active, "saved_at": b.get("saved_at")})
    return {"scope": scope, "profiles": items, "active": active, "has_live_session": live is not None}


def save_profile(scope: str, name: str) -> dict:
    live = _snapshot_live(scope)
    if not live:
        raise AccountError(f"No active login found for scope '{scope}'")
    p = _profile_path(scope, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(live, f, indent=2)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return {"ok": True, "scope": scope, "name": name, "path": p}


def switch_profile(scope: str, name: str) -> dict:
    p = _profile_path(scope, name)
    if not os.path.isfile(p):
        raise AccountError(f"Profile '{name}' not found in '{scope}'")
    with open(p, "r", encoding="utf-8") as f:
        bundle = json.load(f)
    _apply_snapshot(scope, bundle)
    return {"ok": True, "scope": scope, "active": name}


def rename_profile(scope: str, old_name: str, new_name: str) -> dict:
    src = _profile_path(scope, old_name)
    dst = _profile_path(scope, new_name)
    if not os.path.isfile(src):
        raise AccountError(f"Profile '{old_name}' not found")
    if os.path.exists(dst):
        raise AccountError(f"Profile '{new_name}' already exists")
    os.replace(src, dst)
    return {"ok": True, "scope": scope, "old": old_name, "new": new_name}


def delete_profile(scope: str, name: str) -> dict:
    p = _profile_path(scope, name)
    if not os.path.isfile(p):
        raise AccountError(f"Profile '{name}' not found")
    os.unlink(p)
    return {"ok": True, "scope": scope, "deleted": name}


def logout_scope(scope: str) -> dict:
    if scope == "ide":
        db = _ide_state_db()
        if db:
            con = sqlite3.connect(db, timeout=5.0)
            try:
                cur = con.cursor()
                for k in _IDE_KEYS:
                    cur.execute("DELETE FROM ItemTable WHERE key=?", (k,))
                con.commit()
            finally:
                con.close()
        return {"ok": True, "scope": scope}
    if os.name == "nt":
        _win_cred_delete(_WIN_CRED_TARGET)
        return {"ok": True, "scope": scope}
    for p in _gemini_cred_files():
        if os.path.isfile(p):
            os.unlink(p)
    return {"ok": True, "scope": scope}


# ---------- Live Quota Monitoring ----------

def _valid_token(v) -> str | None:
    return v if isinstance(v, str) and v and all(32 < ord(c) < 127 for c in v) else None


def _parse_iso_ts(v) -> float | None:
    if not isinstance(v, str):
        return None
    try:
        dt = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
        return dt.timestamp() if dt.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def _http_json(url: str, data: dict | bytes | None = None, token: str | None = None) -> dict:
    headers = {"User-Agent": "antigravity"}
    payload = None
    if isinstance(data, dict):
        payload = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif data is not None:
        payload = data
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    handlers: list[urllib.request.BaseHandler] = [_NoRedirect()]
    from . import network
    proxy = None
    for cand in (os.environ.get("AG_LS_PROXY"), os.environ.get("HTTPS_PROXY")):
        if cand and not network.is_ephemeral_ls_proxy(cand):
            proxy = cand
            break
    if not proxy:
        pfile = os.path.expanduser("~/.agu_proxy")
        if os.path.isfile(pfile):
            try:
                with open(pfile, encoding="utf-8") as f:
                    saved = f.read().strip()
                if saved:
                    proxy = saved
            except OSError:
                pass
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"https": proxy, "http": proxy}))

    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, data=payload, headers=headers)
    try:
        with opener.open(req, timeout=_USAGE_TIMEOUT) as resp:
            raw = resp.read(_USAGE_MAX_RESPONSE + 1)
        if len(raw) > _USAGE_MAX_RESPONSE:
            raise QuotaError("Quota response too large")
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise QuotaError("Unsupported quota response")
        return obj
    except urllib.error.HTTPError as e:
        code = e.code
        detail = ""
        try:
            detail = e.read(2048).decode("utf-8", errors="replace").strip()
        except Exception:
            pass
        e.close()
        raise QuotaError(f"HTTP {code}: {detail[:240]}" if detail else f"HTTP {code}") from None
    except (OSError, ValueError, urllib.error.URLError):
        raise QuotaError("Network or response error") from None


def _http_post_json(url: str, data: dict | bytes, token: str | None = None) -> dict:
    return _http_json(url, data=data, token=token)


def _refresh_access_token(refresh_token: str) -> str:
    cid, csec = _get_oauth_client()
    payload = urllib.parse.urlencode({
        "client_id": cid,
        "client_secret": csec,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }).encode("ascii")
    res = _http_post_json(_OAUTH_URL, payload)
    tok = _valid_token(res.get("access_token"))
    if not tok:
        raise QuotaError("OAuth refresh did not return an access token")
    return tok


def _extract_tokens(scope: str, bundle: dict) -> tuple[str | None, str | None, float | None]:
    if scope == "cli-manager":
        if "cred" in bundle:
            creds = json.loads(base64.b64decode(bundle["cred"]))
            tok = creds.get("token", {})
            return _valid_token(tok.get("access_token")), _valid_token(tok.get("refresh_token")), _parse_iso_ts(tok.get("expiry"))
        files = bundle.get("files", {})
        for fname in ("antigravity_credentials.json", "oauth_creds.json"):
            if fname in files:
                creds = json.loads(base64.b64decode(files[fname]))
                tok = creds.get("token", creds)
                return _valid_token(tok.get("access_token")), _valid_token(tok.get("refresh_token")), _parse_iso_ts(tok.get("expiry") or tok.get("expiry_date"))
        return None, None, None

    if scope == "ide":
        oauth = bundle.get("ide", {}).get(_IDE_OAUTH_KEY)
        if not oauth:
            return None, None, None
        raw = base64.b64decode(oauth["b"]) if "b" in oauth else oauth["s"].encode("utf-8")
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return _valid_token(obj.get("access_token")), _valid_token(obj.get("refresh_token")), _parse_iso_ts(obj.get("expiry"))
        except Exception:
            pass
        # Fallback: scan for Google refresh token prefix (1//) inside protobuf/text
        txt = raw.decode("latin1", errors="ignore")
        idx = txt.find("1//")
        if idx != -1:
            end = idx + 3
            while end < len(txt) and (txt[end].isalnum() or txt[end] in "-_."):
                end += 1
            return None, _valid_token(txt[idx:end]), None
    return None, None, None


def format_reset_countdown(reset_ts: float | None, now: float | None = None) -> str | None:
    """Format an epoch reset timestamp as a compact countdown (e.g. '27m', '2h 15m', '3d 4h')."""
    if reset_ts is None:
        return None
    cur = time.time() if now is None else now
    diff = int(round(reset_ts - cur))
    if diff <= 0:
        return "now"
    days, rem = divmod(diff, 86400)
    hours, rem = divmod(rem, 3600)
    mins = max(1, rem // 60) if (days == 0 and hours == 0) else (rem // 60)
    if days > 0:
        return f"{days}d {hours}h" if hours else f"{days}d"
    if hours > 0:
        return f"{hours}h {mins}m" if mins else f"{hours}h"
    return f"{mins}m"


def classify_account_issue(error_text: str) -> tuple[str, str]:
    """Classify an account/quota error into (status_code, human_reason)."""
    low = (error_text or "").lower()
    if any(k in low for k in ("validation_required", "verify", "verification", "ineligible", "not eligible", "suspended", "disabled_account")):
        return "verify", "Account requires verification or is ineligible"
    if any(k in low for k in ("location is not supported", "unsupported region", "country")):
        return "region", "Region blocked (check L2 proxy)"
    if any(k in low for k in ("invalid_grant", "http 401", "unauthenticated", "no usable oauth token", "revoked")):
        return "reauth", i18n.tr("v_token_expired", "en")
    if any(k in low for k in ("http 429", "resource_exhausted", "rate limit", "quota")):
        return "limited", "Rate-limited or quota exhausted"
    if any(k in low for k in ("network or response error", "timed out", "connection refused")):
        return "network", "Network/proxy error reaching Google"
    return "error", error_text or "Unknown error"


def parse_quota_summary(response: dict) -> list[dict]:
    """Parse retrieveUserQuotaSummary JSON into normalized group/window dicts."""
    body = response.get("response", response)
    if not isinstance(body, dict) or not isinstance(body.get("groups"), list):
        raise QuotaError("Quota summary missing groups")
    now = time.time()
    groups = []
    for i, g in enumerate(body["groups"], 1):
        if not isinstance(g, dict):
            continue
        label = g.get("displayName") or f"Quota group {i}"
        windows: dict[str, dict | None] = {"5h": None, "weekly": None}
        for b in g.get("buckets", []):
            if not isinstance(b, dict):
                continue
            w = b.get("window")
            if w not in windows:
                continue
            frac = b.get("remainingFraction")
            if isinstance(frac, bool) or not isinstance(frac, (int, float)) or not (0 <= frac <= 1) or not math.isfinite(frac):
                frac = None
            reset_ts = _parse_iso_ts(b.get("resetTime"))
            windows[w] = {
                "fraction": frac,
                "percent": round(frac * 100) if frac is not None else None,
                "reset": reset_ts,
                "reset_in": format_reset_countdown(reset_ts, now=now),
                "disabled": b.get("disabled") is True,
            }
        groups.append({"name": str(label)[:80], "windows": windows})
    return groups


def query_bundle_quota(scope: str, bundle: dict) -> list[dict]:
    access, refresh, expiry = _extract_tokens(scope, bundle)
    if not access or (expiry is not None and expiry <= time.time() + 30):
        if not refresh:
            raise QuotaError("No usable OAuth token")
        access = _refresh_access_token(refresh)
    try:
        res = _http_post_json(_USAGE_URL, {}, token=access)
    except QuotaError as e:
        if "HTTP 401" in str(e) and refresh:
            access = _refresh_access_token(refresh)
            res = _http_post_json(_USAGE_URL, {}, token=access)
        else:
            raise
    return parse_quota_summary(res)


def _summarize_groups_health(groups: list[dict]) -> dict:
    """Derive account status ('ok'|'limited'|'verify'), next reset timestamp, and issue note."""
    now = time.time()
    limited_resets: list[float] = []
    any_resets: list[float] = []
    all_disabled = bool(groups)
    for g in groups:
        for w in ("5h", "weekly"):
            win = (g.get("windows") or {}).get(w)
            if not win:
                continue
            if not win.get("disabled"):
                all_disabled = False
            rts = win.get("reset")
            if rts is not None:
                any_resets.append(rts)
            pct = win.get("percent")
            if win.get("disabled") or (pct is not None and pct <= 0):
                if rts is not None:
                    limited_resets.append(rts)
    next_reset = min(limited_resets) if limited_resets else (min(any_resets) if any_resets else None)
    if all_disabled:
        return {"status": "verify", "issue": "All quota groups disabled (verification or eligibility issue)", "next_reset": next_reset, "next_reset_in": format_reset_countdown(next_reset, now)}
    if limited_resets:
        return {"status": "limited", "issue": f"Quota exhausted; resets in {format_reset_countdown(next_reset, now) or '?'}", "next_reset": next_reset, "next_reset_in": format_reset_countdown(next_reset, now)}
    return {"status": "ok", "issue": None, "next_reset": next_reset, "next_reset_in": format_reset_countdown(next_reset, now)}


def fetch_quota(scope: str | None = None, name: str | None = None, lang: str = "en") -> dict:
    """Fetch live quota for saved profiles + active unsaved session."""
    scopes = (scope,) if scope else SCOPES
    out = {}
    for sc in scopes:
        info = list_profiles(sc)
        rows = []
        for item in info["profiles"]:
            if name and item["name"] != name:
                continue
            with open(_profile_path(sc, item["name"]), "r", encoding="utf-8") as f:
                b = json.load(f)
            try:
                groups = query_bundle_quota(sc, b)
                health = _summarize_groups_health(groups)
                rows.append({"name": item["name"], "active": item["active"], "ok": True, "groups": groups, **health})
            except Exception as e:
                st_code, reason = classify_account_issue(str(e))
                rows.append({"name": item["name"], "active": item["active"], "ok": False, "status": st_code, "issue": reason, "issue_key": st_code if st_code else None, "error": str(e), "next_reset": None, "next_reset_in": None})

        if not name and info["has_live_session"] and info["active"] is None:
            live = _snapshot_live(sc)
            if live:
                try:
                    groups = query_bundle_quota(sc, live)
                    health = _summarize_groups_health(groups)
                    rows.append({"name": "__UNSAVED__", "unsaved": True, "active": True, "ok": True, "groups": groups, **health})
                except Exception as e:
                    st_code, reason = classify_account_issue(str(e))
                    rows.append({"name": "__UNSAVED__", "unsaved": True, "active": True, "ok": False, "status": st_code, "issue": reason, "issue_key": st_code if st_code else None, "error": str(e), "next_reset": None, "next_reset_in": None})
        out[sc] = rows
    return out


# ---------- Interactive Google OAuth2 Login ----------

def _sanitize_profile_name(raw: str) -> str:
    cleaned = "".join(c if (c.isalnum() or c in ("-", "_", ".")) else "-" for c in (raw or "").strip())
    cleaned = cleaned.strip("-.")
    return cleaned[:64] or f"account-{int(time.time())}"


def build_oauth_url(redirect_uri: str) -> tuple[str, str, str]:
    """Build a Google OAuth2 authorization URL with PKCE + state.

    Returns (auth_url, state, code_verifier).
    """
    cid, _ = _get_oauth_client()
    state = secrets.token_urlsafe(24)
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    params = urllib.parse.urlencode({
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": _OAUTH_SCOPES,
        "access_type": "offline",
        "prompt": "consent select_account",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    })
    return f"{_OAUTH_AUTH_URL}?{params}", state, code_verifier


def _decode_id_token_email(id_token: str | None) -> str | None:
    if not isinstance(id_token, str) or id_token.count(".") != 2:
        return None
    try:
        payload_b64 = id_token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        obj = json.loads(base64.urlsafe_b64decode(payload_b64))
        email = obj.get("email")
        return str(email) if isinstance(email, str) and "@" in email else None
    except Exception:
        return None


def exchange_oauth_code(code: str, redirect_uri: str, code_verifier: str) -> dict:
    """Exchange an authorization code for OAuth tokens and fetch user email."""
    cid, csec = _get_oauth_client()
    payload = urllib.parse.urlencode({
        "client_id": cid,
        "client_secret": csec,
        "code": code,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }).encode("ascii")
    res = _http_json(_OAUTH_URL, data=payload)
    access = _valid_token(res.get("access_token"))
    refresh = _valid_token(res.get("refresh_token"))
    if not access:
        raise AccountError("OAuth token exchange did not return an access token")
    expires_in = res.get("expires_in", 3600)
    try:
        expiry_ts = time.time() + int(expires_in)
    except (TypeError, ValueError):
        expiry_ts = time.time() + 3600

    email = _decode_id_token_email(res.get("id_token"))
    name_str = None
    try:
        info = _http_json(_USERINFO_URL, token=access)
        if not email and isinstance(info.get("email"), str):
            email = info["email"]
        if isinstance(info.get("name"), str):
            name_str = info["name"]
    except Exception:
        pass

    return {
        "access_token": access,
        "refresh_token": refresh,
        "expiry_ts": expiry_ts,
        "email": email,
        "display_name": name_str,
    }


def create_profile_from_tokens(
    tokens: dict,
    name: str | None = None,
    activate: bool = True,
    scope: str = "cli-manager",
) -> dict:
    """Persist an OAuth token dict as a saved profile and optionally activate it."""
    if scope != "cli-manager":
        raise AccountError("OAuth login currently targets 'cli-manager' scope")
    access = _valid_token(tokens.get("access_token"))
    refresh = _valid_token(tokens.get("refresh_token"))
    if not access:
        raise AccountError("Missing access_token")
    expiry_ts = float(tokens.get("expiry_ts") or (time.time() + 3600))
    expiry_iso = datetime.datetime.fromtimestamp(expiry_ts, tz=datetime.timezone.utc).isoformat()
    email = tokens.get("email")
    prof_name = _sanitize_profile_name(name or email or f"account-{int(time.time())}")

    if os.name == "nt":
        cred_obj = {
            "email": email,
            "token": {
                "access_token": access,
                "refresh_token": refresh,
                "expiry": expiry_iso,
                "token_type": "Bearer",
            },
        }
        bundle = {
            "scope": "cli-manager",
            "cred": base64.b64encode(json.dumps(cred_obj).encode("utf-8")).decode("ascii"),
            "saved_at": time.time(),
        }
    else:
        oauth_creds = json.dumps({
            "access_token": access,
            "refresh_token": refresh,
            "scope": _OAUTH_SCOPES,
            "token_type": "Bearer",
            "expiry_date": int(expiry_ts * 1000),
        }, indent=2).encode("utf-8")
        google_accounts = json.dumps({"active": email or prof_name, "old": []}, indent=2).encode("utf-8")
        ag_creds = json.dumps({
            "email": email,
            "token": {
                "access_token": access,
                "refresh_token": refresh,
                "expiry": expiry_iso,
                "token_type": "Bearer",
            },
        }, indent=2).encode("utf-8")
        bundle = {
            "scope": "cli-manager",
            "files": {
                "oauth_creds.json": base64.b64encode(oauth_creds).decode("ascii"),
                "google_accounts.json": base64.b64encode(google_accounts).decode("ascii"),
                "antigravity_credentials.json": base64.b64encode(ag_creds).decode("ascii"),
            },
            "saved_at": time.time(),
        }

    p = _profile_path("cli-manager", prof_name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass

    if activate:
        switch_profile("cli-manager", prof_name)

    return {
        "ok": True,
        "scope": "cli-manager",
        "name": prof_name,
        "email": email,
        "activated": activate,
        "has_refresh_token": bool(refresh),
        "path": p,
    }


def login_oauth(
    name: str | None = None,
    activate: bool = True,
    open_browser: bool = True,
    timeout: int = 180,
    on_url=None,
) -> dict:
    """Run an interactive loopback Google OAuth2 login flow and save the profile."""
    result_box: dict = {}
    done = threading.Event()
    expected_state = ""

    class _CallbackHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/oauth/callback":
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            st = (qs.get("state") or [""])[0]
            err = (qs.get("error") or [""])[0]
            code = (qs.get("code") or [""])[0]
            if st != expected_state:
                result_box["error"] = "OAuth state mismatch"
                html = "<h2>Login failed</h2><p>Invalid state parameter.</p>"
                status = 400
            elif err:
                result_box["error"] = f"OAuth error: {err}"
                html = f"<h2>Login cancelled or failed</h2><p>{err}</p>"
                status = 400
            elif not code:
                result_box["error"] = "Missing authorization code"
                html = "<h2>Login failed</h2><p>Missing code.</p>"
                status = 400
            else:
                result_box["code"] = code
                html = (
                    "<html><body style='font-family:system-ui;background:#0c0e12;color:#eef2f7;"
                    "display:grid;place-items:center;height:100vh;margin:0'>"
                    "<div style='text-align:center'><h2>&#10004; Login successful!</h2>"
                    "<p>You can close this window and return to agu.</p></div></body></html>"
                )
                status = 200
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done.set()

    srv = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    port = srv.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/oauth/callback"
    auth_url, expected_state, verifier = build_oauth_url(redirect_uri)

    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        if on_url:
            on_url(auth_url)
        if open_browser:
            webbrowser.open(auth_url)
        if not done.wait(timeout=timeout):
            raise AccountError("Timed out waiting for Google OAuth callback")
    finally:
        srv.shutdown()
        srv.server_close()

    if "error" in result_box:
        raise AccountError(result_box["error"])
    tokens = exchange_oauth_code(result_box["code"], redirect_uri, verifier)
    return create_profile_from_tokens(tokens, name=name, activate=activate)


def _score_quota_row(row: dict) -> float:
    """Compute a comparable remaining-quota score (0..100) for auto-switching."""
    if not row.get("ok") or row.get("status") in ("verify", "reauth", "region", "error"):
        return -1.0
    vals = []
    for g in row.get("groups") or []:
        for w in ("5h", "weekly"):
            win = (g.get("windows") or {}).get(w)
            if win and not win.get("disabled") and win.get("percent") is not None:
                vals.append(float(win["percent"]))
    if not vals:
        return 0.0 if row.get("status") == "limited" else 50.0
    if row.get("status") == "limited":
        return 0.0
    return sum(vals) / len(vals)


def switch_best_profile(scope: str = "cli-manager") -> dict:
    """Pick the saved profile with the highest healthy remaining quota and switch to it."""
    if scope not in SCOPES:
        raise AccountError(f"Unsupported scope: {scope}")
    rows = fetch_quota(scope=scope).get(scope, [])
    saved = [r for r in rows if not r.get("unsaved") and r.get("name") != "__UNSAVED__"]
    if not saved:
        raise AccountError(f"No saved profiles found in '{scope}'")
    ranked = sorted(saved, key=lambda r: (_score_quota_row(r), not r.get("active", False)), reverse=True)
    best = ranked[0]
    best_score = _score_quota_row(best)
    if best_score < 0:
        raise AccountError(f"No healthy profile available in '{scope}' ({best.get('issue') or best.get('status')})")
    if best.get("active"):
        return {"ok": True, "scope": scope, "active": best["name"], "already_best": True, "score": round(best_score, 1)}
    switch_profile(scope, best["name"])
    return {"ok": True, "scope": scope, "active": best["name"], "already_best": False, "score": round(best_score, 1)}


def export_profiles() -> dict:
    """Export all saved profiles across scopes as a portable JSON dict."""
    out: dict[str, dict] = {}
    for sc in SCOPES:
        d = _profiles_dir(sc)
        sc_map = {}
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".json"):
                name = fn[:-5]
                with open(os.path.join(d, fn), "r", encoding="utf-8") as f:
                    sc_map[name] = json.load(f)
        out[sc] = sc_map
    return {"version": 1, "exported_at": time.time(), "profiles": out}


def import_profiles(payload: dict, overwrite: bool = False) -> dict:
    """Import profiles from an exported JSON dict."""
    if not isinstance(payload, dict) or not isinstance(payload.get("profiles"), dict):
        raise AccountError("Invalid profiles export payload")
    imported = []
    skipped = []
    for sc, items in payload["profiles"].items():
        if sc not in SCOPES or not isinstance(items, dict):
            continue
        for raw_name, bundle in items.items():
            if not isinstance(bundle, dict):
                continue
            name = _sanitize_profile_name(raw_name)
            p = _profile_path(sc, name)
            if os.path.exists(p) and not overwrite:
                skipped.append(f"{sc}:{name}")
                continue
            with open(p, "w", encoding="utf-8") as f:
                json.dump(bundle, f, indent=2)
            try:
                os.chmod(p, 0o600)
            except OSError:
                pass
            imported.append(f"{sc}:{name}")
    return {"ok": True, "imported": imported, "skipped": skipped}
