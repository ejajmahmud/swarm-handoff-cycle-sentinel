"""Swarm Handoff Cycle Sentinel: detects delegation cycles, wait deadlocks, ping-pongs, and hop storms."""
from .core import (
    HandoffEvent,
    PingPongPair,
    SentinelError,
    SentinelPolicy,
    SwarmHealthReport,
    WaitEdge,
    events_from_dicts,
    inspect_swarm_topology,
    waits_from_dicts,
)

__version__ = "0.1.0"
__all__ = [
    "HandoffEvent",
    "PingPongPair",
    "SentinelError",
    "SentinelPolicy",
    "SwarmHealthReport",
    "WaitEdge",
    "events_from_dicts",
    "inspect_swarm_topology",
    "waits_from_dicts",
]
