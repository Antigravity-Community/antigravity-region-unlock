#!/usr/bin/env python3
"""Assert-based self-checks. Run: python3 tests/test_agu.py"""
import os, sys, tempfile, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agu import binary, network, localizer
from agu.asar import Asar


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
    hdr = {"files": {"dist": {"files": {"preload.js": {"size": 5, "offset": 0}}}}}
    a = Asar(hdr, b"ORIG!")
    a.write("dist/preload.js", b"PATCHED")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "t.asar")
    with open(path, "wb") as f:
        f.write(a.dump())
    b = Asar.load(path)
    assert b.read("dist/preload.js") == b"PATCHED"
    assert b.exists("dist/preload.js") and not b.exists("nope.js")


def test_localizer_inject_strip():
    payload = localizer._payload({"Goals": "اهداف"})
    assert payload.startswith(localizer.MARK)
    assert localizer.TERM in payload
    original = b'"use strict";\n'
    combined = payload + original
    idx = combined.find(localizer.TERM)
    assert combined[idx + len(localizer.TERM):] == original


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("PASS", name)
    print("all checks OK")
