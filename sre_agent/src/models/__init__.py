"""Data models for SRE Agent results."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class QueryResult:
    """Holds the result of a Cypher query execution."""

    query_name: str
    description: str
    records: list[dict] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def count(self) -> int:
        return len(self.records)

    @property
    def is_empty(self) -> bool:
        return len(self.records) == 0

    @property
    def has_error(self) -> bool:
        return self.error is not None


@dataclass
class GraphStats:
    """Summary statistics for the loaded graph."""

    total_nodes: int = 0
    total_relationships: int = 0
    node_labels: dict[str, int] = field(default_factory=dict)
    relationship_types: dict[str, int] = field(default_factory=dict)


# ---------- Observability Pipeline Models ----------


@dataclass
class Event:
    """A structured event from the observability pipeline."""

    component: str
    timestamp: str
    event_id: str
    event_type: str  # alarm, anomaly, deployment, change
    sub_type: str
    severity: str  # critical, warning, info
    source: str  # cloudwatch, deployment, config, manual
    title: str
    description: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class EventCreate:
    """Input model for creating a new event."""

    component: str
    event_type: str
    title: str
    severity: str = "info"
    sub_type: str = ""
    description: str = ""
    source: str = "manual"
    metadata: dict = field(default_factory=dict)


@dataclass
class RootCauseResult:
    """Summary of a root cause analysis trace."""

    symptom_component: str
    symptom_description: str
    time_window_hours: int
    has_probable_cause: bool
    probable_causes: list[dict] = field(default_factory=list)
    correlated_events: list[dict] = field(default_factory=list)
    dependency_chain: list[str] = field(default_factory=list)


@dataclass
class ImpactResult:
    """Summary of impact analysis for a component change."""

    source_component: str
    downstream_count: int
    impacted_components: list[dict] = field(default_factory=list)
    components_with_alarms: list[dict] = field(default_factory=list)
