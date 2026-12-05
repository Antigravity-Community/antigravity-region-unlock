**[English](README.md)** | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!IMPORTANT]
> **Verified on Antigravity `v2.38.0`** (macOS, Windows, Linux) — L1 binary/IDE patching, L2 proxy routing, UI localization, and multi-account OAuth + live quota monitoring are tested and working on **Antigravity 2.38.0**.

> [!NOTE]
> This repository is a **clean-room, stdlib-only toolkit** (`agu`) with zero external dependencies (`pip install` not required). It patches only **local installation artifacts** on your own machine, installs no root CA certificates, and every patch is reversible.

# Antigravity Region Unlock (`agu`)

![Antigravity Region Unlock Control Center](assets/dashboard.png)

`agu` removes the regional gates in the Antigravity desktop client, IDE, and VS Code extension, and adds a full **Control Center (Web Dashboard + TUI + CLI)** with **Google OAuth multi-account login, 1-click account switching, live 5h/weekly quota bars, SmartDNS proxy relay, auto-repatch watcher, and 9-language UI**.

| Layer / Feature | What it solves | Technique |
|---|---|---|
| **L1 — Local Eligibility Gate** | `Unable to verify account eligibility` / `Eligibility check failed` | Same-length string patch in Go `language_server` (`ineligible` → `inexigible`), plus `agu ide` (`main.js`) & `agu vscode` (`extension.js`) |
| **L2 — Server Region Gate** | `User location is not supported for the API use` (HTTP 400 by IP) | Route only the 3 gate hostnames via `/etc/hosts` pin (`agu hosts`), `AG_LS_PROXY` (`agu proxy`), built-in SmartDNS relay (`agu serve-proxy`), or Windows NRPT |
| **Multi-Account & Quota** | Switching accounts & checking 5h/weekly limits | Direct Google OAuth2 PKCE login (`agu login`), profile switching (`agu accounts`), and live `retrieveUserQuotaSummary` monitor (`agu quota`) |
| **Web Dashboard & TUI** | Visual control center without memorizing flags | Localhost CSRF-protected dashboard (`agu ui`) with visual quota bars + interactive terminal menu (`agu`) |
| **UI Localization** | English-only Antigravity desktop UI | Guarded DOM translator injected into `app.asar` (`agu localize`) + 9-language CLI/Web UI (`en, fa, ru, be, ar, ko, es, zh, ps`) |
| **Safe Updates & Watcher** | Updates overwrite patches | Staged update applier (`agu update --apply`) + macOS LaunchAgent watcher (`--watch-install`) for auto-repatch |

Nothing here fabricates a result: `agu verify` reads the **client's own log** for the real verdict.

---

## Why the two gates are separate (and why L2 is not a patch)

**L1 is a client bug we can fix locally.** The Go binary gates the session on a protobuf field literal `ineligible`. Renaming that field name - and its Go `json:` tag - to an equal-length nonsense word means the JSON the client receives no longer carries a field it knows how to gate on. Because the replacement is **exactly the same length**, all Mach-O / PE / ELF offsets, relocations and section layout are untouched, so:

- the binary still loads and runs,
- `agu restore` rewinds to a **byte-identical** original,
- and on macOS the binary and the `.app` bundle are ad-hoc re-signed with quarantine stripped automatically.

**L2 is a network fact, not a client bug.** Google answers `HTTP 400 User location is not supported` for an in-block source IP on `cloudcode-pa.googleapis.com`, `daily-cloudcode-pa.googleapis.com`, and `aicode.googleapis.com`. No local byte patch can change a server-side IP decision. L2 therefore sends **only those three hostnames** through a permitted-region exit, chosen from:

1. an explicit `/etc/hosts` pin to a permitted-region address (`agu hosts --apply`),
2. an HTTP proxy the `language_server` is pointed at via a renamed 11-char env var `AG_LS_PROXY` (`agu proxy http://host:port`),
3. a Windows NRPT rule (no root, no hosts edit).

A plain TCP probe **cannot** see this gate (every exit answers 401/400). Only the client's own log proves it - that is what `agu verify` reads.

---

## Install

No dependencies. Python 3.9+.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # list installs, patch targets and current state (read-only)
```

Or `./agu.sh status`.

## Commands & All Options

### Global Flags (work with any command)
- `--lang <code>` — interface language (`en`, `fa`, `ru`, `be`, `ar`, `ko`, `es`, `zh`, `ps`)
- `--json` — emit machine-readable JSON output
- `-q`, `--quiet` — suppress non-essential output
- `-V`, `--version` — show `agu` version and exit

### Interactive Dashboards
```bash
agu                                    # open interactive terminal Control Center (TUI)
agu ui [--port N] [--no-browser]       # open localhost Web Dashboard (accounts, quota bars, L1/L2, doctor)
agu lang [code]                        # show or save interface language
```

### One-Shot Auto Unlock & L1 Patching
```bash
agu auto [--ui-lang fa]                # quit app, patch L1, localize UI, configure L2 proxy, relaunch & verify
agu status                             # list detected apps, binaries, IDE/VS Code targets, and patch state
agu patch [--proxy] [--no-resign] [--force]  # L1: string-patch Go binaries (--proxy adds AG_LS_PROXY route)
agu restore [--no-resign]              # revert L1 patch (byte-exact)
agu ide [--restore] [--path FILE]      # patch or restore Antigravity IDE main.js
agu vscode [--restore] [--path FILE]   # patch or restore Antigravity VS Code extension
```

### L2 Network & Proxy Routing
```bash
agu doctor                             # resolve & TCP-probe gate hosts via DoH / system DNS (read-only)
agu hosts [--apply | --remove]         # pin or unpin gate hosts in /etc/hosts (needs sudo/admin)
agu proxy <url>                        # configure AG_LS_PROXY (rejects ephemeral MITM proxy URLs)
agu serve-proxy [--port 10810] [--upstream URL]  # run local SmartDNS CONNECT relay
agu clean-env                          # remove stale HTTPS_PROXY / HTTP_PROXY env vars
```

### Multi-Account Login, Switching & Live Quota
```bash
agu login [name] [--no-browser] [--no-activate]  # sign in with Google (OAuth2 PKCE) and save/activate profile
agu accounts <scope> list|ls                     # list saved profiles (scope: cli-manager | ide)
agu accounts <scope> login [name] [--no-browser] [--no-activate]  # OAuth login into cli-manager
agu accounts <scope> save <name>                 # snapshot current live session as a named profile
agu accounts <scope> switch|use <name>           # switch active account profile
agu accounts <scope> rename <old> <new>          # rename a saved profile
agu accounts <scope> rm|remove <name>            # delete a saved profile
agu accounts <scope> logout                      # clear active live session for scope
agu quota [--scope cli-manager|ide] [--name P]   # show live 5h & weekly quota + reset countdowns
```

### UI Localization, Updates & Diagnostics
```bash
agu localize [--ui-lang fa]            # inject DOM translator into app.asar
agu unlocalize                         # restore pristine app.asar from .orig backup
agu verify                             # read client logs for real gate verdict (OK / BLOCKED)
agu logs [-n 30]                       # show recent agu diagnostic logs
agu update [--apply]                   # install staged update & re-patch
agu update --repatch                   # re-apply saved patches after an external update
agu update --watch-install             # install macOS LaunchAgent to auto-repatch after updates
agu update --watch-remove              # remove macOS auto-repatch LaunchAgent
```

## What `agu status` prints (real output on macOS, Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## Source map - what was folded in

| Upstream repo | Technique borrowed | Layer here |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | byte-gate patch of `language_server` / `agy` / `main.js` | L1 |
| QNIX `eligibility-antigravity-patcher` | same gates, executable-section scan + verify/rollback | L1 (safety model) |
| confeden `Antigravity` (AI Unlocker) | `ineligible→inexigible` rename + `AG_LS_PROXY` + DNS routing | **L1 + L2 core** |
| vezlin1 `antigravity-bypass-russia` | SmartDNS relay + local region patch | L2 |
| kakajan `antigravity-patch` | Windows `version.dll` proxy hijack | L2 (Windows NRPT path) |
| MIMICTE `Antigravity-zh-CN` | `app.asar` unpack + DOM translator | UI |
| justhil `agy-tool` | prompt / context-window binary patching | not included (separate concern) |

## Design constraints

- **Stdlib only.** No `pip install`, no vendored binaries, no network calls of its own.
- **Byte-exact reversibility.** Every write keeps an `.orig`; `restore`, `unhosts` and `unlocalize` return to the pristine state.
- **Non-destructive.** `patch` refuses to run while the app is open unless `--force`.
- **No TLS interception, no certificate installation, no telemetry.**
- **Truth over probes.** `verify` trusts the client's log, because a TCP probe answers 401/400 on every exit and cannot distinguish a working route from a blocked one.

## The auto-update caveat (important)

Patching `app.asar` or the Go binary invalidates Google's signature. On macOS, Squirrel.Mac then refuses to auto-update with:

```
Code signature did not pass validation
```

That is expected, not a bug. Install updates by hand, then re-patch:

```bash
agu update --apply      # ditto -xk of the staged zip, then reminds you to re-patch
agu patch
```

- **Windows:** `Expand-Archive` the staged zip, then `agu patch`.
- **Linux:** `sudo dpkg -i antigravity*.deb`, then `agu patch`.

## Verification & tests

```bash
python3 -m unittest discover -s tests -q
# Ran 54 tests — OK
```

The suite is stdlib-only and covers L1 byte-exact round-trips, idempotent hosts merging, `app.asar` round-trips, localizer injection/stripping, IDE/VS Code patching, SmartDNS relay allowlisting, i18n completeness across all 9 languages, Google OAuth PKCE login & profile lifecycle, quota parsing/issue classification, and Web Dashboard endpoints.

## Disclaimer

This is a third-party tool for bypassing a **regional restriction on a client you already own and have licensed**. It does not unlock paid features, grant access to data you were not entitled to, or defeat authentication - it only removes a location check and offers UI localization. Use it only where you accept the consequences under the provider's Terms of Service. Provided **as-is**, no warranty; you are responsible for your own installation.