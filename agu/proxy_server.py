"""Stdlib-only local HTTP CONNECT SmartDNS relay for Layer 2 (`AG_LS_PROXY`).

Listens on 127.0.0.1:<port> (default 53129) and tunnels ONLY the three
Google Antigravity gate hostnames via DoH-discovered IPv4 addresses (with
automatic failure cooldown) or an optional upstream HTTP/SOCKS5 proxy.

Zero TLS interception, zero certificates, zero external dependencies.
"""
from __future__ import annotations

import os
import select
import socket
import struct
import threading
import time
from urllib.parse import urlparse

from . import network

DEFAULT_PORT = 53129
_COOLDOWN_SEC = 45.0


class SmartRelay:
    """Thread-safe local HTTP CONNECT relay with DoH IP pool + cooldown."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = DEFAULT_PORT,
        upstream: str | None = None,
        allow_all: bool = False,
    ):
        self.host = host
        self.port = port
        self.upstream = upstream
        self.allow_all = allow_all
        self._lock = threading.Lock()
        self._ip_cache: dict[str, tuple[float, list[str]]] = {}
        self._cooldown: dict[str, float] = {}
        self._srv: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.stats = {"requests": 0, "allowed": 0, "blocked": 0, "errors": 0}

    def _resolve_candidates(self, target_host: str) -> list[str]:
        now = time.time()
        with self._lock:
            cached = self._ip_cache.get(target_host)
            if cached and (now - cached[0]) < 120.0:
                ips = list(cached[1])
            else:
                ips = []
        if not ips:
            ips = network.doh_resolve(target_host, timeout=3.0) or network.resolvable(target_host)
            with self._lock:
                self._ip_cache[target_host] = (now, list(ips))
        with self._lock:
            healthy = [ip for ip in ips if self._cooldown.get(ip, 0.0) <= now]
        return healthy or ips

    def _mark_bad(self, ip: str) -> None:
        with self._lock:
            self._cooldown[ip] = time.time() + _COOLDOWN_SEC

    def _connect_upstream(self, target_host: str, target_port: int) -> socket.socket:
        if self.upstream:
            u = urlparse(self.upstream if "://" in self.upstream else f"http://{self.upstream}")
            uhost = u.hostname or "127.0.0.1"
            uport = u.port or (1080 if u.scheme.startswith("socks") else 8080)
            s = socket.create_connection((uhost, uport), timeout=6.0)
            if u.scheme.startswith("socks5"):
                s.sendall(b"\x05\x01\x00")
                if s.recv(2) != b"\x05\x00":
                    s.close()
                    raise OSError("SOCKS5 greeting failed")
                hb = target_host.encode("ascii")
                s.sendall(b"\x05\x01\x00\x03" + bytes([len(hb)]) + hb + struct.pack("!H", target_port))
                hdr = s.recv(4)
                if len(hdr) < 4 or hdr[1] != 0:
                    s.close()
                    raise OSError("SOCKS5 connect rejected")
                atyp = hdr[3]
                if atyp == 1:
                    s.recv(4 + 2)
                elif atyp == 3:
                    ln = s.recv(1)[0]
                    s.recv(ln + 2)
                elif atyp == 4:
                    s.recv(16 + 2)
                return s
            # HTTP CONNECT upstream
            s.sendall(f"CONNECT {target_host}:{target_port} HTTP/1.1\r\nHost: {target_host}:{target_port}\r\n\r\n".encode())
            resp = s.recv(4096)
            if b"200" not in resp.split(b"\r\n", 1)[0]:
                s.close()
                raise OSError("Upstream CONNECT rejected")
            return s

        last_err: Exception | None = None
        for ip in self._resolve_candidates(target_host):
            try:
                return socket.create_connection((ip, target_port), timeout=4.0)
            except OSError as e:
                last_err = e
                self._mark_bad(ip)
        raise last_err or OSError(f"No reachable IP for {target_host}")

    def _pipe(self, a: socket.socket, b: socket.socket) -> None:
        sockets = [a, b]
        try:
            while not self._stop.is_set():
                r, _, _ = select.select(sockets, [], [], 1.0)
                if not r:
                    continue
                for sock in r:
                    data = sock.recv(65536)
                    if not data:
                        return
                    peer = b if sock is a else a
                    peer.sendall(data)
        except OSError:
            pass

    def _handle_client(self, conn: socket.socket) -> None:
        remote: socket.socket | None = None
        try:
            conn.settimeout(5.0)
            buf = b""
            while b"\r\n\r\n" not in buf and len(buf) < 8192:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                buf += chunk
            first = buf.split(b"\r\n", 1)[0].decode("latin1", errors="replace")
            parts = first.split()
            if len(parts) < 2 or parts[0].upper() != "CONNECT":
                conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\nConnection: close\r\n\r\n")
                return
            self.stats["requests"] += 1
            host_port = parts[1]
            if ":" in host_port:
                thost, tport_s = host_port.rsplit(":", 1)
                tport = int(tport_s)
            else:
                thost, tport = host_port, 443

            if not self.allow_all and thost not in network.GATE_HOSTS:
                self.stats["blocked"] += 1
                conn.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                return

            self.stats["allowed"] += 1
            remote = self._connect_upstream(thost, tport)
            conn.settimeout(None)
            remote.settimeout(None)
            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            self._pipe(conn, remote)
        except Exception:
            self.stats["errors"] += 1
            try:
                conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
        finally:
            if remote is not None:
                try:
                    remote.close()
                except OSError:
                    pass
            try:
                conn.close()
            except OSError:
                pass

    def start(self, background: bool = True) -> int:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(64)
        srv.settimeout(0.5)
        self._srv = srv
        self.port = srv.getsockname()[1]

        def _loop():
            while not self._stop.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                t = threading.Thread(target=self._handle_client, args=(conn,), daemon=True)
                t.start()

        if background:
            self._thread = threading.Thread(target=_loop, daemon=True)
            self._thread.start()
            return self.port
        _loop()
        return self.port

    def stop(self) -> None:
        self._stop.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"
