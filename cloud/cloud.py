"""Mock of our cloud. Treat this file as given: you don't need to change it.

Port 8080 (site network): POST /v1/hi takes one HI message and returns a prognosis.
Port 8081 (your machine, http://localhost:18081): control panel for testing.

  GET /status              current mode and counters
  GET /mode?set=up         normal operation
  GET /mode?set=down       refuse every message (HTTP 503)
  GET /mode?set=slow&ms=N  answer after N milliseconds
  GET /received?last=N     the last N messages the cloud received

Every message received is appended to /data/received.jsonl.
You can also switch the cloud off completely: docker compose stop cloud

Note: like any real service, this one is updated by its owners from time to time.
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DATA = os.environ.get("DATA_DIR", "/data")
SWITCH_AFTER = int(os.environ.get("CLOUD_UPDATE_AFTER", "150"))
HI_FAILURE = 0.9  # HI rises with damage; this level counts as end of life

lock = threading.Lock()
state = {"mode": "up", "slow_ms": 0, "received": 0, "accepted": 0}
history: dict[str, list[tuple[float, float]]] = {}
os.makedirs(DATA, exist_ok=True)
RECEIVED = os.path.join(DATA, "received.jsonl")


def prognosis(sid: str, ts: float, hi: float) -> tuple[float, float, float]:
    """Remaining useful life in hours, with a rough 10-90% band."""
    pts = history.setdefault(sid, [])
    pts.append((ts, hi))
    del pts[:-300]
    if len(pts) < 10:
        return float("nan"), float("nan"), float("nan")
    n = len(pts)
    mt = sum(p[0] for p in pts) / n
    mh = sum(p[1] for p in pts) / n
    var = sum((p[0] - mt) ** 2 for p in pts)
    slope = sum((p[0] - mt) * (p[1] - mh) for p in pts) / var if var else 0.0
    if slope <= 0:  # no upward trend visible yet
        return float("nan"), float("nan"), float("nan")
    rul = max(0.0, (HI_FAILURE - hi) / slope) / 3600
    return round(rul, 3), round(rul * 0.8, 3), round(rul * 1.25, 3)


class Ingest(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/v1/hi":
            return self.reply(404, {"error": "not found"})
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        with lock:
            state["received"] += 1
            mode, slow = state["mode"], state["slow_ms"]
        if mode == "down":
            return self.reply(503, {"error": "service unavailable"})
        if slow:
            time.sleep(slow / 1000)
        try:
            msg = json.loads(raw)
            sid, ts, hi = str(msg["structure_id"]), float(msg["ts"]), float(msg["hi"])
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "expected JSON with structure_id, ts, hi"})
        with lock:
            state["accepted"] += 1
            n = state["accepted"]
            with open(RECEIVED, "a") as f:
                f.write(json.dumps({"received_at": time.time(), "body": msg}) + "\n")
            rul, lo, hi_b = prognosis(sid, ts, hi)
        ref = msg.get("seq")
        if n <= SWITCH_AFTER:
            return self.reply(200, {"structure_id": sid, "seq": ref, "rul_hours": rul})
        return self.reply(200, {
            "schema": 2,
            "structure": sid,
            "ref": ref,
            "prognosis": {"rul": {"value": rul, "unit": "h", "p10": lo, "p90": hi_b}},
        })


class Control(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/mode":
            with lock:
                if q.get("set") in ("up", "down", "slow"):
                    state["mode"] = "up" if q["set"] == "slow" else q["set"]
                    state["slow_ms"] = int(q.get("ms", "2000")) if q["set"] == "slow" else 0
        if u.path == "/received":
            last = int(q.get("last", "20"))
            try:
                with open(RECEIVED) as f:
                    lines = f.readlines()[-last:]
            except FileNotFoundError:
                lines = []
            body = [json.loads(line) for line in lines]
        else:
            with lock:
                body = dict(state)
        data = json.dumps(body, indent=2).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    threading.Thread(
        target=ThreadingHTTPServer(("0.0.0.0", 8081), Control).serve_forever, daemon=True
    ).start()
    print("mock cloud: ingest on :8080, control on :8081", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Ingest).serve_forever()
