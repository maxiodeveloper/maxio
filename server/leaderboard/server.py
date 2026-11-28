"""maxio PC Score leaderboard: a tiny HTTP service, Python standard library only.

    python server.py --port 8787 --db scores.db

A score arrives only when a user presses "Share score" in the app. It holds the score, its
parts, the app and formula version, the hardware names and an optional display name. There
are no accounts, and the sender's address is used in memory for rate limiting only: it is
never written to the database or to a log.

    POST /api/scores   share one score (JSON)
    GET  /api/top      best score per rig, newest formula; ?days=7&limit=50
    GET  /api/health

Scores are self-reported and cannot be verified, so the board is for fun, not proof.
Run it behind a reverse proxy that adds TLS; set --trust-proxy so the rate limit sees the
real client address from X-Forwarded-For.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MAX_BODY = 4096
MAX_SCORE = 30_000  # far above any real rig; anything higher is a typo or a prank
PER_HOUR = 6  # shared scores per address per hour
FORMULAS = {1}  # PC Score formula versions this board accepts

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.\-]{0,23}")
_HARDWARE = re.compile(r"[A-Za-z0-9 ()@+,.\-/_]{1,80}")
_VERSION = re.compile(r"\d+(\.\d+){1,3}")

SCHEMA = """
CREATE TABLE IF NOT EXISTS scores (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, name TEXT NOT NULL, score INTEGER NOT NULL,
  formula INTEGER NOT NULL, app TEXT NOT NULL, gpu TEXT NOT NULL, vram_gb INTEGER NOT NULL,
  cpu TEXT NOT NULL, ram_gb INTEGER NOT NULL, gpu_ai INTEGER NOT NULL, cpu_part INTEGER NOT NULL,
  memory INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS scores_at ON scores(at);
"""


class Invalid(ValueError):
    pass


def _int(data: dict, key: str, lo: int, hi: int) -> int:
    v = data.get(key)
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Invalid(f"{key} must be a whole number from {lo} to {hi}")
    return v


def _text(data: dict, key: str, pattern: re.Pattern) -> str:
    v = data.get(key)
    if not isinstance(v, str) or not pattern.fullmatch(v.strip()):
        raise Invalid(f"{key} is missing or has characters that are not allowed")
    return v.strip()


def validate(data: object) -> dict:
    """A clean row from a shared score, or Invalid with a reason the app can show."""
    if not isinstance(data, dict):
        raise Invalid("expected a JSON object")
    if data.get("partial"):
        raise Invalid("partial scores (a test was skipped) are not listed")
    formula = _int(data, "formula", 1, 99)
    if formula not in FORMULAS:
        raise Invalid("this PC Score formula is not accepted; update maxio")
    parts = data.get("parts")
    if not isinstance(parts, dict):
        raise Invalid("parts is missing")
    name = data.get("name") or "Anonymous rig"
    if not isinstance(name, str) or not _NAME.fullmatch(name.strip()):
        raise Invalid("name may use letters, numbers, spaces and . _ - (up to 24 characters)")
    return {
        "name": name.strip(), "score": _int(data, "score", 1, MAX_SCORE), "formula": formula,
        "app": _text(data, "app", _VERSION), "gpu": _text(data, "gpu", _HARDWARE),
        "vram_gb": _int(data, "vram_gb", 0, 512), "cpu": _text(data, "cpu", _HARDWARE),
        "ram_gb": _int(data, "ram_gb", 1, 4096), "gpu_ai": _int(parts, "gpu_ai", 0, MAX_SCORE),
        "cpu_part": _int(parts, "cpu", 0, MAX_SCORE), "memory": _int(parts, "memory", 0, MAX_SCORE),
    }


class Board:
    def __init__(self, db_path: str) -> None:
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()
        self.recent: dict[str, list[float]] = {}  # address -> times of its last shares (memory only)

    def allowed(self, address: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self.lock:
            times = [t for t in self.recent.get(address, []) if now - t < 3600]
            ok = len(times) < PER_HOUR
            if ok:
                times.append(now)
            self.recent[address] = times
            if len(self.recent) > 50_000:  # forget idle addresses instead of growing forever
                self.recent = {a: ts for a, ts in self.recent.items() if ts and now - ts[-1] < 3600}
            return ok

    def add(self, row: dict, now: datetime | None = None) -> int:
        at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO scores (at, name, score, formula, app, gpu, vram_gb, cpu, ram_gb, gpu_ai, cpu_part, memory)"
                " VALUES (:at, :name, :score, :formula, :app, :gpu, :vram_gb, :cpu, :ram_gb, :gpu_ai, :cpu_part, :memory)",
                {**row, "at": at})
            self.db.commit()
            return int(cur.lastrowid)

    def top(self, days: int = 7, limit: int = 50, now: datetime | None = None) -> list[dict]:
        """Best score of each rig (same name, graphics card and processor) in the last `days`."""
        since = ((now or datetime.now(timezone.utc)) - timedelta(days=days)).isoformat(timespec="seconds")
        with self.lock:
            rows = self.db.execute(
                "SELECT name, MAX(score), gpu, vram_gb, cpu, ram_gb, gpu_ai, cpu_part, memory, at FROM scores"
                " WHERE at >= ? AND formula = ? GROUP BY name, gpu, cpu ORDER BY MAX(score) DESC, at ASC LIMIT ?",
                (since, max(FORMULAS), limit)).fetchall()
        return [{"rank": rank, "name": r[0], "score": r[1], "gpu": r[2], "vram_gb": r[3], "cpu": r[4],
                 "ram_gb": r[5], "parts": {"gpu_ai": r[6], "cpu": r[7], "memory": r[8]}, "at": r[9]}
                for rank, r in enumerate(rows, 1)]


def make_handler(board: Board, trust_proxy: bool):
    class Handler(BaseHTTPRequestHandler):
        server_version = "maxio-leaderboard"

        def log_message(self, *args) -> None:  # no access log: addresses are not recorded
            pass

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _address(self) -> str:
            if trust_proxy:
                forwarded = self.headers.get("X-Forwarded-For", "")
                if forwarded:
                    return forwarded.split(",")[0].strip()
            return self.client_address[0]

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if url.path == "/api/health":
                return self._send(200, {"ok": True})
            if url.path == "/api/top":
                q = parse_qs(url.query)
                try:
                    days = min(max(int(q.get("days", ["7"])[0]), 1), 3650)
                    limit = min(max(int(q.get("limit", ["50"])[0]), 1), 200)
                except ValueError:
                    return self._send(400, {"error": "days and limit must be numbers"})
                return self._send(200, {"days": days, "rigs": board.top(days, limit)})
            self._send(404, {"error": "not found"})

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/scores":
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 < length <= MAX_BODY:
                return self._send(413, {"error": "the score is missing or too large"})
            if not board.allowed(self._address()):
                return self._send(429, {"error": "too many scores from this network; try again in an hour"})
            try:
                row = validate(json.loads(self.rfile.read(length).decode("utf-8")))
            except Invalid as exc:
                return self._send(400, {"error": str(exc)})
            except (ValueError, UnicodeDecodeError):
                return self._send(400, {"error": "not valid JSON"})
            board.add(row)
            rigs = board.top(7, 200)
            rank = next((r["rank"] for r in rigs if (r["name"], r["gpu"], r["cpu"]) ==
                         (row["name"], row["gpu"], row["cpu"])), None)
            self._send(201, {"ok": True, "rank_this_week": rank, "rigs_this_week": len(rigs)})

    return Handler


def serve(port: int, db_path: str, host: str = "127.0.0.1", trust_proxy: bool = False) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(Board(db_path), trust_proxy))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--host", default="127.0.0.1", help="keep 127.0.0.1 behind a reverse proxy")
    parser.add_argument("--db", default="scores.db")
    parser.add_argument("--trust-proxy", action="store_true", help="read the client address from X-Forwarded-For")
    args = parser.parse_args()
    httpd = serve(args.port, args.db, args.host, args.trust_proxy)
    print(f"maxio leaderboard on http://{args.host}:{args.port}")
    httpd.serve_forever()
