"""
Data models for Module M5 (RT Evidence).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TraceEvent:
    """Single kernel or user trace event parsed from a QNX trace stream.

    QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
    """

    timestamp_ns: int
    cpu: int = 0
    event_class: str = ""
    event_type: str = ""
    pid: int = 0
    tid: int = 0
    name: str = ""
    priority: int = 0
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TaskProfile:
    """Aggregated real-time execution profile for a single thread/task.

    QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
    """

    tid: int
    name: str
    priority: int
    period_us: float
    wcet_us: float
    jitter_us: float
    utilization: float
    misses: int = 0
    deadline_us: Optional[float] = None
    mean_exec_us: float = 0.0
    min_exec_us: float = 0.0
    p50_us: float = 0.0
    p95_us: float = 0.0
    p99_us: float = 0.0
    sample_count: int = 0
    latencies_us: List[float] = field(default_factory=list)

    def effective_deadline_us(self) -> float:
        """Return explicit deadline_us if set, otherwise implicit deadline == period_us."""
        if self.deadline_us is not None and self.deadline_us > 0:
            return float(self.deadline_us)
        return float(self.period_us)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TraceSummary:
    """High-level summary of an ingested trace and derived task profiles.

    QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
    """

    total_events: int
    duration_us: float
    start_ns: int
    end_ns: int
    cpus: List[int] = field(default_factory=list)
    tasks: List[TaskProfile] = field(default_factory=list)
    timing_grade: str = "C"
    timing_caveat: Optional[str] = None
    event_counts: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
