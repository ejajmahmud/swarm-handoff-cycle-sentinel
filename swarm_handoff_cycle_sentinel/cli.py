"""CLI entrypoint for swarm-handoff-cycle-sentinel."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import SentinelError, SentinelPolicy, events_from_dicts, inspect_swarm_topology, waits_from_dicts


def _demo_cases() -> List[Dict[str, Any]]:
    clean = {
        "handoffs": [
            {"source_agent": "coordinator", "target_agent": "researcher", "task_id": "t1", "timestamp_ms": 1000},
            {"source_agent": "researcher", "target_agent": "coder", "task_id": "t1", "timestamp_ms": 2200},
            {"source_agent": "coder", "target_agent": "verifier", "task_id": "t1", "timestamp_ms": 3800},
        ],
        "waits": [],
    }
    stalled = {
        "handoffs": [
            {"source_agent": "planner", "target_agent": "coder", "task_id": "t2", "timestamp_ms": 1000},
            {"source_agent": "coder", "target_agent": "reviewer", "task_id": "t2", "timestamp_ms": 1200},
            {"source_agent": "reviewer", "target_agent": "planner", "task_id": "t2", "timestamp_ms": 1400},
            {"source_agent": "qa", "target_agent": "coder", "task_id": "t3", "timestamp_ms": 2000},
            {"source_agent": "coder", "target_agent": "qa", "task_id": "t3", "timestamp_ms": 2100},
            {"source_agent": "qa", "target_agent": "coder", "task_id": "t3", "timestamp_ms": 2200},
        ],
        "waits": [
            {"waiter": "coder", "holder": "reviewer", "resource_id": "repo-lock"},
            {"waiter": "reviewer", "holder": "coder", "resource_id": "test-lock"},
        ],
    }
    return [{"label": "healthy_dag", **clean}, {"label": "cyclic_deadlocked_swarm", **stalled}]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="swarm-handoff-cycle-sentinel", description="Detect swarm delegation cycles, deadlocks, and hop storms.")
    parser.add_argument("--demo", action="store_true", help="Run built-in healthy vs cyclic swarm scenarios")
    parser.add_argument("--input", type=str, help="Path to JSON {handoffs: [...], waits?: [...]}")
    parser.add_argument("--max-hops", type=int, default=8, help="Max allowed handoffs per task")
    args = parser.parse_args(argv)

    try:
        policy = SentinelPolicy(max_hops_per_task=args.max_hops)
    except SentinelError as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    if args.demo:
        results = []
        for case in _demo_cases():
            rep = inspect_swarm_topology(
                events_from_dicts(case["handoffs"]),
                waits=waits_from_dicts(case["waits"]),
                policy=policy,
            )
            results.append({"case": case["label"], "report": rep.to_dict()})
        print(json.dumps({"demo": True, "results": results}, indent=2))
        return 0

    if not args.input:
        parser.error("Provide --input <file.json> or --demo")

    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        rep = inspect_swarm_topology(
            events_from_dicts(data.get("handoffs", [])),
            waits=waits_from_dicts(data.get("waits", [])),
            policy=policy,
        )
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError, SentinelError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(rep.to_dict(), indent=2))
    return 0 if rep.healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
