# Antigravity Region Unlock (`agu`)

Clean, stdlib-only toolkit that reproduces the working core of nine open-source
Antigravity region-lock projects in one auditable Python package. Three
independent layers, each toggleable and reversible:

| Layer | What it fixes | How |
|---|---|---|
| **L1 local gate** | `Unable to verify account eligibility` / `Eligibility check failed` | same-length string rename inside the Go `language_server` (`ineligible` → `inexigible`) |
| **L2 server gate** | `User location is not supported for the API use` | route the gate hosts through a permitted-region exit (hosts pin / proxy / NRPT) |
| UI | English-only interface | guarded DOM translator injected into the renderer |

Nothing here talks to Google. Every change is local, byte-exact reversible, and
never fabricates a result — `agu verify` reads the client's own log for the truth.

## Source map (what was folded in)

| Repo | Technique | Layer here |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | byte-gate patch of `language_server` / `agy` / `main.js` | L1 |
| QNIX `eligibility-antigravity-patcher` | same gates, executable-section scan + verify/rollback | L1 (safety model) |
| confeden `Antigravity` (AI Unlocker) | `ineligible→inexigible` rename + `AG_LS_PROXY` + DNS routing | **L1 + L2 core** |
| vezlin1 `antigravity-bypass-russia` | SmartDNS relay + local region patch | L2 |
| kakajan `antigravity-patch` | Windows `version.dll` proxy hijack | L2 (Windows NRPT path) |
| MIMICTE `Antigravity-zh-CN` | `app.asar` unpack + DOM translator | UI |
| justhil `agy-tool` | prompt / context-window binary patching | not included (separate concern) |

## Install

No dependencies. Python 3.9+.

```bash
cd projects/antigravity-region-unlock
python3 -m agu status
```

Or `./agu.sh status`.

## Commands

```bash
agu status                    # list targets + patch state (read-only)
agu patch                     # L1: string-patch the Go binaries
agu patch --proxy             # L1 + install AG_LS_PROXY route support
agu restore                   # revert L1 (byte-exact)
agu doctor                    # L2: resolve + TCP-probe gate hosts (read-only)
agu hosts --apply             # L2: pin gate hosts to permitted-region IPs (needs sudo)
agu hosts --remove            # L2: remove the pins
agu proxy http://host:port    # L2: point language_server at a permitted-region proxy (no root)
agu localize --lang fa        # UI: inject Persian translator into app.asar
agu unlocalize                # UI: restore app.asar from .orig
agu verify                    # read the client's own log for the real verdict
agu update --apply            # install a staged update, then re-run `agu patch`
```

## How the two gates actually work

**L1** — the Go binary gates the client on a protobuf field literal `ineligible`.
Renaming the field name (and its Go `json:` tag) to an equal-length nonsense word
means the JSON the client receives no longer carries a field it can gate on. Same
length ⇒ PE/Mach-O/ELF offsets, relocations and layout are untouched ⇒ revert is
byte-identical. On macOS the binary and bundle are ad-hoc re-signed and stripped
of quarantine automatically.

**L2** — Google still answers `400` for an in-block source IP on
`cloudcode-pa.googleapis.com` / `daily-cloudcode-pa.googleapis.com` /
`aicode.googleapis.com`. This is a network fact, not a client bug: no local byte
patch can change it. L2 sends only those three hostnames through a
permitted-region exit (explicit hosts pin, an HTTP proxy via `AG_LS_PROXY`, or a
Windows NRPT rule). A TCP probe cannot see this gate — only the client's log
(`agu verify`) proves it.

## The auto-update caveat (important)

Patching `app.asar` / the binary invalidates Google's signature. On macOS
Squirrel.Mac then refuses to auto-update:

```
Code signature did not pass validation
```

This is expected. Install updates by hand, then re-patch:

```bash
agu update --apply      # runs ditto -xk of the staged zip, then reminds you to re-patch
agu patch
```

Windows: `Expand-Archive` the staged zip then `agu patch`. Linux: `sudo dpkg -i
antigravity*.deb` then `agu patch`.

## Safety

- `restore` / `unhosts` / `unlocalize` all return to the original. `localize`
  keeps `app.asar.orig` for an exact revert.
- `patch` refuses to run while the app is open unless `--force` (writing over a
  running binary is safe on macOS — the next launch picks it up — but the running
  session won't).
- No TLS interception, no certificates installed, no telemetry.

This is a third-party tool for bypassing a regional restriction. Use it only
where you accept the ToS consequences; it grants no rights the server does not
already return.

## Tests

```bash
python3 tests/test_agu.py
```
