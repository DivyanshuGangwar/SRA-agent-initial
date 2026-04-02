"""FastAPI server for SRE Agent web visualization and observability."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .graph import Neo4jConnection
from .graph.loader import GraphLoader
from .queries.architecture import QUERIES, get_categories
from .queries.engine import QueryEngine
from .services.events_service import EventsService
from .services.correlation_service import CorrelationService

load_dotenv()

app = FastAPI(title="SRE Agent", version="0.2.0")

# Serve static files
STATIC_DIR = Path(__file__).parent / "ui" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Lazy connection singletons
_conn: Optional[Neo4jConnection] = None
_events: Optional[EventsService] = None
_correlation: Optional[CorrelationService] = None


def get_conn() -> Neo4jConnection:
    global _conn
    if _conn is None:
        _conn = Neo4jConnection()
        _conn.verify()
    return _conn


def get_events_service() -> EventsService:
    global _events
    if _events is None:
        _events = EventsService()
    return _events


def get_correlation_service() -> CorrelationService:
    global _correlation
    if _correlation is None:
        _correlation = CorrelationService(get_conn(), get_events_service())
    return _correlation


# ==========================================================================
# Architecture Graph API Routes
# ==========================================================================


@app.get("/api/graph/full")
def get_full_graph():
    """Return the complete architecture graph as nodes + edges for visualization."""
    conn = get_conn()
    # Get all nodes
    nodes = conn.run_query(
        """
        MATCH (n)
        RETURN id(n) AS id, labels(n)[0] AS label, properties(n) AS props
        """
    )

    # Get all relationships
    edges = conn.run_query(
        """
        MATCH (s)-[r]->(t)
        RETURN id(s) AS source, id(t) AS target,
               type(r) AS type, properties(r) AS props
        """
    )

    return {"nodes": nodes, "edges": edges}


@app.get("/api/graph/component/{name}")
def get_component_graph(name: str, direction: str = Query(default="both", enum=["upstream", "downstream", "both"])):
    """Get upstream/downstream dependency subgraph for a component."""
    conn = get_conn()

    if direction == "downstream":
        # What this component depends on (outgoing)
        result = conn.run_query(
            """
            MATCH (n {name: $name})
            OPTIONAL MATCH path = (n)-[r*1..3]->(downstream)
            WHERE NOT downstream:Workflow
            WITH n, collect(DISTINCT path) AS paths
            UNWIND paths AS p
            WITH n, nodes(p) AS ns, relationships(p) AS rs
            UNWIND ns AS node
            WITH n, collect(DISTINCT {id: id(node), label: labels(node)[0], props: properties(node)}) AS allNodes,
                 collect(DISTINCT rs) AS allRels
            UNWIND allRels AS relList
            UNWIND relList AS rel
            RETURN allNodes AS nodes,
                   collect(DISTINCT {source: id(startNode(rel)), target: id(endNode(rel)), type: type(rel), props: properties(rel)}) AS edges
            """,
            {"name": name},
        )
    elif direction == "upstream":
        # What depends on this component (incoming)
        result = conn.run_query(
            """
            MATCH (n {name: $name})
            OPTIONAL MATCH path = (upstream)-[r*1..3]->(n)
            WHERE NOT upstream:Workflow
            WITH n, collect(DISTINCT path) AS paths
            UNWIND paths AS p
            WITH n, nodes(p) AS ns, relationships(p) AS rs
            UNWIND ns AS node
            WITH n, collect(DISTINCT {id: id(node), label: labels(node)[0], props: properties(node)}) AS allNodes,
                 collect(DISTINCT rs) AS allRels
            UNWIND allRels AS relList
            UNWIND relList AS rel
            RETURN allNodes AS nodes,
                   collect(DISTINCT {source: id(startNode(rel)), target: id(endNode(rel)), type: type(rel), props: properties(rel)}) AS edges
            """,
            {"name": name},
        )
    else:
        # Both directions
        result = conn.run_query(
            """
            MATCH (center {name: $name})
            OPTIONAL MATCH upPath = (upstream)-[*1..2]->(center)
            WHERE NOT upstream:Workflow
            OPTIONAL MATCH downPath = (center)-[*1..2]->(downstream)
            WHERE NOT downstream:Workflow
            WITH center, collect(DISTINCT upPath) + collect(DISTINCT downPath) AS allPaths
            UNWIND allPaths AS p
            WITH center, nodes(p) AS ns, relationships(p) AS rs
            UNWIND ns AS node
            WITH center, collect(DISTINCT {id: id(node), label: labels(node)[0], props: properties(node)}) AS allNodes,
                 collect(DISTINCT rs) AS allRels
            UNWIND allRels AS relList
            UNWIND relList AS rel
            RETURN allNodes AS nodes,
                   collect(DISTINCT {source: id(startNode(rel)), target: id(endNode(rel)), type: type(rel), props: properties(rel)}) AS edges
            """,
            {"name": name},
        )

    if not result or (not result[0].get("nodes") and not result[0].get("edges")):
        raise HTTPException(status_code=404, detail=f"Component '{name}' not found")

    return result[0]


@app.get("/api/graph/workflow/{name}")
def get_workflow_graph(name: str):
    """Get the subgraph for a specific workflow."""
    conn = get_conn()
    result = conn.run_query(
        """
        MATCH (component)-[r:PART_OF]->(wf:Workflow {name: $name})
        WITH component, r
        ORDER BY r.step
        WITH collect({id: id(component), label: labels(component)[0], props: properties(component), step: r.step, role: r.role}) AS components
        MATCH (c1)-[rel]->(c2)
        WHERE NOT c1:Workflow AND NOT c2:Workflow
        AND id(c1) IN [c IN components | c.id] AND id(c2) IN [c IN components | c.id]
        WITH components,
             collect(DISTINCT {source: id(c1), target: id(c2), type: type(rel), props: properties(rel)}) AS edges
        RETURN components AS nodes, edges
        """,
        {"name": name},
    )

    if not result:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")

    return result[0]


@app.get("/api/components")
def list_components():
    """List all components (node names) for the search/select dropdown."""
    conn = get_conn()
    result = conn.run_query(
        """
        MATCH (n)
        WHERE NOT n:Workflow
        RETURN labels(n)[0] AS type, n.name AS name, n.description AS description
        ORDER BY labels(n)[0], n.name
        """
    )
    return result


@app.get("/api/workflows")
def list_workflows():
    """List all workflows."""
    conn = get_conn()
    result = conn.run_query(
        """
        MATCH (wf:Workflow)
        RETURN wf.name AS name, wf.description AS description
        """
    )
    return result


@app.get("/api/query/{query_name}")
def run_query(query_name: str, name: Optional[str] = Query(default=None)):
    """Run a pre-built query and return results."""
    engine = QueryEngine(get_conn())
    params = {"name": name} if name else None
    result = engine.run(query_name, params)

    if result.has_error:
        raise HTTPException(status_code=400, detail=result.error)

    return {
        "query_name": result.query_name,
        "description": result.description,
        "columns": result.columns,
        "records": result.records,
        "count": result.count,
    }


@app.get("/api/queries")
def list_available_queries():
    """List all available pre-built queries."""
    return [
        {
            "key": key,
            "name": q.name,
            "description": q.description,
            "category": q.category,
            "needs_name": "$name" in q.cypher,
        }
        for key, q in QUERIES.items()
    ]


@app.get("/api/categories")
def list_query_categories():
    """List query categories."""
    return get_categories()


@app.get("/api/stats")
def get_stats():
    """Get graph statistics."""
    conn = get_conn()
    loader = GraphLoader(conn)
    return loader.verify_graph()


# ==========================================================================
# Observability API Routes — Events Pipeline + Root Cause Analysis
# ==========================================================================


@app.get("/api/events/timeline")
def get_events_timeline(
    hours: float = Query(default=24, ge=0.1, le=720),
    severity: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Get event timeline across all components."""
    try:
        svc = get_events_service()
        events = svc.get_timeline(
            hours=hours,
            severity=severity,
            event_type=event_type,
            limit=limit,
        )
        return {"events": events, "count": len(events), "hours": hours}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Events service error: {str(e)}")


@app.get("/api/events/component/{component}")
def get_component_events(
    component: str,
    hours: int = Query(default=72, ge=1, le=720),
    limit: int = Query(default=50, ge=1, le=200),
):
    """Get events for a specific component."""
    try:
        svc = get_events_service()
        events = svc.get_component_events(component, hours=hours, limit=limit)
        return {"component": component, "events": events, "count": len(events)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Events service error: {str(e)}")


@app.post("/api/events/record")
async def record_event(request: Request):
    """Record a new event (deployment, config change, manual annotation)."""
    try:
        body = await request.json()
        svc = get_events_service()

        component = body.get("component")
        event_type = body.get("event_type", body.get("eventType"))
        title = body.get("title")

        if not component or not event_type or not title:
            raise HTTPException(
                status_code=400,
                detail="Missing required fields: component, event_type, title",
            )

        event = svc.record_event(
            component=component,
            event_type=event_type,
            title=title,
            severity=body.get("severity", "info"),
            sub_type=body.get("sub_type", body.get("subType", "")),
            description=body.get("description", ""),
            source=body.get("source", "manual"),
            metadata=body.get("metadata", {}),
        )
        return {"event": event, "status": "recorded"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Events service error: {str(e)}")


@app.get("/api/events/alarms")
def get_active_alarms():
    """Get currently active (non-resolved) alarms."""
    try:
        svc = get_events_service()
        alarms = svc.get_active_alarms()
        return {"alarms": alarms, "count": len(alarms)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Events service error: {str(e)}")


@app.get("/api/observability/root-cause/{component}")
def trace_root_cause(
    component: str,
    hours: float = Query(default=24, ge=0.1, le=168),
    depth: int = Query(default=3, ge=1, le=5),
):
    """Trace from a symptom component to probable root causes.

    Combines graph topology with event timeline to find upstream changes
    that could have caused the symptom.
    """
    try:
        svc = get_correlation_service()
        trace = svc.trace_root_cause(
            symptom_component=component,
            time_window_hours=hours,
            max_depth=depth,
        )
        return {
            "symptom_component": trace.symptom_component,
            "symptom_description": trace.symptom_description,
            "time_window_hours": trace.time_window_hours,
            "has_probable_cause": trace.has_probable_cause,
            "probable_causes": [
                {
                    "component": c.component,
                    "relationship": c.relationship_to_symptom,
                    "dependency_path": c.dependency_path,
                    "relevance_score": c.relevance_score,
                    "event": c.event,
                }
                for c in trace.probable_causes
            ],
            "correlated_events": [
                {
                    "component": c.component,
                    "relationship": c.relationship_to_symptom,
                    "dependency_path": c.dependency_path,
                    "relevance_score": c.relevance_score,
                    "event": c.event,
                }
                for c in trace.correlated_events
            ],
            "dependency_chain": trace.dependency_chain,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Correlation error: {str(e)}")


@app.get("/api/observability/impact/{component}")
def get_impact_analysis(
    component: str,
    depth: int = Query(default=3, ge=1, le=5),
):
    """Analyze the downstream impact of changes to a component.

    Shows which downstream components could be affected and whether
    they have active alarms.
    """
    try:
        svc = get_correlation_service()
        return svc.get_impact_analysis(component, max_depth=depth)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Correlation error: {str(e)}")


@app.get("/api/observability/enriched-graph")
def get_enriched_graph(hours: float = 6):
    """Get architecture graph enriched with live event status.

    Each node includes health status (healthy/warning/critical) based
    on recent events from DynamoDB within the specified time window.
    """
    try:
        svc = get_correlation_service()
        return svc.get_enriched_graph(hours=hours)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Correlation error: {str(e)}")


# ==========================================================================
# UI Routes
# ==========================================================================


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    """Serve the main UI page."""
    ui_path = Path(__file__).parent / "ui" / "index.html"
    return FileResponse(ui_path, media_type="text/html")


@app.get("/observability", response_class=HTMLResponse)
def serve_observability_ui():
    """Serve the observability dashboard UI."""
    ui_path = Path(__file__).parent / "ui" / "observability.html"
    if not ui_path.exists():
        raise HTTPException(status_code=404, detail="Observability dashboard not built yet")
    return FileResponse(ui_path, media_type="text/html")
