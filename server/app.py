"""API + web tĩnh bằng thư viện chuẩn (không cần FastAPI). Chạy: python -m server.app"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from abm_simulation.model import LendingModel

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
LOCK = threading.Lock()
S = {"model": LendingModel(2)}
CODE = {"lender": "L", "honest_borrower": "H", "strategic_borrower": "S"}


def snapshot(m):
    return {
        "metrics": m.history[-1], "history": m.history, "max_month": m.p.months,
        "agents": [[a.unique_id, CODE[a.kind], a.status[0]] for a in m.agents],
        "invariants": m.check_invariants(),
    }


def agent_detail(m, aid):
    for a in m.agents:
        if a.unique_id == aid:
            keys = ["kind", "status", "balance", "income", "living_cost", "principal", "outstanding",
                    "rate", "collateral", "stake", "guarantor_stake", "credit_score", "shares", "missed"]
            return {k: (round(getattr(a, k), 4) if isinstance(getattr(a, k), float) else getattr(a, k)) for k in keys}
    return {}


class H(BaseHTTPRequestHandler):
    def _send(self, obj, code=200, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        with LOCK:
            if u.path == "/api/state":
                return self._send(snapshot(S["model"]))
            if u.path == "/api/agent":
                return self._send(agent_detail(S["model"], int(parse_qs(u.query).get("id", ["0"])[0])))
        if u.path in ("/", "/index.html"):
            with open(os.path.join(STATIC, "index.html"), "rb") as f:
                return self._send(f.read(), ctype="text/html; charset=utf-8")
        self._send({"error": "not found"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(n) or b"{}")
        u = urlparse(self.path)
        with LOCK:
            m = S["model"]
            if u.path == "/api/step":
                for _ in range(int(data.get("n", 1))):
                    if m.month < m.p.months:
                        m.step()
            elif u.path == "/api/reset":
                S["model"] = m = LendingModel(int(data.get("version", m.version)), seed=int(data.get("seed", m.p.seed)))
            else:
                return self._send({"error": "not found"}, 404)
            return self._send(snapshot(m))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Dashboard: http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), H).serve_forever()
