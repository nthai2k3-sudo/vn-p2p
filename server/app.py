"""API + web tĩnh bằng thư viện chuẩn (không cần FastAPI). Chạy: python -m server.app"""
import json
import csv
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from abm_simulation.model import LendingModel
from abm_simulation.params import Params
from abm_simulation.compare_budgets import VHLSS_2024

STATIC = Path(__file__).resolve().parent / "static"
RESULTS = STATIC.parent.parent / "outputs" / "budget_main_analysis"
FILES = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/dashboard.css": ("dashboard.css", "text/css"),
    "/sepolia.js": ("sepolia.js", "text/javascript"),
    "/demo-assets/ethers.min.js": ("demo-assets/ethers.min.js", "text/javascript"),
    "/demo-assets/contracts.json": ("demo-assets/contracts.json", "application/json"),
}
LOCK = threading.Lock()
S = {"model": LendingModel(2, Params(paired_inputs=True))}
CODE = {"lender": "L", "honest_borrower": "H", "strategic_borrower": "S"}

def new_model(data, current):
    profile = data.get("profile", "vhlss_2024" if current.p.household_budget_groups else "legacy")
    version = data.get("version", current.version)
    seed = data.get("seed", current.p.seed)
    term = data.get("term_months", current.p.term)
    if profile not in ("legacy", "vhlss_2024") or type(version) is not int or version not in (1, 2, 3):
        raise ValueError("Bộ dữ liệu hoặc phiên bản không hợp lệ.")
    if type(term) is not int or term not in (6, 12) or type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("Kỳ hạn hoặc seed không hợp lệ.")
    params = Params(term=term, seed=seed, paired_inputs=True)
    if profile == "vhlss_2024":
        params.household_budget_groups = VHLSS_2024
        params.discretionary_spend = 0
    return LendingModel(version, params)


def snapshot(m):
    return {
        "metrics": m.history[-1], "history": m.history, "max_month": m.p.months,
        "agents": [[a.unique_id, CODE[a.kind], a.status[0]] for a in m.agents],
        "invariants": m.check_invariants(),
        "config": {"version": m.version, "seed": m.p.seed, "term_months": m.p.term,
                   "profile": "vhlss_2024" if m.p.household_budget_groups else "legacy"},
        "access": {"funded": len(m.funded_borrowers), "loans": m.loans_cum,
                   "guarantor_net": m.guarantor_fees - m.guarantor_loss},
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
        if u.path == "/api/results":
            try:
                with (RESULTS / "means.csv").open(encoding="utf-8", newline="") as f:
                    main = [r for r in csv.DictReader(f) if r["scenario"] == "reference"]
                with (RESULTS / "term_comparison_means.csv").open(encoding="utf-8", newline="") as f:
                    terms = list(csv.DictReader(f))
            except (OSError, KeyError):
                return self._send({"error": "Chưa có tệp kết quả ABM đã tổng hợp."}, 404)
            return self._send({"main": main, "terms": terms})
        if u.path in FILES:
            name, ctype = FILES[u.path]
            try:
                return self._send((STATIC / name).read_bytes(), ctype=ctype + "; charset=utf-8")
            except OSError:
                return self._send({"error": "Tệp chưa được tạo."}, 404)
        with LOCK:
            if u.path == "/api/state":
                return self._send(snapshot(S["model"]))
            if u.path == "/api/agent":
                try:
                    aid = int(parse_qs(u.query).get("id", ["0"])[0])
                except ValueError:
                    return self._send({"error": "Mã tác tử không hợp lệ."}, 400)
                return self._send(agent_detail(S["model"], aid))
        self._send({"error": "not found"}, 404)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= 4096:
                raise ValueError()
            data = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(data, dict):
                raise ValueError()
        except ValueError:
            return self._send({"error": "Yêu cầu không hợp lệ."}, 400)
        u = urlparse(self.path)
        with LOCK:
            m = S["model"]
            if u.path == "/api/step":
                steps = data.get("n", 1)
                if type(steps) is not int or not 1 <= steps <= 60:
                    return self._send({"error": "Số bước phải từ 1 đến 60."}, 400)
                for _ in range(min(steps, m.p.months - m.month)):
                    m.step()
            elif u.path == "/api/reset":
                try:
                    S["model"] = m = new_model(data, m)
                except ValueError as error:
                    return self._send({"error": str(error)}, 400)
            else:
                return self._send({"error": "not found"}, 404)
            return self._send(snapshot(m))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Dashboard: http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), H).serve_forever()
