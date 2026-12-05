"""Zero-dependency terminal UI engine for agu (stdlib only).

Provides ANSI-aware width calculation, rounded box-drawing cards, aligned
tables, semantic badges, latency spark-bars, progress bars, and non-blocking
TTY spinners. Respects NO_COLOR and AGU_COLOR=0|1.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import threading
import time
import unicodedata

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mK]")
_WIN_VT_DONE = False


def _enable_windows_vt() -> None:
    global _WIN_VT_DONE
    if _WIN_VT_DONE or os.name != "nt":
        return
    _WIN_VT_DONE = True
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        for handle_id in (-11, -12):  # STD_OUTPUT_HANDLE, STD_ERROR_HANDLE
            h = k32.GetStdHandle(handle_id)
            mode = ctypes.c_uint32()
            if k32.GetConsoleMode(h, ctypes.byref(mode)):
                k32.SetConsoleMode(h, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


def _env(key: str) -> str:
    return os.environ.get(key, "").strip()


def color_on() -> bool:
    if _env("NO_COLOR"):
        return False
    v = _env("AGU_COLOR")
    if v == "0":
        return False
    if v == "1":
        _enable_windows_vt()
        return True
    if sys.stdout.isatty():
        _enable_windows_vt()
        return True
    return False


def unicode_on() -> bool:
    enc = (getattr(sys.stdout, "encoding", None) or "utf-8").lower()
    return "utf" in enc


def term_width(default: int = 88, maximum: int = 104) -> int:
    try:
        cols = shutil.get_terminal_size((default, 24)).columns
    except OSError:
        cols = default
    return max(52, min(cols, maximum))


def strip_ansi(s: str) -> str:
    return _ANSI_RE.sub("", s)


def display_width(s: str) -> int:
    """Return terminal column width of a string, ignoring ANSI codes."""
    clean = strip_ansi(s)
    w = 0
    for ch in clean:
        cat = unicodedata.category(ch)
        if cat in ("Mn", "Me", "Cf"):
            continue
        ea = unicodedata.east_asian_width(ch)
        w += 2 if ea in ("W", "F") else 1
    return w


def pad(s: str, width: int, align: str = "left") -> str:
    """Pad string to visual `width` preserving ANSI escape sequences."""
    w = display_width(s)
    fill = " " * max(0, width - w)
    if align == "right":
        return fill + s
    if align == "center":
        left = len(fill) // 2
        right = len(fill) - left
        return (" " * left) + s + (" " * right)
    return s + fill


def truncate(s: str, max_w: int, ellipsis: str = "…") -> str:
    """Truncate plain or ANSI-free text to fit `max_w` columns."""
    clean = strip_ansi(s)
    if display_width(clean) <= max_w:
        return s
    ell_w = display_width(ellipsis)
    target = max(1, max_w - ell_w)
    out = []
    cur = 0
    for ch in clean:
        cat = unicodedata.category(ch)
        cw = 0 if cat in ("Mn", "Me", "Cf") else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if cur + cw > target:
            break
        out.append(ch)
        cur += cw
    return "".join(out) + ellipsis


# ---------- semantic colors ----------

def _c(s: str, code: str) -> str:
    return f"\033[{code}m{s}\033[0m" if color_on() else s


def ok(s: str) -> str: return _c(s, "32")
def bad(s: str) -> str: return _c(s, "31")
def warn(s: str) -> str: return _c(s, "33")
def info(s: str) -> str: return _c(s, "36")
def accent(s: str) -> str: return _c(s, "95")
def dim(s: str) -> str: return _c(s, "2")
def bold(s: str) -> str: return _c(s, "1")


def tone_fn(tone: str):
    return {
        "ok": ok,
        "bad": bad,
        "warn": warn,
        "info": info,
        "accent": accent,
        "dim": dim,
    }.get(tone, info)


def badge(label: str, tone: str = "info") -> str:
    dot = "●" if unicode_on() else "*"
    fn = tone_fn(tone)
    return fn(f"{dot} {label}")


def latency_bar(sec: float | None) -> str:
    """Render a compact visual latency indicator."""
    if sec is None:
        return bad("✕ unreachable" if unicode_on() else "x unreachable")
    ms = int(round(sec * 1000))
    if unicode_on():
        if ms < 120:
            bars, fn = "▆▇█", ok
        elif ms < 350:
            bars, fn = "▄▆░", warn
        else:
            bars, fn = "▂░░", bad
    else:
        if ms < 120:
            bars, fn = "###", ok
        elif ms < 350:
            bars, fn = "##.", warn
        else:
            bars, fn = "#..", bad
    return f"{fn(bars)} {fn(f'{ms}ms')}"


# ---------- layout components ----------

def banner(title: str, subtitle: str = "", version: str = "") -> str:
    w = term_width()
    u = unicode_on()
    tl, tr_, bl, br, h, v = ("╭", "╮", "╰", "╯", "─", "│") if u else ("+", "+", "+", "+", "-", "|")
    ver = f" v{version}" if version else ""
    head = f"{bold(accent(title))}{dim(ver)}"
    if subtitle:
        head = f"{head}  {dim('·')}  {dim(subtitle)}"
    inner = w - 4
    line = pad(head, inner)
    top = dim(tl + (h * (w - 2)) + tr_)
    mid = f"{dim(v)} {line} {dim(v)}"
    bot = dim(bl + (h * (w - 2)) + br)
    return "\n".join((top, mid, bot))


def card(title: str, lines: list[str], tone: str = "info", width: int | None = None) -> str:
    """Render a rounded box-drawing card with a titled header."""
    w = width or term_width()
    u = unicode_on()
    tl, tr_, bl, br, h, v = ("╭", "╮", "╰", "╯", "─", "│") if u else ("+", "+", "+", "+", "-", "|")
    fn = tone_fn(tone)
    title_txt = f" {bold(fn(title))} " if title else ""
    title_w = display_width(title_txt)
    rem = max(2, w - 3 - title_w)
    top = f"{dim(tl + h)}{title_txt}{dim((h * rem) + tr_)}"
    inner = w - 4
    body = []
    for raw in lines:
        if display_width(raw) > inner and "\x1b[" not in raw:
            raw = truncate(raw, inner)
        body.append(f"{dim(v)} {pad(raw, inner)} {dim(v)}")
    bot = dim(bl + (h * (w - 2)) + br)
    return "\n".join([top, *body, bot])


def table(headers: list[str], rows: list[list[str]], alignments: list[str] | None = None) -> str:
    """Render an aligned table with ANSI-aware column widths."""
    if not headers and not rows:
        return ""
    ncols = len(headers)
    aligns = alignments or ["left"] * ncols
    widths = [display_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row[:ncols]):
            widths[i] = max(widths[i], display_width(cell))

    sep = "  "
    h_char = "─" if unicode_on() else "-"
    lines = []
    if headers:
        hdr_cells = [bold(pad(h, widths[i], aligns[i])) for i, h in enumerate(headers)]
        lines.append("  " + sep.join(hdr_cells))
        lines.append("  " + dim(sep.join(h_char * widths[i] for i in range(ncols))))
    for row in rows:
        cells = [pad(row[i] if i < len(row) else "", widths[i], aligns[i]) for i in range(ncols)]
        lines.append("  " + sep.join(cells))
    return "\n".join(lines)


def progress_bar(current: int, total: int, label: str = "", width: int = 24) -> str:
    total = max(1, total)
    ratio = min(1.0, max(0.0, current / total))
    filled = int(round(ratio * width))
    u = unicode_on()
    f_ch, e_ch = ("█", "░") if u else ("#", "-")
    bar = ok(f_ch * filled) + dim(e_ch * (width - filled))
    pct = f"{int(ratio * 100):3d}%"
    tail = f"  {label}" if label else ""
    return f"[{bar}] {bold(pct)}{tail}"


class Spinner:
    """Non-blocking TTY spinner; prints a single static line when not a TTY."""

    FRAMES_U = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    FRAMES_A = ("|", "/", "-", "\\")

    def __init__(self, message: str):
        self.message = message
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._tty = sys.stdout.isatty() and not _env("NO_COLOR")

    def __enter__(self):
        if self._tty:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        else:
            print(f"  {info('...')} {self.message}", flush=True)
        return self

    def _spin(self):
        frames = self.FRAMES_U if unicode_on() else self.FRAMES_A
        i = 0
        while not self._stop.is_set():
            f = info(frames[i % len(frames)])
            sys.stdout.write(f"\r  {f} {self.message}")
            sys.stdout.flush()
            i += 1
            self._stop.wait(0.09)

    def __exit__(self, exc_type, exc, tb):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=0.3)
            sys.stdout.write("\r" + (" " * (display_width(self.message) + 8)) + "\r")
            sys.stdout.flush()
