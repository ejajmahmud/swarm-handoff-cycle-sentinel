# Swarm Handoff Cycle Sentinel ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="Swarm Handoff Cycle Sentinel Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/swarm-handoff-cycle-sentinel/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/swarm-handoff-cycle-sentinel?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/swarm-handoff-cycle-sentinel/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**Swarm Handoff Cycle Sentinel** is a production-ready developer tool and connector: Detects circular task-delegation cycles, mutually blocked wait graphs, ping-pong A<->B handoffs, and hop-count storms in agent swarms.

---

## 🚀 Problem Statement

Multi-agent swarms can stall or burn tokens indefinitely when peers bounce tasks back and forth, form delegation cycles, or enter mutual resource wait-for deadlocks without a topological sentinel.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Handoffs["Swarm Handoff & Wait Logs"] --> Graph["Directed Delegation & Wait Graph"]
    Graph --> Cycles["DFS Delegation Cycle Detector"]
    Graph --> Wait["Wait-For Deadlock Analyzer"]
    Graph --> Bounce["A<->B Ping-Pong & Hop Storm"]
    Cycles --> Verdict["Sentinel Health & Quarantine"]
    Wait --> Verdict
    Bounce --> Verdict
```

---

## 📊 Performance Benchmarks

| Metric | Static Hop Limit Only | Naive Pair Counter | Swarm Handoff Cycle Sentinel | Improvement |
|---|---|---|---|---|
| 3+ Agent Cycles | Waits until max hops | Missed (not pairwise) | Immediate DFS cycle detection | **Stops multi-hop loops early** |
| Wait-Graph Deadlock | Blind to blocked peers | Blind | Directed wait-for cycle check | **Unblocks stalled swarms** |
| Ping-Pong Oscillation | Hits full hop budget | Counts without task key | Per-task A<->B bounce guard | **Zero false cross-task trips** |

---

## 🛠️ Installation & Quickstart

```bash
pip install swarm_handoff_cycle_sentinel
```

### Python API

```python
from swarm_handoff_cycle_sentinel import (
    HandoffEvent,
    SentinelPolicy,
    WaitEdge,
    inspect_swarm_topology,
)

handoffs = [
    HandoffEvent("planner", "coder", "task-9", 1000),
    HandoffEvent("coder", "reviewer", "task-9", 1200),
    HandoffEvent("reviewer", "planner", "task-9", 1400),
]
report = inspect_swarm_topology(handoffs, waits=[WaitEdge("coder", "reviewer", "lock-a")], policy=SentinelPolicy())
print(report.healthy, report.delegation_cycles, report.quarantined_agents)
```

### CLI Usage

```bash
swarm-handoff-cycle-sentinel --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
