import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from mcp_simulator.store import Store
from mcp_simulator.demo import run_demo


class SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "state.sqlite3"
        self.env = patch.dict(os.environ, SOWADS_SIM_DB=str(self.path), SOWADS_SIM_CLIENT="demo-sowads")
        self.env.start()
        self.store = Store()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_plan_and_dependencies_gate_execution(self):
        with self.assertRaisesRegex(ValueError, "Aprove"):
            self.store.claim("blog-01:research", "worker")
        with self.assertRaisesRegex(ValueError, "mudou"):
            self.store.approve_plan(9)
        self.store.approve_plan(1)
        with self.assertRaisesRegex(ValueError, "dependência"):
            self.store.claim("blog-01:write", "worker")

    def test_scope_and_token_are_enforced(self):
        self.store.approve_plan(1)
        claim = self.store.claim("blog-01:research", "worker")
        token = claim["task"]["claim_token"]
        with self.assertRaisesRegex(ValueError, "Reserva inválida"):
            self.store.complete("blog-01:research", "wrong", "test")
        other = Store(client_id="demo-aurora")
        with self.assertRaises(ValueError):
            other.complete("blog-01:research", token, "test")
        self.assertEqual(other.snapshot()["plan"]["state"], "pending_approval")
        self.assertNotIn("claim_token", self.store.snapshot()["tasks"][0])
        with self.assertRaises(ValueError):
            Store(client_id="unknown-client")

    def test_reservation_is_atomic(self):
        self.store.approve_plan(1)
        def attempt(n):
            try:
                self.store.claim("blog-01:research", f"worker-{n}")
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, [1, 2])), 1)

    def test_handoff_and_safe_retry(self):
        self.store.approve_plan(1)
        claim = self.store.claim("blog-01:research", "worker")
        token = claim["task"]["claim_token"]
        self.store.complete("blog-01:research", token, "research facts")
        self.assertTrue(self.store.complete("blog-01:research", token, "research facts")["replayed"])
        with self.assertRaises(ValueError):
            self.store.complete("blog-01:research", token, "different")
        next_task = self.store.claim("blog-01:write", "writer")
        self.assertEqual(next_task["handoff"][0]["result"]["content"], "research facts")

    def test_real_mcp_roundtrip_review_and_revision(self):
        self.store.approve_plan(1)
        first = asyncio.run(run_demo())
        self.assertEqual(first["deliverables"], 4)
        self.assertGreater(first["calls"], 20)
        state = self.store.snapshot()
        self.assertTrue(all(d["state"] == "pending_approval" for d in state["deliverables"]))
        self.assertEqual(state["limits"]["publication"], "disabled")
        self.store.review("blog-01", 1, "approved")
        self.store.review("blog-02", 1, "changes_requested", "Inclua uma conclusão.")
        with self.assertRaises(ValueError):
            self.store.review("blog-02", 1, "approved")
        asyncio.run(run_demo())
        result = next(d for d in self.store.snapshot()["deliverables"] if d["id"] == "blog-02")
        self.assertEqual(result["version"], 2)
        self.assertEqual(result["state"], "pending_approval")
        self.assertIn("Inclua uma conclusão.", result["content"])
        with self.assertRaises(ValueError):
            self.store.review("blog-02", 1, "approved")
        self.store.review("blog-02", 2, "approved")
        asyncio.run(run_demo())
        self.assertEqual(len(self.store.snapshot()["deliverables"]), 4)
        self.assertEqual(Store(client_id="demo-aurora").snapshot()["deliverables"], [])


if __name__ == "__main__":
    unittest.main()
