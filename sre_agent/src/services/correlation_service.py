"""Correlation service — joins Neo4j graph topology with DynamoDB event data
to enable intelligent root cause analysis.

Core idea: when a symptom (e.g. 500 errors in API) is detected, traverse the
architecture graph to find upstream dependencies, then check if any of those
dependencies had recent events (deployments, config changes, other alarms)
that could be the root cause.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from ..graph import Neo4jConnection
from .events_service import EventsService


@dataclass
class CorrelatedEvent:
    """An event enriched with dependency context."""

    event: dict
    component: str
    relationship_to_symptom: str  # "self", "upstream-1", "upstream-2", "downstream-1"
    dependency_path: list[str] = field(default_factory=list)
    relevance_score: float = 0.0  # 0-1 based on proximity + timing


@dataclass
class RootCauseTrace:
    """Result of root cause analysis from symptom → cause."""

    symptom_component: str
    symptom_description: str
    time_window_hours: float
    correlated_events: list[CorrelatedEvent] = field(default_factory=list)
    probable_causes: list[CorrelatedEvent] = field(default_factory=list)
    dependency_chain: list[str] = field(default_factory=list)

    @property
    def has_probable_cause(self) -> bool:
        return len(self.probable_causes) > 0


class CorrelationService:
    """Joins graph topology with event data for dependency-aware root cause analysis."""

    def __init__(
        self,
        neo4j_conn: Neo4jConnection,
        events_service: EventsService,
    ):
        self.graph = neo4j_conn
        self.events = events_service

    def trace_root_cause(
        self,
        symptom_component: str,
        time_window_hours: float = 24,
        max_depth: int = 3,
    ) -> RootCauseTrace:
        """Trace from a symptom component to probable root causes.

        1. Find all upstream dependencies (things the symptom depends on)
        2. Get recent events on those dependencies
        3. Score events by relevance (proximity × recency)
        4. Return ranked probable causes
        """
        trace = RootCauseTrace(
            symptom_component=symptom_component,
            symptom_description=f"Investigating issues in {symptom_component}",
            time_window_hours=time_window_hours,
        )

        # Step 1: Get upstream dependency chain from graph
        upstream_deps = self._get_upstream_dependencies(
            symptom_component, max_depth
        )

        # Step 2: Collect events for symptom component and all upstream deps
        all_correlated: list[CorrelatedEvent] = []

        # Events on the symptom component itself
        self_events = self.events.get_component_events(
            symptom_component, hours=time_window_hours
        )
        for event in self_events:
            all_correlated.append(
                CorrelatedEvent(
                    event=event,
                    component=symptom_component,
                    relationship_to_symptom="self",
                    dependency_path=[symptom_component],
                    relevance_score=0.5,  # self-events are baseline
                )
            )

        # Events on upstream dependencies
        for dep in upstream_deps:
            comp_name = dep["name"]
            depth = dep["depth"]
            path = dep["path"]

            dep_events = self.events.get_component_events(
                comp_name, hours=time_window_hours
            )

            for event in dep_events:
                # Score: upstream changes that caused downstream symptoms
                # Deployments/changes on immediate upstream = highest relevance
                relevance = self._calculate_relevance(
                    event, depth, max_depth, trace.time_window_hours
                )

                all_correlated.append(
                    CorrelatedEvent(
                        event=event,
                        component=comp_name,
                        relationship_to_symptom=f"upstream-{depth}",
                        dependency_path=path,
                        relevance_score=relevance,
                    )
                )

        # Step 3: Sort by relevance and identify probable causes
        all_correlated.sort(key=lambda c: c.relevance_score, reverse=True)
        trace.correlated_events = all_correlated

        # Probable causes: high-relevance events that are changes/deployments
        trace.probable_causes = [
            c for c in all_correlated
            if c.relevance_score >= 0.6
            and c.event.get("eventType") in ("deployment", "change", "alarm", "anomaly")
            and c.relationship_to_symptom != "self"
        ]

        # Build the dependency chain
        trace.dependency_chain = [symptom_component] + [
            d["name"] for d in upstream_deps
        ]

        return trace

    def get_impact_analysis(
        self,
        component: str,
        max_depth: int = 3,
    ) -> dict:
        """Analyze the downstream impact of changes to a component.

        Given a component that changed, find all downstream components
        that could be affected and check for current active alarms on them.
        """
        # Get downstream dependencies (things that depend on this component)
        downstream = self._get_downstream_dependencies(component, max_depth)

        # Check for active alarms on downstream components
        impacted = []
        for dep in downstream:
            comp_name = dep["name"]
            recent_events = self.events.get_component_events(comp_name, hours=6)
            alarm_events = [
                e for e in recent_events
                if e.get("eventType") in ("alarm", "anomaly")
                and e.get("metadata", {}).get("currentState") == "ALARM"
            ]

            impacted.append({
                "component": comp_name,
                "depth": dep["depth"],
                "path": dep["path"],
                "has_active_alarm": len(alarm_events) > 0,
                "active_alarms": alarm_events,
                "recent_event_count": len(recent_events),
            })

        return {
            "source_component": component,
            "downstream_count": len(downstream),
            "impacted_components": impacted,
            "components_with_alarms": [
                c for c in impacted if c["has_active_alarm"]
            ],
        }

    def get_enriched_graph(self, hours: int = 6) -> dict:
        """Get the full architecture graph enriched with event status.

        Overlays event data onto graph nodes so the UI can display
        health status visually (green/yellow/red per node).
        """
        # Get base graph
        nodes = self.graph.run_query(
            """
            MATCH (n)
            WHERE NOT n:Workflow
            RETURN id(n) AS id, labels(n)[0] AS label, properties(n) AS props
            """
        )

        edges = self.graph.run_query(
            """
            MATCH (s)-[r]->(t)
            WHERE NOT s:Workflow AND NOT t:Workflow
            RETURN id(s) AS source, id(t) AS target,
                   type(r) AS type, properties(r) AS props
            """
        )

        # Enrich nodes with event data
        enriched_nodes = []
        for node in nodes:
            name = node.get("props", {}).get("name", "")
            recent_events = []
            status = "healthy"

            if name:
                try:
                    recent_events = self.events.get_component_events(
                        name, hours=hours
                    )
                    # Determine health status
                    for event in recent_events:
                        sev = event.get("severity", "info")
                        state = event.get("metadata", {}).get("currentState", "")
                        if sev == "critical" and state != "OK":
                            status = "critical"
                            break
                        elif sev == "warning" and state != "OK":
                            if status != "critical":
                                status = "warning"
                except Exception:
                    pass  # DynamoDB not configured — degrade gracefully

            enriched_nodes.append({
                **node,
                "status": status,
                "event_count": len(recent_events),
                "latest_event": recent_events[0] if recent_events else None,
            })

        return {"nodes": enriched_nodes, "edges": edges}

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_upstream_dependencies(
        self, component: str, max_depth: int
    ) -> list[dict]:
        """Get upstream dependencies from Neo4j graph (things this component depends on)."""
        # Neo4j doesn't support parameterized variable-length paths,
        # so we interpolate max_depth directly (safe — it's a validated int)
        depth = int(max_depth)
        result = self.graph.run_query(
            f"""
            MATCH path = (n {{name: $name}})-[*1..{depth}]->(upstream)
            WHERE NOT upstream:Workflow AND upstream.name <> $name
            WITH upstream, length(path) AS depth,
                 [node IN nodes(path) | node.name] AS pathNames
            RETURN DISTINCT upstream.name AS name, min(depth) AS depth,
                   collect(pathNames)[0] AS path
            ORDER BY depth
            """,
            {"name": component},
        )
        return result

    def _get_downstream_dependencies(
        self, component: str, max_depth: int
    ) -> list[dict]:
        """Get downstream dependencies (things that depend on this component)."""
        depth = int(max_depth)
        result = self.graph.run_query(
            f"""
            MATCH path = (downstream)-[*1..{depth}]->(n {{name: $name}})
            WHERE NOT downstream:Workflow AND downstream.name <> $name
            WITH downstream, length(path) AS depth,
                 [node IN nodes(path) | node.name] AS pathNames
            RETURN DISTINCT downstream.name AS name, min(depth) AS depth,
                   collect(pathNames)[0] AS path
            ORDER BY depth
            """,
            {"name": component},
        )
        return result

    def _calculate_relevance(
        self, event: dict, depth: int, max_depth: int, time_window_hours: float
    ) -> float:
        """Calculate relevance score for a correlated event.

        Scoring factors:
        - Proximity: closer upstream = higher score (graph hops)
        - Recency: events closer to now score higher within the time window
        - Event type: deployments/changes are inherently causal (boosted)
        - Severity: critical > warning > info (but causal events get a floor)

        Deployments and changes are the most likely root causes — an upstream
        deployment with 'info' severity is more relevant than a downstream
        alarm with 'critical' severity.
        """
        # Base score from proximity (inverse of depth)
        proximity = 1.0 - ((depth - 1) / max_depth) * 0.5  # 1.0 → 0.5

        # Recency: linear decay from 1.0 (now) to 0.1 (edge of window).
        # Timestamps are stored as "{iso_datetime}#{event_id}"; strip the suffix.
        recency = 0.5  # default if timestamp is missing/unparseable
        raw_ts = event.get("timestamp", "")
        if raw_ts:
            ts_str = raw_ts.split("#")[0]
            try:
                event_dt = datetime.fromisoformat(ts_str)
                if event_dt.tzinfo is None:
                    event_dt = event_dt.replace(tzinfo=timezone.utc)
                now = datetime.now(timezone.utc)
                age_hours = (now - event_dt).total_seconds() / 3600
                age_hours = max(0.0, age_hours)  # guard against clock skew
                recency = max(0.1, 1.0 - (age_hours / time_window_hours) * 0.9)
            except (ValueError, TypeError):
                pass

        # Event type multiplier
        event_type = event.get("eventType", "")
        type_multipliers = {
            "deployment": 1.0,
            "change": 0.95,
            "anomaly": 0.85,
            "alarm": 0.8,
        }
        type_mult = type_multipliers.get(event_type, 0.5)

        # Severity multiplier
        severity = event.get("severity", "info")
        sev_multipliers = {
            "critical": 1.0,
            "warning": 0.8,
            "info": 0.5,
        }
        sev_mult = sev_multipliers.get(severity, 0.5)

        score = proximity * recency * type_mult * sev_mult

        # Causal events (deployments, changes) get a relevance floor — they
        # are inherently root-cause candidates even at 'info' severity.
        if event_type in ("deployment", "change"):
            score = max(score, proximity * recency * 0.85)

        return round(score, 3)
