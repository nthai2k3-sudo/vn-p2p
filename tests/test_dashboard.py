import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from server import app


class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.initial = app.S["model"]
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.H)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        app.S["model"] = cls.initial

    def request(self, path, body=None):
        url = f"http://127.0.0.1:{self.server.server_port}{path}"
        request = Request(url, data=None if body is None else json.dumps(body).encode())
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def test_survey_reset_and_step(self):
        options = {"profile": "vhlss_2024", "version": 3, "seed": 17, "term_months": 12}
        state = self.request("/api/reset", options)
        self.assertEqual(state["config"], options)
        self.assertEqual(state["metrics"]["month"], 0)
        self.assertEqual(len(state["agents"]), 500)
        self.assertEqual(app.S["model"].p.discretionary_spend, 0)
        state = self.request("/api/step", {"n": 1})
        self.assertEqual(state["metrics"]["month"], 1)
        for value in state["invariants"].values():
            self.assertAlmostEqual(value, 0, places=6)

    def test_legacy_reset_and_reject_invalid_inputs(self):
        state = self.request("/api/reset", {"profile": "legacy", "term_months": 6})
        self.assertEqual(state["config"]["profile"], "legacy")
        self.assertEqual(state["config"]["term_months"], 6)
        self.assertEqual(app.S["model"].p.discretionary_spend, .35)
        for path, body in [("/api/reset", {"term_months": 7}), ("/api/step", {"n": 0})]:
            with self.assertRaises(HTTPError) as error:
                self.request(path, body)
            self.assertEqual(error.exception.code, 400)
            error.exception.close()
        self.assertEqual(self.request("/api/state")["config"], state["config"])

    def test_research_tables(self):
        data = self.request("/api/results")
        self.assertEqual(len(data["main"]), 6)
        terms = {(r["term_months"], r["version"]): r["funded_borrowers"] for r in data["terms"]}
        self.assertEqual(len(terms), 4)
        self.assertAlmostEqual(float(terms["12", "2"]), 315.75)
        self.assertAlmostEqual(float(terms["12", "3"]), 313.15)


if __name__ == "__main__":
    unittest.main()
