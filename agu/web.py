"""Localhost web dashboard for agu (100% stdlib, CSRF-protected)."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, accounts, binary, discovery, health, i18n, ide_patch, localizer, network, proxy_server, update as upd


def _localize_accounts(quota: dict, lang: str) -> dict:
    """Map sentinel rows/issues to translated text for the dashboard."""
    out = {}
    for sc, rows in (quota or {}).items():
        cooked = []
        for r in rows:
            r = dict(r)
            if r.get("name") == "__UNSAVED__":
                r["name"] = i18n.tr("web_unsaved", lang)
                r["unsaved"] = True
            if r.get("issue_key") == "reauth":
                r["issue"] = i18n.tr("v_token_expired", lang)
            elif r.get("issue") == "__TOKEN_EXPIRED__":
                r["issue"] = i18n.tr("v_token_expired", lang)
            cooked.append(r)
        out[sc] = cooked
    return out


def collect_state(lang: str = "en") -> dict:
    tg = discovery.all_targets()
    apps = [t.path for t in tg["app"]]
    bins = []
    for t in discovery.find_language_server():
        st = binary.status(t.path)
        bins.append({
            "path": t.path,
            "patched": st.patched,
            "proxy_route": st.proxy_route,
            "note": st.note,
        })
    asar_info = None
    if apps:
        ap = discovery.asar_in(apps[0])
        if ap:
            ls = localizer.status(ap)
            asar_info = {"path": ap, **ls}

    proxy_val = os.environ.get("AG_LS_PROXY", "").strip()
    if proxy_val and network.is_ephemeral_ls_proxy(proxy_val):
        proxy_val = ""
    if not proxy_val:
        pfile = os.path.expanduser("~/.agu_proxy")
        if os.path.isfile(pfile):
            try:
                with open(pfile, encoding="utf-8") as f:
                    proxy_val = f.read().strip()
            except OSError:
                proxy_val = ""

    ide_main = [{"path": t.path, "patched": ide_patch.ide_main_status(t.path).patched} for t in tg.get("ide_main", [])]
    vscode_ext = [{"path": t.path, "patched": ide_patch.vscode_ext_status(t.path).patched} for t in tg.get("vscode_ext", [])]
    profiles = {sc: accounts.list_profiles(sc) for sc in accounts.SCOPES}

    return {
        "version": __version__,
        "app_running": binary.app_running(),
        "apps": apps,
        "binaries": bins,
        "ide_main": ide_main,
        "vscode_ext": vscode_ext,
        "profiles": profiles,
        "asar": asar_info,
        "proxy": proxy_val,
        "verdict": health.last_verdict(lang),
        "pending_updates": upd.find_pending(),
        "watcher": upd.watcher_status(),
    }


def _run_doctor() -> list[dict]:
    results = []
    for host in network.GATE_HOSTS:
        ips = network.doh_resolve(host)
        src = "DoH"
        if not ips:
            ips = network.resolvable(host)
            src = "system-DNS"
        if not ips:
            results.append({"host": host, "ip": None, "ms": None, "source": src, "candidates": 0})
            continue
        ranked = sorted(
            ((ip, network.probe_tcp(ip)) for ip in ips),
            key=lambda x: (x[1] is None, x[1] or 9e9),
        )
        ip, sec = ranked[0]
        results.append({
            "host": host,
            "ip": ip,
            "ms": int(round(sec * 1000)) if sec is not None else None,
            "source": src,
            "candidates": len(ips),
        })
    return results


def _render_html(token: str, lang: str) -> str:
    if lang not in i18n.LANGS:
        lang = "en"
    rtl = "rtl" if i18n.is_rtl(lang) else "ltr"
    t = lambda k: i18n.tr(k, lang)
    title = t("web_title")
    lang_options = "".join(
        f'<option value="{code}"{" selected" if code == lang else ""}>{i18n.NAMES[code]}</option>'
        for code in i18n.LANGS
    )
    font_link = (
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700&display=swap" rel="stylesheet">'
    )
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{rtl}">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{title}</title>
{font_link}
<style>
  :root {{
    --bg: #0c0e12;
    --surface: #131720;
    --surface-2: #191f2c;
    --border: #232a3b;
    --border-strong: #323c52;
    --text: #eef2f7;
    --muted: #8b97ad;
    --accent: #10b981;
    --accent-hover: #059669;
    --accent-ink: #042f22;
    --ok: #34d399;
    --warn: #f59e0b;
    --bad: #ef4444;
    --r-sm: 6px;
    --r-md: 10px;
    --r-lg: 14px;
    --font-ltr: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    --font-rtl: "Vazirmatn", Tahoma, ui-sans-serif, sans-serif;
    --font-mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; }}
  html {{ font-size: 16px; }}
  body {{
    margin: 0;
    padding: clamp(14px, 3vw, 28px) clamp(12px, 3vw, 24px);
    font-family: var(--font-ltr);
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  html[dir="rtl"] body,
  html[lang="fa"] body {{
    font-family: var(--font-rtl);
  }}
  .wrap {{
    max-width: 1080px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 18px;
  }}
  header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
  }}
  .logo {{
    width: 38px;
    height: 38px;
    flex-shrink: 0;
    border-radius: var(--r-md);
    background: var(--surface-2);
    border: 1px solid var(--border-strong);
    display: grid;
    place-items: center;
    font-family: var(--font-mono);
    font-weight: 700;
    font-size: 0.9rem;
    color: var(--accent);
    letter-spacing: -0.02em;
  }}
  h1 {{
    font-size: clamp(1.05rem, 2.2vw, 1.3rem);
    font-weight: 700;
    margin: 0;
    letter-spacing: -0.01em;
  }}
  .sub {{
    color: var(--muted);
    font-size: 0.82rem;
    margin-top: 2px;
  }}
  .hdr-controls {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  select.lang-select {{
    min-height: 44px;
    padding: 0 12px;
    border-radius: var(--r-sm);
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font-family: inherit;
    font-size: 0.875rem;
    font-weight: 500;
    cursor: pointer;
  }}
  select.lang-select:focus-visible,
  button:focus-visible,
  input:focus-visible {{
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }}
  .grid {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 12px;
  }}
  @media (min-width: 600px) {{
    .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}
  @media (min-width: 960px) {{
    .grid {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--r-lg);
    padding: clamp(14px, 2vw, 18px);
    min-width: 0;
  }}
  .card-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .card h3 {{
    margin: 0;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--muted);
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  html[dir="rtl"] .card h3 {{
    letter-spacing: 0;
    text-transform: none;
    font-size: 0.85rem;
  }}
  .pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: var(--r-sm);
    font-size: 0.8rem;
    font-weight: 600;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .pill.ok {{ background: rgba(16, 185, 129, 0.14); color: var(--ok); border: 1px solid rgba(16, 185, 129, 0.25); }}
  .pill.warn {{ background: rgba(245, 158, 11, 0.14); color: var(--warn); border: 1px solid rgba(245, 158, 11, 0.25); }}
  .pill.bad {{ background: rgba(239, 68, 68, 0.14); color: var(--bad); border: 1px solid rgba(239, 68, 68, 0.25); }}
  .pill.dim {{ background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); }}
  .action-groups {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 14px;
  }}
  @media (min-width: 820px) {{
    .action-groups {{ grid-template-columns: 1.5fr 1fr; align-items: start; }}
  }}
  .actions {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }}
  button {{
    min-height: 44px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    padding: 8px 14px;
    border-radius: var(--r-sm);
    font-family: inherit;
    font-size: 0.875rem;
    font-weight: 600;
    cursor: pointer;
    transition: border-color 0.14s ease, background 0.14s ease;
  }}
  button:hover {{
    border-color: var(--muted);
    background: #202838;
  }}
  button.primary {{
    background: var(--accent);
    color: var(--accent-ink);
    border-color: var(--accent);
  }}
  button.primary:hover {{
    background: var(--accent-hover);
    border-color: var(--accent-hover);
  }}
  button.danger {{
    border-color: rgba(239, 68, 68, 0.4);
    color: #fca5a5;
  }}
  button.danger:hover {{
    background: rgba(239, 68, 68, 0.12);
    border-color: var(--bad);
  }}
  .proxy-box {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px;
    border-radius: var(--r-md);
    background: var(--bg);
    border: 1px solid var(--border);
  }}
  .row {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: stretch;
  }}
  input[type=text] {{
    flex: 1 1 180px;
    min-width: 0;
    min-height: 44px;
    padding: 8px 12px;
    border-radius: var(--r-sm);
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 0.85rem;
    direction: ltr;
    text-align: left;
  }}
  .table-wrap {{
    width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.85rem;
    min-width: 480px;
  }}
  th, td {{
    text-align: start;
    padding: 10px 8px;
    border-bottom: 1px solid var(--border);
  }}
  th {{
    color: var(--muted);
    font-weight: 600;
    font-size: 0.78rem;
  }}
  pre {{
    margin: 0;
    padding: 14px;
    border-radius: var(--r-md);
    background: #080a0d;
    border: 1px solid var(--border);
    color: #cbd5e1;
    font-family: var(--font-mono);
    font-size: 0.82rem;
    line-height: 1.5;
    overflow-x: auto;
    max-height: 280px;
    direction: ltr;
    text-align: left;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .qbar-wrap {{
    margin-top: 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .qbar-row {{
    display: grid;
    grid-template-columns: minmax(110px, 1.2fr) 1fr 1fr;
    gap: 8px;
    align-items: center;
    font-size: 0.8rem;
  }}
  @media (max-width: 640px) {{
    .qbar-row {{ grid-template-columns: 1fr; gap: 4px; }}
  }}
  .qbar-cell {{
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .qbar-meta {{
    display: flex;
    justify-content: space-between;
    color: var(--muted);
    font-size: 0.75rem;
  }}
  .qbar-track {{
    height: 6px;
    border-radius: 999px;
    background: var(--bg);
    border: 1px solid var(--border);
    overflow: hidden;
  }}
  .qbar-fill {{
    height: 100%;
    border-radius: 999px;
    transition: width 0.25s ease;
  }}
  .nav-tabs {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    border-bottom: 1px solid var(--border);
    padding-bottom: 12px;
  }}
  .nav-tab {{
    min-height: 40px;
    padding: 8px 14px;
    border-radius: var(--r-sm);
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    font-weight: 600;
    font-size: 0.85rem;
    cursor: pointer;
  }}
  .nav-tab:hover {{
    color: var(--text);
    border-color: var(--border-strong);
  }}
  .nav-tab.active {{
    background: var(--accent);
    color: var(--accent-ink);
    border-color: var(--accent);
  }}
  .tab-panel {{
    display: none;
    flex-direction: column;
    gap: 16px;
  }}
  .tab-panel.active {{
    display: flex;
  }}
  .opt-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
    gap: 10px;
  }}
  .opt-item {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 8px;
    padding: 12px;
    border-radius: var(--r-md);
    background: var(--surface-2);
    border: 1px solid var(--border);
  }}
  .opt-item button {{
    width: 100%;
  }}
  .opt-desc {{
    font-size: 0.78rem;
    color: var(--muted);
    line-height: 1.4;
  }}
  .msg-banner {{
    display: none;
    margin-bottom: 10px;
    padding: 10px 12px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    border: 1px solid var(--accent);
    color: var(--text);
    font-size: 0.85rem;
  }}
  .msg-banner.err {{
    border-color: var(--bad);
    color: #fca5a5;
  }}
  @media (max-width: 599px) {{
    .actions button {{ flex: 1 1 calc(50% - 4px); }}
    .actions button.primary {{ flex: 1 1 100%; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">AG</div>
      <div>
        <h1>{title}</h1>
        <div class="sub">agu v{__version__} · {i18n.tr("web_sub", lang)}</div>
      </div>
    </div>
    <div class="hdr-controls">
      <select class="lang-select" aria-label="Language" onchange="switchLang(this.value)">{lang_options}</select>
      <button onclick="refresh()">{i18n.tr("web_refresh", lang)}</button>
    </div>
  </header>

  <nav class="nav-tabs" role="tablist">
    <button class="nav-tab active" data-tab="overview" onclick="showTab('overview')">{i18n.tr("nav_overview", lang)}</button>
    <button class="nav-tab" data-tab="accounts" onclick="showTab('accounts')">{i18n.tr("nav_accounts", lang)}</button>
    <button class="nav-tab" data-tab="unlock" onclick="showTab('unlock')">{i18n.tr("nav_unlock", lang)}</button>
    <button class="nav-tab" data-tab="system" onclick="showTab('system')">{i18n.tr("nav_system", lang)}</button>
  </nav>

  <section class="tab-panel active" id="tab-overview">
    <div class="grid" id="cards"></div>
    <div class="card">
      <div class="card-head">
        <h3>{i18n.tr("web_actions", lang)}</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="primary" onclick="act('auto')">{i18n.tr("web_auto", lang)}</button>
          <button onclick="showTab('accounts')">{i18n.tr("nav_accounts", lang)}</button>
          <button onclick="showTab('unlock')">{i18n.tr("nav_unlock", lang)}</button>
        </div>
      </div>
      <div id="overviewSummary" class="sub"></div>
    </div>
  </section>

  <section class="tab-panel" id="tab-accounts">
    <div class="card" id="accountsCard">
      <div class="card-head">
        <h3>{i18n.tr("m_accounts", lang)} &amp; {i18n.tr("m_quota", lang)}</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          <label class="sub" style="display:inline-flex;align-items:center;gap:6px;cursor:pointer;">
            <input type="checkbox" id="autoRefreshChk" onchange="toggleAutoRefresh(this.checked)" />
            {i18n.tr("web_auto_refresh", lang)}
          </label>
          <button class="primary" onclick="loginGoogle()">{i18n.tr("web_login_google", lang)}</button>
          <button onclick="autoSwitchAccount()">{i18n.tr("web_auto_switch", lang)}</button>
          <button onclick="loadAccounts()">{i18n.tr("web_refresh", lang)}</button>
        </div>
      </div>
      <div id="loginBanner" class="msg-banner"></div>
      <div id="accMsg" class="msg-banner"></div>
      <div class="row" style="margin-bottom:10px;">
        <select id="saveScope" style="max-width:170px;background:#0b0e14;color:var(--text);border:1px solid var(--border);border-radius:var(--r-sm);padding:8px 10px;">
          <option value="both" selected>{i18n.tr("web_scope_both", lang)}</option>
          <option value="cli-manager">cli-manager</option>
          <option value="ide">ide</option>
        </select>
        <input id="saveName" type="text" placeholder="{i18n.tr('web_profile_placeholder', lang)}" />
        <button onclick="saveAccount()">{i18n.tr("web_save_current", lang)}</button>
        <button class="danger" onclick="logoutAccount()">{i18n.tr("web_signout", lang)}</button>
        <button onclick="exportAccounts()">{i18n.tr("web_export", lang)}</button>
        <button onclick="document.getElementById('importFile').click()">{i18n.tr("web_import", lang)}</button>
        <input type="file" id="importFile" accept=".json,application/json" style="display:none" onchange="importAccounts(this)" />
      </div>
      <details style="margin-bottom:12px;">
        <summary class="sub" style="cursor:pointer;">{i18n.tr("web_oauth_cfg", lang)}</summary>
        <div class="row" style="margin-top:8px;">
          <input id="oauthCid" type="text" placeholder="Google OAuth Client ID" />
          <input id="oauthCsec" type="text" placeholder="Google OAuth Client Secret" />
          <button onclick="saveOAuthConfig()">Save OAuth</button>
        </div>
      </details>
      <div id="accountsList" class="sub">{i18n.tr("web_loading_accounts", lang)}</div>
    </div>
  </section>

  <section class="tab-panel" id="tab-unlock">
    <div class="card">
      <div class="card-head"><h3>L1 Binary, IDE &amp; UI Localization</h3></div>
      <div class="opt-grid">
        <div class="opt-item">
          <button class="primary" onclick="act('auto')">{i18n.tr("web_auto", lang)}</button>
          <div class="opt-desc">Quit app, patch L1, configure L2 proxy, relaunch, and verify logs in one click.</div>
        </div>
        <div class="opt-item">
          <button onclick="act('patch')">{i18n.tr("web_patch_l1", lang)}</button>
          <div class="opt-desc">Apply same-length binary patch to Go language_server + AG_LS_PROXY route.</div>
        </div>
        <div class="opt-item">
          <button class="danger" onclick="act('restore')">{i18n.tr("web_restore_l1", lang)}</button>
          <div class="opt-desc">Revert language_server binary back to byte-exact original.</div>
        </div>
        <div class="opt-item">
          <button onclick="act('patch_ide')">{i18n.tr("m_ide", lang)}</button>
          <div class="opt-desc">Patch Antigravity IDE main.js eligibility gate.</div>
        </div>
        <div class="opt-item">
          <button onclick="act('patch_vscode')">{i18n.tr("m_vscode", lang)}</button>
          <div class="opt-desc">Patch Antigravity VS Code extension eligibility gate.</div>
        </div>
        <div class="opt-item">
          <div style="display:flex;gap:6px;align-items:center;">
            <select id="uiLocLang" aria-label="Antigravity UI Language" style="flex:1;min-width:110px;">{lang_options}</select>
            <button onclick="localizeUi()">{i18n.tr("web_localize", lang)}</button>
          </div>
          <div class="opt-desc">Translate Antigravity UI (app.asar) to the selected language (auto-RTL for fa/ar/ps).</div>
        </div>
        <div class="opt-item">
          <button onclick="act('unlocalize')">{i18n.tr("web_unlocalize", lang)}</button>
          <div class="opt-desc">Restore pristine app.asar from .orig backup.</div>
        </div>
        <div class="opt-item">
          <button class="danger" onclick="resetAll()">{i18n.tr("web_reset_all", lang)}</button>
          <div class="opt-desc">Revert all L1/IDE/VS Code/UI patches, clear proxy file, and clean env vars.</div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h3>{i18n.tr("web_l2_card", lang)} &amp; SmartDNS Relay</h3></div>
      <div class="proxy-box" style="margin-bottom:12px;">
        <div class="sub" style="margin:0">{i18n.tr("web_l2_card", lang)} (AG_LS_PROXY)</div>
        <div class="row">
          <input id="proxyUrl" type="text" placeholder="http://127.0.0.1:10810" />
          <button class="primary" onclick="saveProxy()">{i18n.tr("web_save_proxy", lang)}</button>
          <button onclick="autopickProxy()">{i18n.tr("web_autopick_proxy", lang)}</button>
          <button onclick="act('clean_env')">{i18n.tr("m_clean_env", lang)}</button>
        </div>
      </div>
      <div class="proxy-box">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <div>
            <div class="sub" style="margin:0">Built-in SmartDNS CONNECT Relay (127.0.0.1)</div>
            <div id="relayStatus" class="sub">Checking relay...</div>
          </div>
          <button id="relayBtn" onclick="toggleRelay()">{i18n.tr("web_relay_start", lang)}</button>
        </div>
      </div>
    </div>
  </section>

  <section class="tab-panel" id="tab-system">
    <div class="card">
      <div class="card-head"><h3>{i18n.tr("nav_system", lang)}</h3></div>
      <div class="opt-grid">
        <div class="opt-item">
          <button onclick="runDoctor()">{i18n.tr("web_doctor", lang)}</button>
          <div class="opt-desc">Probe Google gate hosts via DoH &amp; TCP latency (read-only).</div>
        </div>
        <div class="opt-item">
          <button onclick="refresh()">{i18n.tr("web_verify", lang)}</button>
          <div class="opt-desc">Inspect Antigravity client logs for real OK / BLOCKED verdict.</div>
        </div>
        <div class="opt-item">
          <button onclick="act('update')">{i18n.tr("web_safe_update", lang)}</button>
          <div class="opt-desc">Apply staged Antigravity update and re-patch automatically.</div>
        </div>
        <div class="opt-item">
          <button onclick="act('toggle_watcher')">{i18n.tr("web_watcher", lang)}</button>
          <div class="opt-desc">Install/remove macOS LaunchAgent to auto-repatch after updates.</div>
        </div>
      </div>
    </div>

    <div class="card" id="doctorCard" style="display:none;">
      <div class="card-head"><h3>{i18n.tr("web_probe_title", lang)}</h3></div>
      <div class="table-wrap">
        <table><thead><tr><th>{i18n.tr("web_host", lang)}</th><th>{i18n.tr("web_ip", lang)}</th><th>{i18n.tr("web_latency", lang)}</th><th>{i18n.tr("web_source", lang)}</th></tr></thead><tbody id="docBody"></tbody></table>
      </div>
    </div>
  </section>

  <div class="card">
    <div class="card-head"><h3>{i18n.tr("web_console", lang)}</h3></div>
    <pre id="console">{i18n.tr("web_ready", lang)}</pre>
  </div>
</div>

<script>
const TOKEN = {json.dumps(token)};
const L = {json.dumps({k: i18n.tr(k, lang) for k in (
 "web_no_binary","web_not_set","web_injected","web_missing","web_app_running",
 "web_app_stopped","web_l1_card","web_l2_card","web_loc_card","web_verdict_card",
 "web_running_action","web_probing","web_testing_proxy","web_unreachable",
 "web_blocked","web_unknown","web_original","web_relogin","web_unsaved","web_active","web_switch","web_next_reset","web_no_accounts","web_accounts_load_failed","web_login_failed","web_rename_profile","web_limited","web_verifyineligible","web_region","web_neterr","v_token_expired","web_delete","web_signout","web_login_google","web_login_waiting","web_login_done","web_rename","web_quota_5h","web_quota_wk","web_relay_start","web_relay_stop","web_reset_all")}, ensure_ascii=False)};
const OK = "OK";
const LANG = {json.dumps(lang)};
const switchLang = (code) => {{
  const u = new URL(window.location.href);
  u.searchParams.set('lang', code);
  window.location.href = u.toString();
}};
const log = (v) => {{
  document.getElementById('console').textContent = typeof v === 'string' ? v : JSON.stringify(v, null, 2);
}};

async function api(path, body) {{
  const res = await fetch(path, {{
    method: body ? 'POST' : 'GET',
    headers: {{ 'Content-Type': 'application/json', 'X-AGU-Token': TOKEN }},
    body: body ? JSON.stringify(body) : undefined
  }});
  return res.json();
}}

function pill(txt, cls) {{
  return `<span class="pill ${{cls}}">● ${{txt}}</span>`;
}}

async function refresh() {{
  const s = await api('/api/status?lang=' + encodeURIComponent(LANG));
  const patched = s.binaries.filter(b => b.patched).length;
  const total = s.binaries.length;
  const l1 = total ? pill(`${{patched}}/${{total}}`, patched === total ? 'ok' : 'warn') : pill(L.web_no_binary, 'bad');
  const l2 = s.proxy ? pill(s.proxy, 'ok') : pill(L.web_not_set, 'dim');
  const asar = s.asar ? pill(s.asar.patched ? L.web_injected : L.web_original, s.asar.patched ? 'ok' : 'dim') : pill(L.web_missing, 'dim');
  const v = s.verdict || {{}};
  const verd = v.ok === true ? pill(OK, 'ok') : (v.ok === false ? pill(L.web_blocked, 'bad') : pill(L.web_unknown, 'warn'));
  if (s.proxy && !document.getElementById('proxyUrl').value) document.getElementById('proxyUrl').value = s.proxy;

  document.getElementById('cards').innerHTML = `
    <div class="card"><h3>${{L.web_l1_card}}</h3>${{l1}}<div class="sub" style="margin-top:8px">${{s.app_running ? L.web_app_running : L.web_app_stopped}}</div></div>
    <div class="card"><h3>${{L.web_l2_card}}</h3>${{l2}}</div>
    <div class="card"><h3>${{L.web_loc_card}}</h3>${{asar}}</div>
    <div class="card"><h3>${{L.web_verdict_card}}</h3>${{verd}}<div class="sub" style="margin-top:8px">${{v.detail || ''}}</div></div>
  `;
  log(s);
}}

async function act(name) {{
  log(L.web_running_action + ' ' + name + '...');
  const r = await api('/api/action', {{ action: name }});
  log(r);
  await refresh();
}}

async function localizeUi() {{
  const el = document.getElementById('uiLocLang');
  const sel = el ? el.value : LANG;
  if (sel === 'en') return act('unlocalize');
  log(L.web_running_action + ' localize (' + sel + ')...');
  const r = await api('/api/action', {{ action: 'localize', ui_lang: sel }});
  log(r);
  await refresh();
}}

async function runDoctor() {{
  log(L.web_probing);
  const r = await api('/api/doctor');
  document.getElementById('doctorCard').style.display = 'block';
  document.getElementById('docBody').innerHTML = r.hosts.map(h => `
    <tr>
      <td>${{h.host}}</td>
      <td>${{h.ip || '-'}}</td>
      <td>${{h.ms !== null ? pill(h.ms + ' ms', h.ms < 150 ? 'ok' : (h.ms < 350 ? 'warn' : 'bad')) : pill(L.web_unreachable, 'bad')}}</td>
      <td>${{h.source}} (${{h.candidates}})</td>
    </tr>
  `).join('');
  log(r);
}}

async function saveProxy() {{
  const url = document.getElementById('proxyUrl').value.trim();
  if (!url) return;
  log(L.web_testing_proxy);
  const r = await api('/api/proxy', {{ url }});
  log(r);
  await refresh();
}}

function esc(s) {{
  return String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function statusPill(row) {{
  const st = row.status || (row.ok ? 'ok' : 'error');
  if (st === 'ok') return pill('OK', 'ok');
  if (st === 'limited') return pill(L.web_limited + ' · ' + esc(row.next_reset_in || '?'), 'warn');
  if (st === 'verify') return pill(L.web_verifyineligible, 'bad');
  if (st === 'reauth') return pill(L.web_relogin, 'bad');
  if (st === 'region') return pill(L.web_region, 'bad');
  if (st === 'network') return pill(L.web_neterr, 'warn');
  return pill(esc(st), 'bad');
}}

function quotaBar(label, win) {{
  if (!win) return '<div class="qbar-cell"><div class="qbar-meta"><span>' + esc(label) + '</span><span>-</span></div></div>';
  const pct = win.percent !== null && win.percent !== undefined ? Number(win.percent) : null;
  const color = pct === null ? 'var(--muted)' : (pct >= 50 ? 'var(--ok)' : (pct >= 20 ? 'var(--warn)' : 'var(--bad)'));
  const width = pct === null ? 0 : Math.max(0, Math.min(100, pct));
  const reset = win.reset_in ? ' · ' + esc(win.reset_in) : '';
  return `<div class="qbar-cell">
    <div class="qbar-meta"><span>${{esc(label)}}</span><span>${{pct !== null ? pct + '%' : '?'}}${{reset}}</span></div>
    <div class="qbar-track"><div class="qbar-fill" style="width:${{width}}%;background:${{color}};"></div></div>
  </div>`;
}}

function renderQuotaGroups(groups) {{
  if (!groups || !groups.length) return '';
  return '<div class="qbar-wrap">' + groups.map(g => {{
    const w5 = (g.windows || {{}})['5h'];
    const ww = (g.windows || {{}})['weekly'];
    return `<div class="qbar-row">
      <div><b>${{esc(g.name)}}</b></div>
      ${{quotaBar(L.web_quota_5h, w5)}}
      ${{quotaBar(L.web_quota_wk, ww)}}
    </div>`;
  }}).join('') + '</div>';
}}

async function loadAccounts() {{
  const el = document.getElementById('accountsList');
  el.textContent = 'Checking accounts & quotas...';
  const r = await api('/api/accounts?lang=' + encodeURIComponent(LANG));
  if (!r.ok) {{
    el.textContent = r.detail || L.web_accounts_load_failed;
    return;
  }}
  const quota = r.quota || {{}};
  const sections = Object.keys(quota).map(sc => {{
    const rows = quota[sc] || [];
    if (!rows.length) return `<div class="sub" style="margin-bottom:8px;"><b>${{esc(sc)}}</b>: no saved profiles or active session</div>`;
    const items = rows.map(row => {{
      const isSaved = !row.unsaved && row.name !== '__UNSAVED__';
      const swBtn = isSaved && !row.active
        ? `<button onclick="switchAccount('${{esc(sc)}}','${{esc(row.name)}}')">${{L.web_switch}}</button>`
        : (row.active ? pill(L.web_active, 'ok') : '');
      const renBtn = isSaved
        ? `<button onclick="renameAccount('${{esc(sc)}}','${{esc(row.name)}}')">${{L.web_rename}}</button>`
        : '';
      const delBtn = isSaved
        ? `<button class="danger" onclick="deleteAccount('${{esc(sc)}}','${{esc(row.name)}}')">${{L.web_delete}}</button>`
        : '';
      const issueLine = row.issue ? `<div class="sub" style="color:var(--bad);margin-top:4px;">${{esc(row.issue)}}</div>` : '';
      const resetLine = row.next_reset_in && row.status !== 'limited'
        ? `<div class="sub" style="margin-top:4px;">${{L.web_next_reset}}<b>${{esc(row.next_reset_in)}}</b></div>` : '';
      return `
        <div style="border:1px solid var(--border);border-radius:var(--r-md);padding:12px;margin-bottom:8px;background:var(--surface-2);">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div><b>${{esc(row.name)}}</b> <span class="sub">(${{esc(sc)}})</span> ${{statusPill(row)}}</div>
            <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">${{swBtn}}${{renBtn}}${{delBtn}}</div>
          </div>
          ${{issueLine}}
          ${{resetLine}}
          ${{renderQuotaGroups(row.groups)}}
        </div>`;
    }}).join('');
    return items;
  }}).join('');
  el.innerHTML = sections || L.web_no_accounts;
}}

function showTab(name) {{
  document.querySelectorAll('.nav-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === 'tab-' + name));
}}

function showMsg(text, isErr) {{
  const el = document.getElementById('accMsg');
  if (!el) return;
  el.textContent = text;
  el.className = 'msg-banner' + (isErr ? ' err' : '');
  el.style.display = 'block';
}}

let _autoRefreshTimer = null;
function toggleAutoRefresh(on) {{
  if (_autoRefreshTimer) {{ clearInterval(_autoRefreshTimer); _autoRefreshTimer = null; }}
  if (on) _autoRefreshTimer = setInterval(loadAccounts, 60000);
}}

let _loginTimer = null;
async function loginGoogle() {{
  const banner = document.getElementById('loginBanner');
  const name = document.getElementById('saveName').value.trim();
  const r = await api('/api/accounts/login/start', {{ name }});
  log(r);
  if (!r.ok) {{ showMsg(r.detail || L.web_login_failed, true); return; }}
  banner.className = 'msg-banner';
  banner.style.display = 'block';
  banner.innerHTML = `${{esc(L.web_login_waiting)}} <a href="${{esc(r.auth_url)}}" target="_blank" style="color:var(--accent);margin-inline-start:8px;">Open Google Sign-In</a>`;
  window.open(r.auth_url, '_blank');
  if (_loginTimer) clearInterval(_loginTimer);
  _loginTimer = setInterval(async () => {{
    const st = await api('/api/accounts/login/status?state=' + encodeURIComponent(r.state));
    if (st.status === 'done') {{
      clearInterval(_loginTimer);
      _loginTimer = null;
      banner.textContent = `${{L.web_login_done}}: ${{(st.result && (st.result.email || st.result.name)) || ''}}`;
      document.getElementById('saveName').value = '';
      log(st.result);
      await loadAccounts();
      setTimeout(() => {{ banner.style.display = 'none'; }}, 4000);
    }} else if (st.status === 'error') {{
      clearInterval(_loginTimer);
      _loginTimer = null;
      banner.className = 'msg-banner err';
      banner.textContent = st.detail || L.web_login_failed;
      log(st);
    }}
  }}, 1200);
}}

async function autoSwitchAccount() {{
  const scope = document.getElementById('saveScope').value === 'ide' ? 'ide' : 'cli-manager';
  const r = await api('/api/accounts/auto-switch', {{ scope }});
  log(r);
  showMsg(r.ok ? `Switched to ${{r.active}} (score: ${{r.score}}%)` : (r.detail || 'Auto-switch failed'), !r.ok);
  await loadAccounts();
  await refresh();
}}

async function switchAccount(scope, name) {{
  log('Switching ' + scope + ' -> ' + name + '...');
  const r = await api('/api/accounts/switch', {{ scope, name }});
  log(r);
  showMsg(r.ok ? `Active ${{scope}}: ${{name}}` : (r.detail || 'Switch failed'), !r.ok);
  await loadAccounts();
  await refresh();
}}

async function renameAccount(scope, oldName) {{
  const newName = prompt(L.web_rename_profile, oldName);
  if (!newName || newName.trim() === oldName) return;
  const r = await api('/api/accounts/rename', {{ scope, old_name: oldName, new_name: newName.trim() }});
  log(r);
  showMsg(r.ok ? `Renamed ${{oldName}} -> ${{newName.trim()}}` : (r.detail || 'Rename failed'), !r.ok);
  await loadAccounts();
}}

async function saveAccount() {{
  const scope = document.getElementById('saveScope').value;
  let name = document.getElementById('saveName').value.trim();
  if (!name) name = 'session-' + Math.floor(Date.now() / 1000);
  const r = await api('/api/accounts/save', {{ scope, name }});
  log(r);
  if (r.ok) {{
    document.getElementById('saveName').value = '';
    showMsg(`Saved profile: ${{name}}`, false);
  }} else {{
    showMsg(r.detail || (r.result && JSON.stringify(r.result)) || 'Save failed (no active session)', true);
  }}
  await loadAccounts();
}}

async function deleteAccount(scope, name) {{
  const r = await api('/api/accounts/delete', {{ scope, name }});
  log(r);
  showMsg(r.ok ? `Deleted ${{name}}` : (r.detail || 'Delete failed'), !r.ok);
  await loadAccounts();
}}

async function logoutAccount() {{
  const scope = document.getElementById('saveScope').value;
  const r = await api('/api/accounts/logout', {{ scope }});
  log(r);
  showMsg(r.ok ? `Signed out (${{scope}})` : (r.detail || 'Logout failed'), !r.ok);
  await loadAccounts();
}}

async function exportAccounts() {{
  const r = await api('/api/accounts/export');
  if (!r.ok) {{ showMsg(r.detail || 'Export failed', true); return; }}
  const blob = new Blob([JSON.stringify(r.data, null, 2)], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = window['URL']['createObjectURL'](blob);
  a.download = 'agu-profiles-export.json';
  a.click();
  showMsg('Profiles exported.', false);
}}

async function importAccounts(input) {{
  const file = input.files && input.files[0];
  if (!file) return;
  try {{
    const payload = JSON.parse(await file.text());
    const r = await api('/api/accounts/import', {{ payload }});
    log(r);
    showMsg(r.ok ? `Imported: ${{(r.result.imported || []).length}}, skipped: ${{(r.result.skipped || []).length}}` : (r.detail || 'Import failed'), !r.ok);
    await loadAccounts();
  }} catch (e) {{
    showMsg('Invalid JSON file: ' + e, true);
  }}
  input.value = '';
}}

async function saveOAuthConfig() {{
  const client_id = document.getElementById('oauthCid').value.trim();
  const client_secret = document.getElementById('oauthCsec').value.trim();
  const r = await api('/api/accounts/oauth-config', {{ client_id, client_secret }});
  log(r);
  showMsg(r.ok ? 'OAuth client credentials saved.' : (r.detail || 'Failed to save OAuth config'), !r.ok);
}}

async function autopickProxy() {{
  log('Scanning local proxy ports...');
  const r = await api('/api/proxy/autopick', {{}});
  log(r);
  if (r.ok && r.proxy) {{
    document.getElementById('proxyUrl').value = r.proxy;
    await refresh();
  }}
}}

let _relayRunning = false;
async function refreshRelay() {{
  const r = await api('/api/relay/status');
  _relayRunning = Boolean(r.running);
  const st = document.getElementById('relayStatus');
  const btn = document.getElementById('relayBtn');
  if (st) st.textContent = r.running ? `Running on ${{r.url}}` : 'Stopped';
  if (btn) btn.textContent = r.running ? L.web_relay_stop : L.web_relay_start;
}}

async function toggleRelay() {{
  const r = await api(_relayRunning ? '/api/relay/stop' : '/api/relay/start', {{}});
  log(r);
  if (r.ok && r.url && !document.getElementById('proxyUrl').value) document.getElementById('proxyUrl').value = r.url;
  await refreshRelay();
}}

async function resetAll() {{
  if (!confirm('Revert all L1/IDE/VS Code/UI patches and clear proxy settings?')) return;
  await act('reset');
}}

refresh();
loadAccounts();
refreshRelay();
</script>
</body>
</html>"""


def _handle_action(action: str, lang: str = "en") -> dict:
    if action == "auto":
        from . import auto
        return auto.run(localize_lang="fa" if lang == "fa" else None, lang=lang)
    if action == "patch":
        if binary.app_running():
            return {"ok": False, "detail": "Antigravity is running; quit it first or use Auto Unlock."}
        out = []
        for t in discovery.find_language_server():
            st = binary.patch(t.path, proxy_route=True, resign=True)
            out.append({"path": t.path, "patched": st.patched, "note": st.note})
        return {"ok": True, "patched": out}
    if action == "restore":
        out = []
        for t in discovery.find_language_server():
            st = binary.restore(t.path, resign=True)
            out.append({"path": t.path, "patched": st.patched})
        return {"ok": True, "restored": out}
    if action == "localize":
        apps = discovery.find_app()
        if not apps:
            return {"ok": False, "detail": "app not found"}
        ap = discovery.asar_in(apps[0].path)
        if not ap:
            return {"ok": False, "detail": "app.asar not found"}
        bak = ap + ".orig"
        if not os.path.exists(bak):
            shutil.copy2(ap, bak)
        ui_lang = str(data.get("ui_lang") or lang or "fa").lower()
        if ui_lang == "en":
            bak = ap + ".orig"
            if os.path.exists(bak):
                shutil.copy2(bak, ap)
                localizer._sync_asar_integrity(ap)
                localizer._clear_preload_cache()
                return {"ok": True, "detail": f"restored from {bak}"}
            return localizer.restore(ap)
        if ui_lang not in localizer.SUPPORTED_LANGS:
            ui_lang = "fa"
        dict_path = os.path.join(os.path.dirname(__file__), "..", "assets", f"{ui_lang}.json")
        res = localizer.apply(ap, dict_path, lang=ui_lang)
        if res.get("changed") and os.name != "nt":
            import sys
            if sys.platform == "darwin":
                res["resign"] = binary._resign_macos(ap)
        return res
    if action == "unlocalize":
        apps = discovery.find_app()
        if not apps:
            return {"ok": False, "detail": "app not found"}
        ap = discovery.asar_in(apps[0].path)
        if not ap:
            return {"ok": False, "detail": "app.asar not found"}
        bak = ap + ".orig"
        if os.path.exists(bak):
            shutil.copy2(bak, ap)
            localizer._sync_asar_integrity(ap)
            localizer._clear_preload_cache()
            return {"ok": True, "detail": f"restored from {bak}"}
        return localizer.restore(ap)
    if action == "patch_ide":
        targets = discovery.find_ide_main_js()
        if not targets:
            return {"ok": False, "detail": "Antigravity IDE main.js not found"}
        return {"ok": True, "results": [ide_patch.patch_ide_main(t.path).__dict__ for t in targets]}
    if action == "restore_ide":
        targets = discovery.find_ide_main_js()
        return {"ok": True, "results": [ide_patch.restore_ide_main(t.path).__dict__ for t in targets]}
    if action == "patch_vscode":
        targets = discovery.find_vscode_extensions()
        if not targets:
            return {"ok": False, "detail": "VS Code extension not found"}
        return {"ok": True, "results": [ide_patch.patch_vscode_ext(t.path).__dict__ for t in targets]}
    if action == "restore_vscode":
        targets = discovery.find_vscode_extensions()
        return {"ok": True, "results": [ide_patch.restore_vscode_ext(t.path).__dict__ for t in targets]}
    if action == "clean_env":
        return network.clean_stale_env()
    if action == "quota":
        return {"ok": True, "quota": accounts.fetch_quota()}
    if action == "update":
        return upd.safe_update(lang=lang)
    if action == "repatch":
        return upd.repatch_from_prefs()
    if action == "toggle_watcher":
        st = upd.watcher_status()
        return upd.remove_watcher() if st.get("installed") else upd.install_watcher()
    if action == "reset":
        from . import auto
        return auto.reset_all()
    return {"ok": False, "detail": f"unknown action: {action}"}


def create_server(port: int = 0, lang: str = "en") -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(24)
    html_bytes = _render_html(token, lang).encode("utf-8")
    pending_oauth: dict[str, dict] = {}
    relay_holder: dict = {"relay": None, "port": None}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send_json(self, data: dict, status: int = 200):
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            return self.headers.get("X-AGU-Token") == token

        def do_GET(self):
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(self.path)
            if parsed.path == "/":
                q = parse_qs(parsed.query).get("lang", [lang])[0]
                body = html_bytes if q == lang else _render_html(token, i18n.resolve(q)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/oauth/callback":
                qs = parse_qs(parsed.query)
                st = (qs.get("state") or [""])[0]
                code = (qs.get("code") or [""])[0]
                err = (qs.get("error") or [""])[0]
                entry = pending_oauth.get(st)
                if not entry:
                    msg = "Invalid or expired OAuth state."
                    status_code = 400
                elif err:
                    entry["status"] = "error"
                    entry["detail"] = f"OAuth error: {err}"
                    msg = f"Login failed: {err}"
                    status_code = 400
                elif not code:
                    entry["status"] = "error"
                    entry["detail"] = "Missing authorization code"
                    msg = "Missing authorization code."
                    status_code = 400
                else:
                    try:
                        tokens = accounts.exchange_oauth_code(code, entry["redirect_uri"], entry["verifier"])
                        res = accounts.create_profile_from_tokens(tokens, name=entry.get("name") or None, activate=True)
                        entry["status"] = "done"
                        entry["result"] = res
                        msg = f"Logged in as {res.get('email') or res['name']}! You can close this tab."
                        status_code = 200
                    except Exception as e:
                        entry["status"] = "error"
                        entry["detail"] = str(e)
                        msg = f"Login failed: {e}"
                        status_code = 500
                page = (
                    "<!doctype html><html><body style='font-family:system-ui;background:#0c0e12;color:#eef2f7;"
                    "display:grid;place-items:center;height:100vh;margin:0'>"
                    f"<div style='text-align:center'><h2>{msg}</h2>"
                    "<script>setTimeout(()=>window.close(),1200);</script></div></body></html>"
                ).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if not self._authorized():
                self._send_json({"ok": False, "detail": "forbidden"}, 403)
                return
            if parsed.path == "/api/status":
                q = parse_qs(parsed.query).get("lang", [lang])[0]
                self._send_json(collect_state(i18n.resolve(q)))
                return
            if parsed.path == "/api/doctor":
                self._send_json({"ok": True, "hosts": _run_doctor()})
                return
            if parsed.path == "/api/accounts":
                from urllib.parse import parse_qs
                q = parse_qs(parsed.query).get("lang", [lang])[0]
                ql = i18n.resolve(q)
                self._send_json({
                    "ok": True,
                    "profiles": {sc: accounts.list_profiles(sc) for sc in accounts.SCOPES},
                    "quota": _localize_accounts(accounts.fetch_quota(lang=ql), ql),
                })
                return
            if parsed.path == "/api/accounts/login/status":
                st = parse_qs(parsed.query).get("state", [""])[0]
                entry = pending_oauth.get(st)
                if not entry:
                    self._send_json({"ok": False, "status": "unknown"}, 404)
                else:
                    self._send_json({
                        "ok": True,
                        "status": entry["status"],
                        "result": entry.get("result"),
                        "detail": entry.get("detail"),
                    })
                return
            if parsed.path == "/api/accounts/export":
                self._send_json({"ok": True, "data": accounts.export_profiles()})
                return
            if parsed.path == "/api/relay/status":
                r = relay_holder.get("relay")
                p = relay_holder.get("port")
                self._send_json({"ok": True, "running": r is not None, "port": p, "url": f"http://127.0.0.1:{p}" if r else None})
                return
            self._send_json({"ok": False, "detail": "not found"}, 404)

        def do_POST(self):
            if not self._authorized():
                self._send_json({"ok": False, "detail": "forbidden"}, 403)
                return
            from urllib.parse import urlparse
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if path == "/api/action":
                self._send_json(_handle_action(body.get("action", ""), lang=lang))
                return
            if path == "/api/accounts/login/start":
                try:
                    nm = (body.get("name") or "").strip() or None
                    actual_port = self.server.server_address[1]
                    redirect_uri = f"http://127.0.0.1:{actual_port}/oauth/callback"
                    auth_url, st, verifier = accounts.build_oauth_url(redirect_uri)
                    pending_oauth[st] = {
                        "status": "pending",
                        "redirect_uri": redirect_uri,
                        "verifier": verifier,
                        "name": nm,
                    }
                    self._send_json({"ok": True, "auth_url": auth_url, "state": st})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/auto-switch":
                sc = (body.get("scope") or "cli-manager").strip()
                try:
                    self._send_json(accounts.switch_best_profile(sc))
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/import":
                try:
                    res = accounts.import_profiles(body.get("payload") or {}, overwrite=bool(body.get("overwrite")))
                    self._send_json({"ok": True, "result": res})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/oauth-config":
                try:
                    res = accounts.save_oauth_client(body.get("client_id", ""), body.get("client_secret", ""))
                    self._send_json(res)
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/proxy/autopick":
                try:
                    url, proof = network.pick_working_proxy()
                    if not url:
                        self._send_json({"ok": False, "detail": proof.get("detail", "no working local proxy found")})
                    else:
                        detail = network.set_proxy_var(url)
                        try:
                            with open(os.path.expanduser("~/.agu_proxy"), "w", encoding="utf-8") as f:
                                f.write(url + "\n")
                        except OSError:
                            pass
                        self._send_json({"ok": True, "proxy": url, "detail": detail, "proof": proof})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/relay/start":
                if relay_holder.get("relay") is None:
                    relay = proxy_server.SmartRelay(host="127.0.0.1", port=0)
                    rport = relay.start(background=True)
                    relay_holder["relay"] = relay
                    relay_holder["port"] = rport
                p = relay_holder["port"]
                self._send_json({"ok": True, "running": True, "port": p, "url": f"http://127.0.0.1:{p}"})
                return
            if path == "/api/relay/stop":
                r = relay_holder.get("relay")
                if r is not None:
                    r.stop()
                    relay_holder["relay"] = None
                    relay_holder["port"] = None
                self._send_json({"ok": True, "running": False})
                return
            if path == "/api/accounts/rename":
                sc = (body.get("scope") or "").strip()
                old_nm = (body.get("old_name") or "").strip()
                new_nm = (body.get("new_name") or "").strip()
                try:
                    self._send_json({"ok": True, "result": accounts.rename_profile(sc, old_nm, new_nm)})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/switch":
                sc = (body.get("scope") or "").strip()
                nm = (body.get("name") or "").strip()
                try:
                    self._send_json({"ok": True, "result": accounts.switch_profile(sc, nm)})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/save":
                sc = (body.get("scope") or "").strip()
                nm = (body.get("name") or "").strip()
                try:
                    if sc == "both":
                        res = {}
                        for s in accounts.SCOPES:
                            try:
                                res[s] = accounts.save_profile(s, nm)
                            except Exception as e:
                                res[s] = {"ok": False, "detail": str(e)}
                        self._send_json({"ok": any(isinstance(v, dict) and "detail" not in v for v in res.values()), "result": res})
                    else:
                        self._send_json({"ok": True, "result": accounts.save_profile(sc, nm)})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/delete":
                sc = (body.get("scope") or "").strip()
                nm = (body.get("name") or "").strip()
                try:
                    self._send_json({"ok": True, "result": accounts.delete_profile(sc, nm)})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/accounts/logout":
                sc = (body.get("scope") or "both").strip()
                try:
                    targets = accounts.SCOPES if sc == "both" else (sc,)
                    res = {s: accounts.logout_scope(s) for s in targets}
                    self._send_json({"ok": True, "result": res})
                except Exception as e:
                    self._send_json({"ok": False, "detail": str(e)}, 400)
                return
            if path == "/api/proxy":
                url = (body.get("url") or "").strip()
                if not url:
                    self._send_json({"ok": False, "detail": "empty url"}, 400)
                    return
                if network.is_ephemeral_ls_proxy(url):
                    self._send_json({"ok": False, "detail": "ephemeral Antigravity MITM proxy cannot be saved"}, 400)
                    return
                proof = network.proxy_reaches_gate(url)
                if proof["ok"]:
                    detail = network.set_proxy_var(url)
                    try:
                        with open(os.path.expanduser("~/.agu_proxy"), "w", encoding="utf-8") as f:
                            f.write(url + "\n")
                    except OSError:
                        pass
                    self._send_json({"ok": True, "detail": detail, "proof": proof})
                else:
                    self._send_json({"ok": False, "detail": proof.get("detail", "failed"), "proof": proof})
                return
            self._send_json({"ok": False, "detail": "not found"}, 404)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler), token


def serve(port: int = 0, lang: str = "en", open_browser: bool = True) -> int:
    httpd, _token = create_server(port=port, lang=lang)
    actual_port = httpd.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(i18n.ok(i18n.tr("web_serving", lang, url=url)))
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()
    return 0
