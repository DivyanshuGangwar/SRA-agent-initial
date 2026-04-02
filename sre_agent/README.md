# SRE Agent — Architecture Graph Intelligence & Observability

Interactive architecture visualization, dependency analysis, and event-driven root cause analysis powered by Neo4j and DynamoDB.

## Features

### Architecture Graph
- **Interactive Graph UI** — D3.js force-directed graph with zoom, pan, drag, search
- **Upstream/Downstream Analysis** — Click any component to see what it depends on and what depends on it
- **Workflow Tracing** — Visualize complete data flows (Chat, RAG, Document Upload, Task Scheduling)
- **Pre-built Queries** — 20+ ready-to-use Cypher queries for architecture exploration
- **CLI Interface** — Terminal-based query execution with rich formatted output

### Observability & Correlation
- **Event Timeline** — Queryable stream of deployments, config changes, alarms, and anomalies stored in DynamoDB
- **Root Cause Analysis** — Traces from a symptom component upstream through the dependency graph to find probable causes
- **Impact Analysis** — Given a changed component, finds all downstream components and checks for active alarms
- **Enriched Graph** — Architecture graph overlaid with live health status (healthy/warning/critical) per node
- **Relevance Scoring** — Events ranked by proximity, recency, event type, and severity

---

## Quick Start

### Prerequisites

- Python 3.10+
- Neo4j Aura Free account ([neo4j.com/aura](https://neo4j.com/aura))
- AWS credentials with DynamoDB access (for observability features)

### Install

```bash
cd sre_agent
pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env
# Edit .env:
#   NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
#   NEO4J_USERNAME=neo4j
#   NEO4J_PASSWORD=your-password-here
#   AWS_REGION=us-east-1
#   EVENTS_TABLE=personal-assistant-dev-events   # optional, this is the default
```

### Load Architecture Graph

```bash
python -m src.cli load ../docs/architecture_graph.cypher
```

### Launch Web UI

```bash
python -m src.cli ui
# Open http://localhost:8050
```

---

## Usage

### Web UI

The web UI provides:

| Feature | Description |
|---------|-------------|
| **Full Architecture** | View all components and their connections |
| **Component Focus** | Click a component in the sidebar to see its dependency subgraph |
| **Direction Filter** | Toggle upstream (↑), downstream (↓), or both (↕) dependencies |
| **Workflow View** | Select a workflow from the dropdown to see its data flow |
| **Search** | Filter components by name |
| **Info Panel** | Click a node to see its properties and connections |
| **Drag & Zoom** | Drag nodes to rearrange, scroll to zoom, pan the canvas |
| **Observability** | Navigate to `/observability` for the live event dashboard |

### CLI Commands

```bash
# Load graph
python -m src.cli load ../docs/architecture_graph.cypher

# Verify graph
python -m src.cli verify

# List available queries
python -m src.cli list
python -m src.cli list --category lambda

# Run queries
python -m src.cli query lambdas
python -m src.cli query deps --name "chat-message"
python -m src.cli query reverse-deps --name "connections"
python -m src.cli query workflow-components --name "Chat Flow"
python -m src.cli query writers
python -m src.cli query auth-flow

# Custom Cypher
python -m src.cli run "MATCH (n:Lambda) RETURN n.name, n.timeout ORDER BY n.timeout DESC"

# Launch UI
python -m src.cli ui --port 8050
```

### Available Query Categories

| Category | Queries |
|----------|---------|
| discovery | `overview`, `all-nodes`, `workflows` |
| dependencies | `deps`, `reverse-deps`, `all-relationships`, `hop-distance` |
| lambda | `lambdas`, `lambda-deps`, `lambda-iam` |
| data | `writers`, `readers`, `table-access` |
| events | `triggers`, `what-triggers` |
| workflow | `workflow-components`, `chat-trace`, `orphans` |
| security | `auth-flow` |
| config | `models`, `tables` |

---

## Observability & Correlation

### Architecture

The observability system combines two data sources:

```
Neo4j (graph topology)          DynamoDB (event timeline)
   ┌─────────────┐                  ┌─────────────────────┐
   │ Component A │                  │ deployment @ T-2m   │
   │     │       │                  │ config-change @ T-1h│
   │     ▼       │  ──correlate──▶  │ alarm @ T-30s       │
   │ Component B │                  │ anomaly @ T-5m      │
   └─────────────┘                  └─────────────────────┘
```

When a symptom is detected on Component B, the system:
1. Traverses the graph to find all upstream dependencies (up to configurable depth)
2. Queries DynamoDB for recent events on each dependency within the time window
3. Scores each event by relevance (see below)
4. Returns ranked probable causes

### Relevance Scoring

Each correlated event receives a score in `[0, 1]` calculated as:

```
score = proximity × recency × type_multiplier × severity_multiplier
```

| Factor | Description | Range |
|--------|-------------|-------|
| **Proximity** | Graph hops from symptom — closer = higher | 0.5 – 1.0 |
| **Recency** | Linear decay from now to the edge of the time window | 0.1 – 1.0 |
| **Event type** | `deployment`=1.0, `change`=0.95, `anomaly`=0.85, `alarm`=0.8 | 0.5 – 1.0 |
| **Severity** | `critical`=1.0, `warning`=0.8, `info`=0.5 | 0.5 – 1.0 |

**Causal floor**: deployments and config changes receive a minimum score of `proximity × recency × 0.85`, ensuring an upstream deployment at `info` severity is never buried below a noise alarm. Events with `relevance_score >= 0.6` are promoted to `probable_causes`.

**Recency detail**: age is computed as `(now - event_time) / time_window_hours`. An event at the edge of the window scores 0.1; an event from 30 seconds ago scores ~1.0. This means a deployment from 23 hours ago and one from 2 minutes ago are no longer equivalent — the recent one ranks higher.

### REST API

All endpoints are served by FastAPI at `http://localhost:8050`.

#### Events

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/events/timeline` | Event timeline across all components |
| `GET` | `/api/events/component/{component}` | Events for a specific component |
| `GET` | `/api/events/alarms` | Currently active (non-resolved) alarms |
| `POST` | `/api/events/record` | Record a new event |

**Timeline query params**: `hours` (0.1–720, default 24), `severity`, `event_type`, `limit` (1–500)

**Component events query params**: `hours` (1–720, default 72), `limit` (1–200)

**Record event body**:
```json
{
  "component": "chat-message",
  "event_type": "deployment",
  "title": "chat-message: deployed v1.4.2",
  "severity": "info",
  "description": "Rolled out streaming response changes",
  "source": "github-actions",
  "metadata": { "version": "v1.4.2", "deployedBy": "ci" }
}
```

#### Correlation & Root Cause

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/observability/root-cause/{component}` | Trace symptom → probable root causes |
| `GET` | `/api/observability/impact/{component}` | Downstream impact of a change |
| `GET` | `/api/observability/enriched-graph` | Architecture graph with live health status |

**Root cause query params**: `hours` (0.1–168, default 24), `depth` (1–5, default 3)

**Root cause response**:
```json
{
  "symptom_component": "chat-message",
  "time_window_hours": 24,
  "has_probable_cause": true,
  "probable_causes": [
    {
      "component": "bedrock-service",
      "relationship": "upstream-1",
      "dependency_path": ["chat-message", "bedrock-service"],
      "relevance_score": 0.872,
      "event": { "eventType": "deployment", "severity": "info", ... }
    }
  ],
  "correlated_events": [ ... ],
  "dependency_chain": ["chat-message", "bedrock-service", "connections"]
}
```

**Impact query params**: `depth` (1–5, default 3)

**Enriched graph query params**: `hours` (float, default 6) — time window for health status evaluation

### DynamoDB Event Schema

Events are stored with:

| Field | Type | Description |
|-------|------|-------------|
| `component` | String (PK) | Component name (e.g., `chat-message`) |
| `timestamp` | String (SK) | `{ISO-8601}#{event_id}` — sortable, unique |
| `eventId` | String | `evt_{12-char-hex}` |
| `eventType` | String | `deployment`, `change`, `alarm`, `anomaly` |
| `subType` | String | Finer classification (e.g., `config-change`) |
| `severity` | String | `info`, `warning`, `critical` |
| `source` | String | `deployment`, `config`, `cloudwatch`, `manual` |
| `title` | String | Human-readable summary |
| `description` | String | Full description |
| `metadata` | Map | Freeform event-specific data |
| `expiresAt` | Number | TTL epoch (default 90 days) |

**GSIs**:
- `severity-index`: partition=`severity`, sort=`timestamp` — query by severity
- `type-index`: partition=`eventType`, sort=`timestamp` — query by event type

---

## Project Structure

```
sre_agent/
├── .env.example              # Credentials template
├── pyproject.toml
├── requirements.txt
├── README.md
└── src/
    ├── cli.py                 # Click CLI commands
    ├── server.py              # FastAPI backend (graph + observability APIs)
    ├── display.py             # Rich terminal formatting
    ├── simulate_fault.py      # Test event injection utility
    ├── graph/
    │   ├── connection.py      # Neo4j connection manager
    │   └── loader.py          # Cypher file parser & loader
    ├── models/
    │   └── __init__.py        # QueryResult, GraphStats dataclasses
    ├── queries/
    │   ├── architecture.py    # 20+ pre-built Cypher queries
    │   └── engine.py          # Query execution engine
    └── services/
        ├── events_service.py  # DynamoDB event store (read/write)
        └── correlation_service.py  # Root cause analysis & impact scoring
```
