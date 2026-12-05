**[English](README.md)** | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!NOTE]
>This repository is a **clean-room, stdlib-only toolkit** that reproduces the working core of nine open-source Antigravity region-lock projects in one auditable Python package (`agu`, ~1.1k LOC). It patches only **local installation artifacts** on your own machine - it talks to no Google endpoint itself, installs no certificates, and every change is byte-exact reversible.

# Antigravity Region Unlock (`agu`)

![Antigravity Region Unlock Control Center](assets/dashboard.png)

`agu` removes the two independent gates that make the Antigravity desktop client refuse to work outside a permitted region, plus an optional UI localization layer. Each layer is **toggleable and reversible**.

| Layer | Symptom it fixes | Technique |
|---|---|---|
| **L1 - local eligibility gate** | `Unable to verify account eligibility` / `Eligibility check failed` | same-length string rename inside the Go `language_server` (`ineligible` → `inexigible`) |
| **L2 - server region gate** | `User location is not supported for the API use` (HTTP 400 by source IP) | route only the three gate hostnames through a permitted-region exit (hosts pin / HTTP proxy / Windows NRPT) |
| **UI - localization** | English-only interface | guarded DOM translator injected into the Electron renderer |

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

## Commands

```bash
agu status                    # list targets + patch state (read-only)
agu patch                     # L1: same-length string patch of the Go binaries
agu patch --proxy             # L1 + install AG_LS_PROXY route support
agu restore                   # revert L1 (byte-exact)
agu doctor                    # L2: resolve + probe the gate hosts (read-only plan)
agu hosts --apply             # L2: pin the gate hosts to permitted-region IPs (needs sudo)
agu hosts --remove            # L2: remove the pins
agu proxy http://host:port    # L2: point language_server at a proxy (no root)
agu localize --lang fa        # UI: inject a Persian translator into app.asar
agu unlocalize                # UI: restore app.asar from .orig
agu verify                    # read the client's own log for the real verdict
agu update --apply            # install a staged update, then re-run `agu patch`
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
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

The suite is assert-based, stdlib-only, and covers the four invariants that matter: the rename is length-preserving and round-trips byte-exactly; hosts merges are idempotent; the `app.asar` header round-trips a patched file; the localizer payload never corrupts the trailing original source.

## Disclaimer

This is a third-party tool for bypassing a **regional restriction on a client you already own and have licensed**. It does not unlock paid features, grant access to data you were not entitled to, or defeat authentication - it only removes a location check and offers UI localization. Use it only where you accept the consequences under the provider's Terms of Service. Provided **as-is**, no warranty; you are responsible for your own installation.