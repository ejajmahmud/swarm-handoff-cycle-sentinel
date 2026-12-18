"""Unit tests for swarm-handoff-cycle-sentinel."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from swarm_handoff_cycle_sentinel import (
    HandoffEvent,
    SentinelError,
    SentinelPolicy,
    WaitEdge,
    inspect_swarm_topology,
)
from swarm_handoff_cycle_sentinel.cli import main as cli_main


class TestSwarmHandoffCycleSentinel(unittest.TestCase):
    def test_acyclic_dag_is_healthy(self) -> None:
        evs = [
            HandoffEvent("lead", "dev", "t1", 100),
            HandoffEvent("dev", "qa", "t1", 200),
        ]
        rep = inspect_swarm_topology(evs)
        self.assertTrue(rep.healthy)
        self.assertEqual(rep.risk_score, 0)
        self.assertEqual(rep.delegation_cycles, ())

    def test_detects_three_agent_delegation_cycle(self) -> None:
        evs = [
            HandoffEvent("a", "b", "t1", 10),
            HandoffEvent("b", "c", "t1", 20),
            HandoffEvent("c", "a", "t1", 30),
        ]
        rep = inspect_swarm_topology(evs)
        self.assertFalse(rep.healthy)
        self.assertEqual(rep.delegation_cycles, (("a", "b", "c", "a"),))
        self.assertEqual(rep.quarantined_agents, ("a", "b", "c"))

    def test_detects_ping_pong_and_hop_storm(self) -> None:
        evs = [
            HandoffEvent("alpha", "beta", "t2", 1000),
            HandoffEvent("beta", "alpha", "t2", 1100),
            HandoffEvent("alpha", "beta", "t2", 1200),
            HandoffEvent("beta", "alpha", "t2", 1300),
        ]
        rep = inspect_swarm_topology(evs, policy=SentinelPolicy(max_hops_per_task=3, max_ping_pong_bounces=2))
        self.assertFalse(rep.healthy)
        self.assertEqual(len(rep.ping_pong_pairs), 1)
        self.assertEqual(rep.hop_storm_tasks, ("t2",))

    def test_detects_mutually_blocked_wait_deadlock(self) -> None:
        waits = [
            WaitEdge("worker_1", "worker_2", "db"),
            WaitEdge("worker_2", "worker_1", "cache"),
        ]
        rep = inspect_swarm_topology([], waits=waits)
        self.assertFalse(rep.healthy)
        self.assertEqual(rep.deadlock_cycles, (("worker_1", "worker_2", "worker_1"),))

    def test_invalid_policy_raises(self) -> None:
        with self.assertRaises(SentinelError):
            SentinelPolicy(max_hops_per_task=0)

    def test_cli_demo_and_input_file(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["results"][0]["report"]["healthy"])
        self.assertFalse(parsed["results"][1]["report"]["healthy"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "swarm.json"
            p.write_text(
                json.dumps({
                    "handoffs": [{"source_agent": "a", "target_agent": "b", "task_id": "t1", "timestamp_ms": 1}],
                    "waits": [],
                }),
                encoding="utf-8",
            )
            out = io.StringIO()
            with redirect_stdout(out):
                rc2 = cli_main(["--input", str(p)])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(out.getvalue())["healthy"])
