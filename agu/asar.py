"""Minimal, dependency-free ASAR read/rewrite.

ASAR layout (verified against Antigravity 2.38.0):
    u32 @0  = 4
    u32 @4  = 8 + padded_json_len
    u32 @8  = 4 + padded_json_len
    u32 @12 = raw json length
    @16     = json bytes, space-padded to a 4-byte boundary
    then    = packed file blob; each file has an absolute `offset` into it.

To change one file we append its new bytes to the blob, repoint that entry's
offset/size, and re-serialise the header. Other entries keep their absolute
offsets, so nothing else moves.
"""
from __future__ import annotations
import hashlib, json, struct


def _pad4(n: int) -> int:
    return (4 - n % 4) % 4


class Asar:
    def __init__(self, header: dict, blob: bytes):
        self.header = header
        self.blob = bytearray(blob)

    # -- construction --

    @classmethod
    def load(cls, path: str) -> "Asar":
        raw = open(path, "rb").read()
        jlen = struct.unpack_from("<I", raw, 12)[0]
        header = json.loads(raw[16:16 + jlen].decode("utf-8"))
        blob_start = 16 + jlen + _pad4(jlen)
        return cls(header, raw[blob_start:])

    def _node(self, arc_path: str) -> dict:
        path = arc_path.strip("/").split("/")
        node = self.header
        for part in path[:-1]:
            node = node["files"][part]
        return node["files"][path[-1]]

    def read(self, arc_path: str) -> bytes:
        meta = self._node(arc_path)
        off, size = int(meta["offset"]), int(meta["size"])
        return bytes(self.blob[off:off + size])

    def exists(self, arc_path: str) -> bool:
        try:
            self._node(arc_path)
            return True
        except (KeyError, IndexError):
            return False

    def write(self, arc_path: str, content: bytes) -> None:
        meta = self._node(arc_path)
        meta["offset"] = str(len(self.blob))
        meta["size"] = len(content)
        if "integrity" in meta and isinstance(meta["integrity"], dict):
            bs = int(meta["integrity"].get("blockSize") or 4 * 1024 * 1024)
            meta["integrity"]["algorithm"] = "SHA256"
            meta["integrity"]["hash"] = hashlib.sha256(content).hexdigest()
            meta["integrity"]["blocks"] = [
                hashlib.sha256(content[i:i + bs]).hexdigest()
                for i in range(0, len(content), bs)
            ] or [hashlib.sha256(b"").hexdigest()]
        self.blob += content

    # -- serialise --

    def dump(self) -> bytes:
        jb = json.dumps(self.header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        jp = jb + b" " * _pad4(len(jb))
        header = (struct.pack("<I", 4)
                  + struct.pack("<I", 8 + len(jp))
                  + struct.pack("<I", 4 + len(jp))
                  + struct.pack("<I", len(jb))
                  + jp)
        return header + bytes(self.blob)


# ---- self-check ----
if __name__ == "__main__":
    a = Asar({"files": {"x.js": {"size": 3, "offset": 0}}}, b"abc")
    a.write("x.js", b"hello world")
    assert a.read("x.js") == b"hello world"
    b = Asar.load.__self__ if False else None
    # round-trip header
    dumped = a.dump()
    jlen = struct.unpack_from("<I", dumped, 12)[0]
    hdr = json.loads(dumped[16:16 + jlen])
    assert hdr["files"]["x.js"]["size"] == 11
    print("asar.py self-check OK")
