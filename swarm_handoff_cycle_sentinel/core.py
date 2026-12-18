"""Core graph-based cycle, deadlock, ping-pong, and hop-storm detector for multi-agent swarms."""
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


class SentinelError(ValueError):
    """Raised when swarm handoff or wait-graph input is malformed."""


@dataclass(frozen=True)
class SentinelPolicy:
    """Thresholds controlling swarm cycle, ping-pong, and hop-storm detection."""

    max_hops_per_task: int = 8
    max_ping_pong_bounces: int = 2
    burst_window_ms: int = 5000
    max_handoffs_in_window: int = 6

    def __post_init__(self) -> None:
        if self.max_hops_per_task < 1 or self.max_ping_pong_bounces < 1:
            raise SentinelError("hop and ping-pong limits must be >= 1")


@dataclass(frozen=True)
class HandoffEvent:
    """Directed task handoff from source_agent to target_agent."""

    source_agent: str
    target_agent: str
    task_id: str
    timestamp_ms: int = 0
    reason: str = ""


@dataclass(frozen=True)
class WaitEdge:
    """Directed wait-for edge indicating waiter is blocked on holder."""

    waiter: str
    holder: str
    resource_id: str = ""


@dataclass(frozen=True)
class PingPongPair:
    """Detected back-and-forth A<->B handoff oscillation on a task."""

    task_id: str
    agent_a: str
    agent_b: str
    bounce_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "agent_a": self.agent_a,
            "agent_b": self.agent_b,
            "bounce_count": self.bounce_count,
        }


@dataclass(frozen=True)
class SwarmHealthReport:
    """Diagnostic topology report for swarm handoffs and wait graphs."""

    healthy: bool
    risk_score: int
    total_handoffs: int
    task_count: int
    delegation_cycles: Tuple[Tuple[str, ...], ...]
    deadlock_cycles: Tuple[Tuple[str, ...], ...]
    ping_pong_pairs: Tuple[PingPongPair, ...]
    hop_storm_tasks: Tuple[str, ...]
    burst_storm_tasks: Tuple[str, ...]
    quarantined_agents: Tuple[str, ...]
    recommendations: Tuple[str, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "healthy": self.healthy,
            "risk_score": self.risk_score,
            "total_handoffs": self.total_handoffs,
            "task_count": self.task_count,
            "delegation_cycles": [list(c) for c in self.delegation_cycles],
            "deadlock_cycles": [list(c) for c in self.deadlock_cycles],
            "ping_pong_pairs": [p.to_dict() for p in self.ping_pong_pairs],
            "hop_storm_tasks": list(self.hop_storm_tasks),
            "burst_storm_tasks": list(self.burst_storm_tasks),
            "quarantined_agents": list(self.quarantined_agents),
            "recommendations": list(self.recommendations),
        }


def events_from_dicts(raw: Sequence[Dict[str, Any]]) -> List[HandoffEvent]:
    """Convert raw dict records into HandoffEvent objects."""
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise SentinelError("handoffs must be a sequence")
    out: List[HandoffEvent] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise SentinelError(f"handoff at index {idx} must be a dict")
        src = str(item.get("source_agent", "")).strip()
        dst = str(item.get("target_agent", "")).strip()
        tid = str(item.get("task_id", "")).strip()
        if not src or not dst or not tid:
            raise SentinelError(f"handoff at index {idx} missing source_agent/target_agent/task_id")
        out.append(
            HandoffEvent(
                source_agent=src,
                target_agent=dst,
                task_id=tid,
                timestamp_ms=int(item.get("timestamp_ms", 0)),
                reason=str(item.get("reason", "")),
            )
        )
    return out


def waits_from_dicts(raw: Sequence[Dict[str, Any]]) -> List[WaitEdge]:
    """Convert raw dict records into WaitEdge objects."""
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise SentinelError("waits must be a sequence")
    out: List[WaitEdge] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise SentinelError(f"wait edge at index {idx} must be a dict")
        w = str(item.get("waiter", "")).strip()
        h = str(item.get("holder", "")).strip()
        if not w or not h:
            raise SentinelError(f"wait edge at index {idx} missing waiter/holder")
        out.append(WaitEdge(waiter=w, holder=h, resource_id=str(item.get("resource_id", ""))))
    return out


def _canonical_cycle(nodes: Sequence[str]) -> Tuple[str, ...]:
    core = list(nodes)
    if len(core) > 1 and core[0] == core[-1]:
        core = core[:-1]
    if not core:
        return ()
    min_idx = min(range(len(core)), key=lambda i: core[i])
    rotated = core[min_idx:] + core[:min_idx]
    return tuple(rotated + [rotated[0]])


def _find_directed_cycles(edges: Sequence[Tuple[str, str]]) -> Tuple[Tuple[str, ...], ...]:
    adj: Dict[str, List[str]] = {}
    nodes: Set[str] = set()
    for u, v in edges:
        nodes.add(u)
        nodes.add(v)
        adj.setdefault(u, [])
        if v not in adj[u]:
            adj[u].append(v)
    for k in adj:
        adj[k].sort()

    state: Dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    stack: List[str] = []
    found: Set[Tuple[str, ...]] = set()

    def dfs(u: str) -> None:
        state[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            st = state.get(v, 0)
            if st == 1:
                idx = stack.index(v)
                cyc = _canonical_cycle(stack[idx:])
                if cyc:
                    found.add(cyc)
            elif st == 0:
                dfs(v)
        stack.pop()
        state[u] = 2

    for node in sorted(nodes):
        if state.get(node, 0) == 0:
            dfs(node)
    return tuple(sorted(found))


def inspect_swarm_topology(
    handoffs: Sequence[HandoffEvent],
    waits: Sequence[WaitEdge] = (),
    policy: Optional[SentinelPolicy] = None,
) -> SwarmHealthReport:
    """Analyze swarm handoff logs and wait graphs for cycles, deadlocks, ping-pongs, and storms."""
    cfg = policy or SentinelPolicy()
    by_task: Dict[str, List[HandoffEvent]] = {}
    for ev in handoffs:
        by_task.setdefault(ev.task_id, []).append(ev)

    delegation_cycles_set: Set[Tuple[str, ...]] = set()
    ping_pongs: List[PingPongPair] = []
    hop_storms: List[str] = []
    burst_storms: List[str] = []
    quarantine: Set[str] = set()

    for tid in sorted(by_task):
        evs = sorted(by_task[tid], key=lambda e: e.timestamp_ms)
        edges = [(e.source_agent, e.target_agent) for e in evs]
        for cyc in _find_directed_cycles(edges):
            delegation_cycles_set.add(cyc)
            quarantine.update(cyc[:-1])

        # Ping-pong detection per unordered pair
        pair_counts: Dict[Tuple[str, str], int] = {}
        for i in range(len(evs) - 1):
            a, b = evs[i], evs[i + 1]
            if a.source_agent == b.target_agent and a.target_agent == b.source_agent and a.source_agent != a.target_agent:
                key = tuple(sorted((a.source_agent, a.target_agent)))  # type: ignore[assignment]
                pair_counts[key] = pair_counts.get(key, 0) + 1
        for (ag_a, ag_b), bounces in sorted(pair_counts.items()):
            if bounces >= cfg.max_ping_pong_bounces:
                ping_pongs.append(PingPongPair(task_id=tid, agent_a=ag_a, agent_b=ag_b, bounce_count=bounces))
                quarantine.add(ag_a)
                quarantine.add(ag_b)

        # Hop-count storm
        if len(evs) > cfg.max_hops_per_task:
            hop_storms.append(tid)
            quarantine.add(evs[-1].source_agent)

        # Rapid burst window check (only when meaningful timestamps > 0 exist)
        ts_list = [e.timestamp_ms for e in evs if e.timestamp_ms > 0]
        if len(ts_list) >= cfg.max_handoffs_in_window:
            lo = 0
            for hi in range(len(ts_list)):
                while ts_list[hi] - ts_list[lo] > cfg.burst_window_ms:
                    lo += 1
                if hi - lo + 1 >= cfg.max_handoffs_in_window:
                    burst_storms.append(tid)
                    break

    wait_edges = [(w.waiter, w.holder) for w in waits]
    deadlocks = _find_directed_cycles(wait_edges)
    for cyc in deadlocks:
        quarantine.update(cyc[:-1])

    delegation_cycles = tuple(sorted(delegation_cycles_set))
    risk = min(
        100,
        len(delegation_cycles) * 35
        + len(deadlocks) * 40
        + len(ping_pongs) * 25
        + len(hop_storms) * 20
        + len(burst_storms) * 15,
    )

    recs: List[str] = []
    if delegation_cycles:
        recs.append("Break delegation cycles by routing back to coordinator instead of peer loop.")
    if deadlocks:
        recs.append("Abort lowest-priority waiter in deadlock cycle to release held locks.")
    if ping_pongs:
        recs.append("Insert arbiter review gate between oscillating agent pairs.")
    if hop_storms or burst_storms:
        recs.append("Cap per-task hop TTL and apply exponential backoff between handoffs.")

    healthy = not (delegation_cycles or deadlocks or ping_pongs or hop_storms or burst_storms)
    return SwarmHealthReport(
        healthy=healthy,
        risk_score=risk,
        total_handoffs=len(handoffs),
        task_count=len(by_task),
        delegation_cycles=delegation_cycles,
        deadlock_cycles=deadlocks,
        ping_pong_pairs=tuple(ping_pongs),
        hop_storm_tasks=tuple(sorted(hop_storms)),
        burst_storm_tasks=tuple(sorted(burst_storms)),
        quarantined_agents=tuple(sorted(quarantine)),
        recommendations=tuple(recs),
    )
