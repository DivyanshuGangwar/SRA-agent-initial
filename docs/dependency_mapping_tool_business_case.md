# Dependency Mapping Tool — Business Case & Product Document

**Version:** 1.1
**Date:** March 2026
**Status:** Draft for Review
**Scope:** Observability · Resiliency · Testing & QA · Chaos Engineering

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [The Problem](#2-the-problem)
3. [Why Existing Systems Don't Solve It](#3-why-existing-systems-dont-solve-it)
4. [The Solution — Dependency Mapping Tool](#4-the-solution--dependency-mapping-tool)
5. [Use Case 1 — Observability](#5-use-case-1--observability)
6. [Use Case 2 — Resiliency](#6-use-case-2--resiliency)
7. [Use Case 3 — Testing & QA](#7-use-case-3--testing--qa)
8. [Use Case 4 — Chaos Engineering](#8-use-case-4--chaos-engineering)
9. [Architecture Overview](#9-architecture-overview)
10. [Product Specification](#10-product-specification)
10. [Value & ROI](#10-value--roi)
11. [Adoption Roadmap](#11-adoption-roadmap)

---

## 1. Executive Summary

Modern cloud-native applications are composed of tens to hundreds of loosely coupled services, functions, queues, datastores, and third-party APIs. When something goes wrong — a cascading failure, a silent regression, a deployment that breaks a downstream consumer — the first and most expensive question engineers ask is: **"What depends on what?"**

The **Dependency Mapping Tool** addresses this gap by maintaining a continuously queryable, human- and machine-readable graph of every component in a system and the precise relationships between them. Built on a graph database (Neo4j), it transforms static architecture diagrams into a live, structured model that can be interrogated at any level of depth.

This document makes the business case for the tool and defines its product scope across three primary domains:

- **Observability** — accelerate root cause analysis by traversing the dependency graph from symptom to probable cause
- **Resiliency** — quantify the blast radius of any failure or change before and after it occurs
- **Testing & QA** — derive targeted, evidence-based test plans from the actual dependency graph rather than tribal knowledge

The tool is not a monitoring platform, not a log aggregator, and not a test runner. It is the **connective tissue** that makes all of those tools smarter by providing the structural context they lack on their own.

---

## 2. The Problem

### 2.1 Architecture Knowledge Lives in People's Heads

As systems grow, the authoritative map of "what talks to what" migrates from architecture diagrams into the institutional knowledge of senior engineers. Diagrams go stale within weeks of being drawn. New joiners spend significant onboarding time just learning which services they need to care about when they touch a specific component.

**Consequence:** Slow incident response, risky deployments, and knowledge silos.

### 2.2 Incidents Are Investigated Backwards

When an alert fires on `chat-message`, the on-call engineer must mentally reconstruct the dependency chain:

> Does `chat-message` depend on `bedrock-service`? Does it write to `messages`? Is the `connections` table involved? Did someone deploy `common-layer` recently?

Without a structured graph, this reconstruction is done manually — pulling up Terraform files, reading Lambda handler code, checking CloudWatch logs across a dozen log groups. In a serverless architecture with 10+ Lambda functions, 5 DynamoDB tables, and 4 external AWS services, the number of potential upstream causes for any single symptom is high.

**Consequence:** Mean Time to Identify (MTTI) incidents inflates to 20–60+ minutes for non-trivial issues.

### 2.3 Change Impact Is Guessed, Not Calculated

When `common-layer` (the shared Lambda layer used by all 10 functions) is updated, the engineer must guess which functions are affected. When a DynamoDB table schema changes, which Lambda functions read from it? When a new IAM policy is applied, which services does it constrain?

**Consequence:** Incomplete change reviews, missed regression testing, and production surprises.

### 2.4 Test Coverage Is Based on Intuition

QA engineers and developers write tests based on their knowledge of the system. Without a dependency graph, they cannot systematically answer: "Given that I changed X, which other components are now at risk of breaking?" Test suites end up either under-targeted (missing real regression paths) or over-broad (running the full suite for every change).

**Consequence:** Either under-testing (missed bugs in production) or wasted CI/CD time running irrelevant tests.

### 2.5 Cascading Failures Are Not Understood Until They Happen

In a distributed system, a failure in one component propagates downstream. Without a pre-computed blast radius model, SREs cannot proactively answer: "If `connections` table is degraded, which workflows degrade with it?" The answer requires knowing all downstream consumers of `connections` — which requires a dependency map.

**Consequence:** Incident scope is always discovered reactively, not proactively.

---

## 3. Why Existing Systems Don't Solve It

### 3.1 CloudWatch / Observability Platforms

| Capability | CloudWatch | Dependency Map Tool |
|------------|-----------|-------------------|
| Metric collection | ✅ | ❌ (not a metrics store) |
| Log aggregation | ✅ | ❌ |
| Knows what depends on what | ❌ | ✅ |
| Can trace symptom → root cause across service boundaries | ❌ | ✅ |
| Blast radius calculation | ❌ | ✅ |
| Topology-aware alerting | ❌ | ✅ |

CloudWatch tells you *that* something is failing. It cannot tell you *why* — because "why" requires understanding the structural relationship between the failing component and its upstream dependencies. CloudWatch has no concept of `chat-message` depending on `common-layer`, which was deployed 5 minutes ago.

### 3.2 AWS X-Ray / Distributed Tracing

X-Ray captures traces for requests that actually flow through the system. It shows you what happened in a specific request at a specific time. It is excellent for latency profiling.

X-Ray **cannot**:
- Show the full dependency graph (only request-time observed paths)
- Surface paths that are not currently being exercised (dark paths)
- Answer "what would break if X went down?" — it can only show what broke in request Y
- Correlate deployments or config changes to traces across service boundaries

**Dependency mapping is complementary to tracing, not a substitute.** Tracing is reactive and request-scoped. Dependency mapping is proactive and topology-scoped.

### 3.3 Terraform / IaC State

Terraform knows what infrastructure exists and how it was provisioned. It does not know:
- Application-level dependencies (which Lambda reads from which table)
- Workflow membership (which components participate in the Chat Flow vs. Document Upload Flow)
- Relationship semantics (READS_FROM vs. WRITES_TO vs. TRIGGERS)
- Upstream/downstream directionality for impact analysis

Terraform is a deployment tool. It is not a queryable runtime dependency model.

### 3.4 Architecture Diagrams (draw.io, Miro, Confluence)

Static diagrams:
- Go stale immediately after a change
- Are not machine-queryable
- Cannot answer "how many hops between X and Y?"
- Cannot be integrated into CI/CD pipelines for automated impact analysis
- Cannot be enriched with live health status

**A picture of the architecture is not the same as a model of the architecture.**

### 3.5 Service Mesh (e.g., AWS App Mesh)

Service meshes work at the network layer for synchronous HTTP/gRPC communication. They do not model:
- Serverless function invocations via event sources
- S3 event triggers → SQS → Lambda chains
- EventBridge scheduler → Lambda → DynamoDB paths
- Shared library layer dependencies

In a serverless architecture, most "dependencies" are not network connections at all. They are event-driven, asynchronous, and infrastructure-mediated. A service mesh cannot observe them.

---

## 4. The Solution — Dependency Mapping Tool

### 4.1 Core Concept

The Dependency Mapping Tool represents the entire system as a **directed property graph** stored in Neo4j:

- **Nodes** represent system components: Lambda functions, DynamoDB tables, S3 buckets, APIs, AI models, queues, schedulers, and shared layers
- **Edges** represent the precise relationship between them: `READS_FROM`, `WRITES_TO`, `TRIGGERS`, `ROUTES_TO`, `USES_LAYER`, `STREAMS_FROM`, etc.
- **Properties** on edges carry semantic detail: operation type, IAM action, data fields, conditions, and descriptions
- **Workflow nodes** group components into end-to-end data flows (Chat, RAG, Document Upload, Task Scheduling)

This graph is the single source of truth for system topology. It is:
- **Human-readable** — browsable via an interactive D3.js web UI
- **Machine-queryable** — accessible via Cypher queries and a REST API
- **Enrichable** — can be overlaid with live health status from a real-time event store
- **Version-controlled** — stored as a Cypher file in source control alongside the codebase

### 4.2 Two Data Sources, One Intelligence Layer

```
Neo4j Graph (topology)          DynamoDB Event Store (timeline)
┌──────────────────┐            ┌──────────────────────────────┐
│ chat-message     │            │ deployment @ T-2m            │
│   ↓ READS_FROM   │            │ config-change @ T-1h         │
│ connections      │ correlate  │ alarm @ T-30s                │
│   ↓ TRIGGERS     │ ─────────► │ anomaly @ T-5m               │
│ (via chat-conn.) │            │                              │
└──────────────────┘            └──────────────────────────────┘
            ↓
    Ranked probable causes with relevance scores
```

The graph answers **structural** questions. The event store answers **temporal** questions. Together they answer the hardest question in incident response: *"Given that this component is failing right now, which upstream change is the most likely cause?"*

---

## 5. Use Case 1 — Observability

### 5.1 The Observability Gap in Serverless

Standard observability tools (metrics, logs, traces) are excellent at telling you *what* is happening — a Lambda is erroring, a DynamoDB read latency has spiked, a queue depth is growing. They are structurally blind to *why* it is happening across service boundaries.

In the Personal Assistant architecture, `chat-message` has **8 direct dependencies** and is part of **2 workflows**. When it degrades, the cause could be any of:

- A change to `common-layer` (shared by all 10 functions)
- Degradation in the `connections` table it reads first
- Throttling in `conversations` or `messages` tables
- A Bedrock model latency spike or quota exhaustion
- A Knowledge Base retrieval failure (when RAG is enabled)
- An API Gateway WebSocket connection limit being reached

Without a dependency map, investigating all of these takes 30–60 minutes. With one, the system surfaces the probable cause in seconds.

### 5.2 Root Cause Analysis Flow

```
1. Alert fires on chat-message (error rate > 5%)
2. Tool receives: symptom = "chat-message"
3. Graph traversal: upstream dependencies up to depth 3
   → connections (1 hop), conversations (1 hop), messages (1 hop)
   → common-layer (1 hop), bedrock nova-micro (1 hop)
   → cognito (2 hops via authorizer), knowledge-base (1 hop)
4. DynamoDB event store queried for each dependency in last 24h
5. Events scored: proximity × recency × type × severity
6. Result: "common-layer deployment at T-2m → score 0.87 → PROBABLE CAUSE"
```

**Without the tool:** Engineer opens CloudWatch, checks chat-message logs, notices 502s, manually checks if Bedrock is OK, checks DynamoDB metrics, eventually finds the layer deployment in the CI/CD pipeline. Time: ~45 minutes.

**With the tool:** `/api/observability/root-cause/chat-message` → ranked probable causes returned in < 2 seconds. Time: < 5 minutes including verification.

### 5.3 Enriched Graph (Live Health Overlay)

The tool overlays the topology graph with live health status computed from the event store:

| Node | Status | Last Event |
|------|--------|-----------|
| chat-message | 🔴 critical | alarm 30s ago |
| common-layer | 🟡 warning | deployment 2m ago |
| connections | 🟢 healthy | — |
| bedrock nova-micro | 🟢 healthy | — |

This gives SREs an at-a-glance view of the full system state, not just the component that fired the alert.

### 5.4 Observability Capabilities Summary

| Capability | Description |
|------------|-------------|
| Root cause traversal | Traces from any symptom upstream through the dependency graph |
| Ranked probable causes | Events scored by proximity, recency, type, and severity |
| Enriched architecture graph | Live health status overlaid on topology |
| Event timeline | Queryable stream of deployments, changes, alarms, anomalies |
| Active alarm view | All currently open alarms across the system |
| Component event history | Per-component audit trail of all events |
| Correlation API | REST API for integration with alerting pipelines |

### 5.5 Target Metrics

| Metric | Without Tool | With Tool | Target Improvement |
|--------|-------------|-----------|-------------------|
| Mean Time to Identify (MTTI) | ~45 min | ~5 min | **-89%** |
| Cross-service diagnosis accuracy | Low (guesswork) | High (scored) | Qualitative improvement |
| Incidents with no identified root cause | ~30% | < 5% | **-83%** |

---

## 6. Use Case 2 — Resiliency

### 6.1 Understanding Blast Radius Before It Matters

Resiliency engineering requires knowing, before an incident, what the consequences of any given failure or change will be. The dependency graph provides this as a first-class query:

**"If `common-layer` fails, what breaks?"**

Cypher query: `MATCH (layer:Layer {name: 'common-layer'})<-[:USES_LAYER]-(l:Lambda) RETURN l.name`

Result: All 10 Lambda functions. **Every user-facing workflow degrades simultaneously.**

This is actionable: it tells platform engineers that `common-layer` is a critical single point of failure and should be treated with the highest change-control rigor. This insight does not exist in CloudWatch, X-Ray, or Terraform.

### 6.2 Blast Radius Calculation API

The impact analysis endpoint computes downstream blast radius from any component:

```
GET /api/observability/impact/common-layer
{
  "component": "common-layer",
  "blast_radius": {
    "direct_consumers": ["chat-message", "chat-connect", "chat-disconnect",
                         "authorizer", "api-conversations", "api-tasks",
                         "api-documents", "api-users", "task-executor", "kb-sync"],
    "affected_workflows": ["Chat Flow", "RAG Flow", "Document Upload Flow",
                           "Task Scheduling Flow"],
    "downstream_depth": 3,
    "active_alarms_on_consumers": []
  }
}
```

### 6.3 Resiliency Patterns Derived from the Graph

The dependency graph enables systematic identification of resiliency anti-patterns:

#### Single Points of Failure (SPOFs)

Any node with high in-degree (many things depending on it) that has no redundancy is a SPOF.

Query: `MATCH (n)<-[r]-(m) RETURN n.name, count(r) AS dependencyCount ORDER BY dependencyCount DESC`

Result for the Personal Assistant:

| Component | Dependency Count | Risk Level |
|-----------|-----------------|-----------|
| common-layer | 10 | 🔴 Critical SPOF |
| connections table | 3 | 🟡 Medium |
| conversations table | 4 | 🟡 Medium |
| messages table | 3 | 🟡 Medium |

`common-layer` is deployed as a single artifact used by all Lambda functions. A bad deployment of this layer takes down the entire application. The graph makes this visible; without it, this risk is invisible.

#### Workflow Resilience Scoring

Each workflow can be scored by counting its SPOFs:

| Workflow | Components | SPOFs | Resilience Score |
|----------|-----------|-------|-----------------|
| Chat Flow | 9 | 3 (layer, connections, messages) | 🔴 Low |
| RAG Flow | 5 | 2 (layer, knowledge-base) | 🟡 Medium |
| Document Upload Flow | 9 | 2 (layer, SQS) | 🟡 Medium |
| Task Scheduling Flow | 7 | 2 (layer, DynamoDB tasks) | 🟡 Medium |

#### Circular Dependencies

Graph queries can detect circular dependencies — a class of resiliency risk where two services mutually depend on each other and can deadlock or cascade simultaneously.

#### Dead Letter Queue Coverage

Query: "Which async event triggers do NOT have a dead letter queue?"

```cypher
MATCH (source)-[:TRIGGERS]->(target)
WHERE NOT (source)-[:FORWARDS_TO]->(:Queue {name: CONTAINS 'dlq'})
RETURN source.name, target.name
```

This surfaces missing error handling paths that could cause silent data loss under load.

### 6.4 Change Risk Assessment

Before any deployment, the tool answers:

> "I am about to deploy a new version of `common-layer`. What is the maximum blast radius?"

Answer: all 10 Lambda functions, all 4 workflows, every user-facing feature. **This is a high-risk deployment requiring a canary strategy and rollback plan.**

Compare to:

> "I am about to deploy `api-documents`. What is the blast radius?"

Answer: only the document upload and listing endpoints. No real-time chat, no task scheduling. **This is a low-risk deployment.**

This directly feeds into change management processes — what needs a change freeze, what can be deployed self-service, what requires staged rollout.

### 6.5 Failure Mode Simulation

The `simulate_fault.py` utility injects synthetic fault events into the event store, allowing teams to practice incident response against the live graph:

```
python -m src.simulate_fault --component common-layer --type deployment --severity critical
```

The graph then shows:
- `chat-message` moves to 🔴 critical (1 hop downstream)
- All 4 workflows degraded
- On-call engineers practice running the root cause query and interpreting results

This is **game day / chaos engineering** without requiring actual infrastructure failure.

### 6.6 Resiliency Capabilities Summary

| Capability | Description |
|------------|-------------|
| Blast radius calculation | Computes full downstream impact of any component failure |
| SPOF identification | Finds components with high in-degree and no redundancy |
| Workflow resilience scoring | Scores each workflow by number of SPOFs |
| Change risk assessment | Pre-deployment risk classification based on blast radius |
| Failure simulation | Inject synthetic faults for game day and runbook testing |
| Dependency depth analysis | Shortest path from any component to the user |
| Missing DLQ detection | Identifies async paths without error queues |

---

## 7. Use Case 3 — Testing & QA

### 7.1 The Test Coverage Problem

Test suites in distributed systems suffer from two failure modes:

1. **Under-testing** — tests written by developers who know their own component but don't know what depends on it. A change to `chat-message` that breaks `api-conversations` is not caught because the developer only ran chat tests.

2. **Over-testing** — CI pipelines that run all tests for every change regardless of what changed. A change to the `api-documents` handler triggers a full end-to-end chat flow test suite, wasting 10+ minutes of CI time.

The dependency graph solves both: it provides the exact set of components that should be tested for any given change.

### 7.2 Change-Scoped Test Plans

Given a changed component, the tool computes the **minimum necessary test scope**:

**Scenario: Developer changes `bedrock_service.py` in `common-layer`**

```
Changed: common-layer (bedrock_service module)
Downstream consumers that use bedrock_service:
  → chat-message (USES_LAYER, uses bedrock_service) → Chat Flow, RAG Flow
  → task-executor (USES_LAYER, uses bedrock_service) → Task Scheduling Flow

Required test scope:
  [HIGH PRIORITY]  chat-message end-to-end tests
  [HIGH PRIORITY]  task-executor integration tests
  [HIGH PRIORITY]  RAG flow tests (bedrock_service used in retrieval path)
  [MEDIUM]         api-conversations smoke test (reads messages written by chat-message)
  [LOW]            api-documents, api-tasks, api-users (don't use bedrock_service)
```

Without the graph: developer runs unit tests for their module. CI runs everything. QA runs regression manually. Takes 2+ hours.

With the graph: targeted test plan generated in seconds. CI runs only the affected scope. QA knows exactly where to focus.

### 7.3 Integration Test Topology Derivation

The graph defines the exact integration test surface for any component. For `chat-message`:

```
Direct dependencies (must be integration-tested or mocked):
  - connections table (READS_FROM: GetItem)
  - conversations table (READS_FROM: GetItem, WRITES_TO: PutItem/UpdateItem)
  - messages table (READS_FROM: Query, WRITES_TO: PutItem)
  - common-layer (USES_LAYER)
  - bedrock nova-micro (STREAMS_FROM: ConverseStream)
  - bedrock nova-lite (STREAMS_FROM: ConverseStream, condition: RAG enabled)
  - knowledge-base (RETRIEVES_FROM: condition: useKnowledgeBase=true)
  - WebSocket API (PUSHES_TO: PostToConnection)
```

This is the definitive integration test contract for `chat-message`. Any integration test that does not cover these 8 interfaces has gaps. The graph makes those gaps visible.

### 7.4 End-to-End Test Path Generation

Workflow nodes in the graph encode the complete end-to-end paths that need test coverage:

**Chat Flow (9 components, 10 steps):**
```
User → Cognito (JWT) → WebSocket API → authorizer →
chat-connect → connections table → chat-message →
conversations table → messages table →
bedrock nova-micro → WebSocket API (response)
```

A complete E2E test for Chat Flow must exercise all 10 steps. The graph tells you exactly which mock boundaries to set up and what to assert at each step.

**Document Upload Flow (9 components, 7 steps):**
```
User → REST API → api-documents → S3 (presigned URL) →
S3 (upload) → SQS → kb-sync → Bedrock Knowledge Base →
documents table (status update)
```

Including the DLQ path (SQS → doc-processing-dlq) as a negative test scenario.

### 7.5 Regression Risk Scoring

When a component changes, the tool can score each test case by its relevance:

```
Score = (1 / hops_from_changed_component) × criticality_of_path
```

| Test Case | Changed: common-layer | Changed: api-documents |
|-----------|-----------------------|------------------------|
| chat-message E2E | 🔴 CRITICAL (1 hop) | 🟢 LOW (3 hops) |
| RAG flow E2E | 🔴 CRITICAL (1 hop) | 🟢 LOW (3 hops) |
| Document upload E2E | 🔴 CRITICAL (1 hop) | 🔴 CRITICAL (direct) |
| Task scheduler E2E | 🔴 CRITICAL (1 hop) | 🟢 LOW (unrelated) |
| Authorizer unit test | 🔴 CRITICAL (1 hop) | 🟢 LOW |

**Result:** CI runs a prioritised, scoped test suite rather than a flat alphabetical list.

### 7.6 Contract Testing Between Components

The edges in the graph are implicit API contracts. The properties on each edge define:
- What operation is performed (`operation: 'Query'`)
- What data is accessed (`data: 'last N messages by timestamp'`)
- What conditions apply (`condition: 'useKnowledgeBase=true'`)

These properties can seed contract tests: "does `chat-message` still query `messages` by timestamp with a range limit?" If the contract breaks, the test fails, regardless of whether an integration test catches it.

### 7.7 Testing Capabilities Summary

| Capability | Description |
|------------|-------------|
| Change-scoped test planning | Derive minimum test scope from the changed component's dependency subgraph |
| Integration test topology | Complete interface list for any component from its direct edges |
| E2E path generation | Workflow nodes define complete test paths including edge cases |
| Regression risk scoring | Rank test cases by proximity to the changed component |
| Dark path identification | Find workflows or components that have no test coverage in the graph |
| Contract test seeding | Use edge properties to define and validate interface contracts |
| Mock boundary planning | Direct dependencies = mock boundaries for unit/integration tests |

### 7.8 Target Metrics

| Metric | Without Tool | With Tool | Target Improvement |
|--------|-------------|-----------|-------------------|
| CI pipeline runtime (per PR) | ~12 min (full suite) | ~4 min (scoped) | **-67%** |
| Production bugs from upstream changes | ~25% of incidents | < 5% | **-80%** |
| Integration test gap identification | Manual review | Automated graph query | Qualitative improvement |
| Time to generate test plan for a change | ~2h (manual) | ~5 min (automated) | **-96%** |

---

## 8. Use Case 4 — Chaos Engineering

### 8.1 Why Chaos Testing Without a Dependency Map Fails

Chaos engineering is the practice of deliberately injecting failures into a system to validate that it degrades gracefully, recovers correctly, and that your monitoring detects the right things. The discipline is well established — but most teams practise it poorly because they lack the structural foundation to do it intelligently.

**Common failure modes in chaos testing without a dependency map:**

| Problem | Consequence |
|---------|-------------|
| Choosing fault targets randomly or by intuition | Low-value experiments; missing the highest-risk paths |
| No pre-experiment hypothesis about what should break | Cannot determine whether the system behaved correctly or not |
| Unknown blast radius before injecting fault | Experiment causes unintended collateral damage to unrelated systems |
| No structured recovery validation | Pass/fail is subjective; cannot compare against expected behaviour |
| Duplicate experiments with no catalogue | Same failures tested repeatedly; untested paths accumulate silently |
| No traceability between experiments and architecture changes | As the system evolves, the chaos catalogue goes stale |

The dependency map solves every one of these problems. It provides the **structural ground truth** from which chaos experiments can be derived systematically, with pre-defined hypotheses, scoped blast radii, and expected outcomes — before a single fault is injected.

---

### 8.2 The Graph-Driven Chaos Engineering Workflow

```
┌─────────────────────────────────────────────────────────────────────┐
│              Graph-Driven Chaos Engineering Lifecycle               │
│                                                                     │
│  1. IDENTIFY        2. PRIORITISE      3. HYPOTHESISE              │
│  ─────────────      ─────────────      ───────────────             │
│  Query graph for    Score targets by   Pre-define expected          │
│  experiment         blast radius ×     blast radius,               │
│  candidates         workflow           degradation mode,            │
│  (SPOFs, async      criticality        and detection                │
│  paths, DLQs,       × test coverage    requirement                 │
│  shared layers)     gap                                             │
│                                                                     │
│  4. EXECUTE         5. VALIDATE        6. RECORD                   │
│  ─────────────      ─────────────      ──────────────              │
│  Inject fault via   Compare actual     Write event to              │
│  simulate_fault     behaviour vs.      event store;                │
│  or real fault      graph-predicted    update chaos                │
│  injection          hypothesis         experiment                  │
│                                                                     │
│  7. EVOLVE                                                          │
│  ───────────                                                        │
│  Re-run graph                                                       │
│  queries after                                                      │
│  architecture                                                       │
│  changes to                                                         │
│  surface new                                                        │
│  experiment                                                         │
│  candidates                                                         │
└─────────────────────────────────────────────────────────────────────┘
```

---

### 8.3 Step 1 — Graph-Derived Experiment Candidate Identification

The dependency map provides four distinct query patterns that generate chaos experiment candidates automatically. All four are objective and reproducible — they are derived from the graph, not from team opinion.

#### Pattern A — Single Points of Failure (High-in-degree nodes)

Query the graph for components that have the highest number of dependants:

```cypher
MATCH (n)<-[r]-(consumer)
WHERE NOT n:Workflow
RETURN n.name AS component,
       labels(n)[0] AS type,
       count(consumer) AS consumer_count,
       collect(consumer.name) AS consumers
ORDER BY consumer_count DESC
```

**Result for the Personal Assistant:**

| Component | Consumers | Consumer Count | Chaos Priority |
|-----------|-----------|---------------|----------------|
| `common-layer` | All 10 Lambda functions | 10 | 🔴 P0 |
| `conversations table` | chat-message, api-conversations, api-users | 4 | 🔴 P1 |
| `messages table` | chat-message, api-conversations | 3 | 🟡 P2 |
| `connections table` | chat-connect, chat-disconnect, chat-message | 3 | 🟡 P2 |
| `WebSocket API` | User, chat-message | 2 | 🟡 P2 |
| `bedrock nova-micro` | chat-message, task-executor | 2 | 🟡 P2 |

**Why this matters:** `common-layer` is a P0 target because its failure propagates to 100% of Lambda functions and 100% of user-facing workflows simultaneously. You must know how the system behaves under this failure *before* it happens accidentally in production.

---

#### Pattern B — Async Paths Without Dead Letter Queues

Async pipelines that fail silently (no DLQ, no retry) are the most dangerous type of fault — data is lost with no alert.

```cypher
MATCH (source)-[:TRIGGERS]->(target)
WHERE NOT (source)-[:FORWARDS_TO]->(:Queue)
RETURN source.name AS trigger_source,
       target.name AS trigger_target,
       labels(source)[0] AS source_type
```

**Result:**

| Async Trigger | Target | DLQ Present | Chaos Risk |
|---------------|--------|-------------|------------|
| `S3 Documents` → SQS | `doc-processing queue` | ✅ (SQS has DLQ) | Covered |
| `EventBridge Scheduler` → `task-executor` | Lambda direct invocation | ❌ No DLQ | 🔴 Silent failure risk |
| `SQS doc-processing` → `kb-sync` | Lambda | ✅ (DLQ after 3 retries) | Partially covered |

**Chaos experiment surfaced:** What happens when `task-executor` fails during EventBridge-triggered execution? There is no DLQ. Does the task silently remain in `in_progress` state forever? Does the user receive any notification? Does EventBridge retry? This is an unknown failure mode that the graph makes visible as a testable hypothesis.

---

#### Pattern C — Shared Layer Failure Propagation

Any component used by multiple consumers is a candidate for a dependency failure experiment — specifically to validate that failure isolation exists.

```cypher
MATCH (layer:Layer)<-[:USES_LAYER]-(consumer:Lambda)
RETURN layer.name AS shared_component,
       collect(consumer.name) AS consumers,
       count(consumer) AS fan_out
```

**Experiment generated:** Inject a `BadZipFile` (corrupt deployment) into `common-layer`. Expected behaviour: all 10 Lambda functions fail with `Runtime.ImportModuleError`. Hypothesis to validate: Does CloudWatch generate an alarm within 2 minutes? Does the on-call alert fire? Is the root cause correctly identified by the observability API as the layer deployment?

This experiment tests **three things simultaneously**: the failure behaviour, the monitoring coverage, and the root cause analysis tool accuracy.

---

#### Pattern D — Critical Workflow Chokepoints

Find the component in each workflow that, if removed, causes the most downstream steps to fail:

```cypher
MATCH (c)-[:PART_OF]->(wf:Workflow)
WITH wf, c, count { (c)-[:PART_OF]->(:Workflow) } AS workflow_count
MATCH (c)-[r]->(downstream)
WHERE NOT downstream:Workflow
RETURN wf.name AS workflow,
       c.name AS chokepoint,
       count(downstream) AS downstream_connections
ORDER BY wf.name, downstream_connections DESC
```

**Result: Chokepoints per workflow**

| Workflow | Chokepoint | Downstream Connections | Why Critical |
|----------|-----------|----------------------|--------------|
| Chat Flow | `chat-message` | 8 | Orchestrator for entire real-time chat path |
| RAG Flow | `chat-message` | 8 | Also orchestrates knowledge base retrieval |
| Document Upload Flow | `kb-sync` | 3 | Sole path to Knowledge Base ingestion |
| Task Scheduling Flow | `task-executor` | 4 | Sole executor of all scheduled actions |

**Experiments generated for each chokepoint:**
- Throttle `chat-message` to 0 concurrent executions → does the WebSocket return a graceful error or hang?
- Kill `kb-sync` with a permissions error → does the DLQ catch it? Does the document status update to `failed`?
- Introduce artificial 30s delay in `task-executor` → does EventBridge retry cause a duplicate email? Is idempotency enforced?

---

### 8.4 Step 2 — Prioritising Experiments

Once candidates are identified, the graph scores them for prioritisation. The scoring model balances blast radius against how well the failure path is already tested:

```
chaos_priority_score = blast_radius_score × (1 - existing_test_coverage) × workflow_criticality
```

| Factor | Description | Source |
|--------|-------------|--------|
| `blast_radius_score` | Normalised count of downstream consumers | Graph in-degree query |
| `existing_test_coverage` | Proportion of dependent paths covered by current test suite | Test catalogue cross-reference |
| `workflow_criticality` | Weighted importance of affected workflows (user-facing > background) | Workflow metadata |

**Priority matrix for the Personal Assistant:**

| Experiment | Blast Radius | Test Coverage Gap | Priority Score | Recommended Order |
|------------|-------------|-------------------|---------------|-------------------|
| `common-layer` corrupt deployment | 10/10 | High (no layer-specific test) | 🔴 9.5/10 | **Experiment 1** |
| `connections table` unavailable | 3/10 | Medium | 🟡 6.0/10 | **Experiment 2** |
| `task-executor` silent fail (no DLQ) | 4/10 | High (no EventBridge failure test) | 🔴 7.5/10 | **Experiment 3** |
| `bedrock nova-micro` throttled | 2/10 | Low (bedrock errors unit-tested) | 🟢 3.0/10 | **Experiment 6** |
| `S3 Documents` upload fails | 3/10 | Medium (DLQ tested) | 🟡 4.5/10 | **Experiment 5** |
| `WebSocket API` disconnects mid-stream | 1/10 | High (no reconnection test) | 🟡 5.0/10 | **Experiment 4** |

---

### 8.5 Step 3 — Graph-Generated Experiment Hypotheses

For each experiment, the graph automatically generates a **structured hypothesis** by combining the fault target's properties with its edges and downstream consumers. This is the most important step: without a pre-defined hypothesis, chaos testing is just breaking things.

**Template:**
```
WHEN   [fault type] is applied to [component]
GIVEN  [component] has [N] downstream consumers: [list]
       and participates in workflows: [list]
EXPECT [primary blast radius: what degrades immediately]
       [secondary effects: cascading failures at depth 2+]
       [graceful degradation: what should still work]
       [detection requirement: what alarm/metric must fire]
       [recovery behaviour: what happens when fault is removed]
```

---

#### Experiment 1 — `common-layer` Corrupt Deployment

```
WHEN   A corrupt Lambda layer version is deployed for common-layer
GIVEN  common-layer is used by 10 Lambda functions:
       [authorizer, chat-connect, chat-disconnect, chat-message,
        api-conversations, api-tasks, api-documents, api-users,
        task-executor, kb-sync]
       and all 4 workflows depend on these functions

EXPECT [Immediate blast radius]
         All Lambda invocations fail with Runtime.ImportModuleError
         Chat Flow: users cannot send messages (WebSocket returns 500)
         REST API: all endpoints return 502
         Task Scheduling: scheduled tasks fail silently (no DLQ)

       [Graceful degradation]
         CloudFront continues to serve the static frontend (not affected)
         Cognito continues to issue tokens (not affected)
         DynamoDB tables remain intact — no data loss

       [Detection requirement — MUST fire within 2 minutes]
         CloudWatch alarm: chat-message error rate > 0%
         CloudWatch alarm: authorizer error rate > 0%
         On-call alert via PagerDuty

       [Recovery behaviour]
         Rolling back common-layer to previous version restores all functions
         In-flight WebSocket connections must be re-established by clients
         Task schedules missed during outage: must be replayed manually or
         via a catch-up mechanism (currently no catch-up — GAP IDENTIFIED)

VALIDATES
  1. Monitoring detects the failure within SLO window
  2. Root cause API correctly identifies layer deployment as probable cause
  3. Blast radius matches graph prediction (all 4 workflows degraded)
  4. Static frontend and auth remain available (partial degradation, not full outage)

GAP SURFACED
  - Scheduled tasks that fire during layer outage are lost permanently
  - No catch-up mechanism exists — task-executor has no idempotency guard
  - Recommend: add DLQ or at-least-once delivery to EventBridge → Lambda path
```

---

#### Experiment 2 — `connections` Table Unavailable

```
WHEN   connections DynamoDB table returns ProvisionedThroughputExceededException
GIVEN  connections table is read by: chat-message (GetItem)
       connections table is written by: chat-connect (PutItem), chat-disconnect (DeleteItem)
       connections table participates in: Chat Flow (step 7)

EXPECT [Immediate blast radius]
         New WebSocket connections: chat-connect PutItem fails → connection not registered
         Existing connections: chat-message cannot resolve userId → 500 error on sendMessage
         Chat Flow is completely broken for ALL users (existing + new)

       [Graceful degradation]
         REST API (api-conversations, api-tasks, api-documents, api-users) unaffected
         Task Scheduling Flow unaffected
         Document Upload Flow unaffected
         RAG Flow broken only because chat-message is broken

       [Detection requirement]
         CloudWatch: connections table ConsumedWriteCapacityUnits alarm
         CloudWatch: chat-message error rate alarm
         chat-message logs: "ConnectionNotFound" errors

       [Recovery behaviour]
         Table recovers → new connections register normally
         Existing clients must reconnect (connectionId is stale)
         TTL cleanup (2hr) removes orphaned connection records automatically

VALIDATES
  1. REST API remains fully functional during WebSocket failure (correct isolation)
  2. DynamoDB alarm fires before chat-message alarm (upstream detection)
  3. Graceful WebSocket error message returned to client (not silent hang)
```

---

#### Experiment 3 — `task-executor` Silent Failure (No DLQ Path)

```
WHEN   task-executor Lambda throws an unhandled exception on EventBridge invocation
GIVEN  scheduler → task-executor is a direct Lambda invocation
       There is NO dead letter queue on this path
       task-executor writes status back to tasks table

EXPECT [Immediate blast radius]
         Scheduled task does not execute
         tasks table status remains stuck at "in_progress" or "pending"
         User receives no notification of failure
         Email is not sent via SES

       [Graceful degradation]
         All other workflows unaffected
         EventBridge Scheduler retries the invocation (default: 0 retries for
         scheduled invocations — VERIFY THIS DURING EXPERIMENT)

       [Detection requirement — CURRENTLY MISSING]
         No alarm currently covers task-executor failure rate
         ❌ This is a monitoring gap: silent failures are possible

       [Recovery behaviour]
         Manual task re-run required
         No automatic catch-up mechanism

VALIDATES
  1. Whether EventBridge retries on failure (and how many times)
  2. Whether task status correctly transitions to "failed" on exception
  3. Whether CloudWatch catches the Lambda error even without a dedicated alarm
  4. Whether users are notified of task failure (currently: NO — GAP)

GAPS SURFACED
  - No DLQ or retry on EventBridge → task-executor path
  - No user-facing failure notification for task execution errors
  - No monitoring alarm on task-executor error rate
  RECOMMENDATION: Add Lambda destination (on-failure) pointing to SQS DLQ
                  Add CloudWatch alarm on task-executor Errors metric
                  Add task failure notification via SES
```

---

#### Experiment 4 — `bedrock nova-micro` Throttling During Chat

```
WHEN   Bedrock ConverseStream API returns ThrottlingException for nova-micro
GIVEN  chat-message depends on nova-micro for: STREAMS_FROM (ConverseStream)
       chat-message also depends on nova-lite for: RAG responses (condition: RAG enabled)
       chat-message pushes response chunks to user via WebSocket

EXPECT [Immediate blast radius]
         Standard chat responses fail (nova-micro unavailable)
         RAG-enabled chat degrades to nova-lite if fallback logic exists
         Users receive error chunk via WebSocket: {type: "error", ...}

       [Graceful degradation]
         All non-chat features remain available
         Conversation history preserved in DynamoDB (no data loss)
         User can retry the message

       [Detection requirement]
         chat-message error rate alarm fires
         Bedrock ThrottlingException visible in chat-message CloudWatch logs

       [Recovery behaviour]
         Bedrock recovers → next chat message succeeds
         No replay needed (user-initiated retries)

VALIDATES
  1. chat-message returns a user-friendly error rather than timing out
  2. No partial/corrupted message saved to messages table on stream failure
  3. Fallback to nova-lite for RAG path (if implemented)
  4. Conversation remains in a consistent state after failure
```

---

### 8.6 Step 4 — Experiment Execution with Event Store Integration

Every chaos experiment is recorded to the event store, creating a correlated record that can be used to validate the root cause analysis tool itself:

```
Pre-experiment:
  POST /api/events/record
  {
    "component": "common-layer",
    "event_type": "chaos-experiment",
    "title": "Chaos: common-layer corrupt deployment",
    "severity": "critical",
    "source": "chaos-team",
    "metadata": {
      "experiment_id": "CHX-001",
      "hypothesis": "all lambdas fail, 4 workflows degrade",
      "blast_radius_predicted": ["chat-message", "authorizer", ...all 10]
    }
  }

During experiment:
  → Inject fault (deploy corrupt layer version or use simulate_fault.py)
  → Observe: which alarms fire? In what order? With what latency?
  → Record each alarm as an event: POST /api/events/record (event_type: "alarm")

Post-experiment:
  → Call GET /api/observability/root-cause/chat-message
  → Validate: does the tool return "common-layer chaos deployment" as probable cause?
  → Score: relevance_score should be ≥ 0.85 (1-hop deployment, very recent)
  → Compare actual blast radius to predicted blast radius
```

This makes the chaos experiment **self-validating**: the root cause analysis tool is tested at the same time as the system's resilience.

---

### 8.7 Step 5 — Hypothesis Validation Scorecard

After each experiment, the graph-predicted hypothesis is scored against observed behaviour:

| Validation Check | Experiment 1 | Experiment 2 | Experiment 3 |
|-----------------|:---:|:---:|:---:|
| Blast radius matched prediction | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| Monitoring detected failure within SLO | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| Root cause API returned correct cause | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| Graceful degradation behaviour confirmed | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| Recovery time within SLO | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| No data loss confirmed | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |
| Gaps discovered and documented | ✅ / ❌ | ✅ / ❌ | ✅ / ❌ |

A score of **< 5/7** means the system has a gap that needs to be addressed before the experiment is retired from the active chaos catalogue.

---

### 8.8 Step 6 — Architecture-Driven Chaos Catalogue

The dependency map maintains a living catalogue of all chaos experiments derived from the graph. When the architecture changes — a new Lambda is added, a new table is introduced, a shared layer is split — the graph is re-queried and the catalogue is automatically updated:

| Experiment ID | Target Component | Fault Type | Priority | Last Run | Status |
|---------------|-----------------|------------|----------|----------|--------|
| CHX-001 | common-layer | Corrupt deployment | P0 | — | 🔲 Not run |
| CHX-002 | connections table | DynamoDB unavailable | P1 | — | 🔲 Not run |
| CHX-003 | task-executor | Lambda exception (no DLQ) | P1 | — | 🔲 Not run |
| CHX-004 | WebSocket API | Mid-stream disconnect | P2 | — | 🔲 Not run |
| CHX-005 | SQS doc-processing | Queue purged | P2 | — | 🔲 Not run |
| CHX-006 | bedrock nova-micro | API throttled | P2 | — | 🔲 Not run |
| CHX-007 | knowledge-base | Retrieve API failure | P3 | — | 🔲 Not run |
| CHX-008 | SES email service | SendEmail denied | P3 | — | 🔲 Not run |
| CHX-009 | Cognito User Pool | Token validation failure | P1 | — | 🔲 Not run |

**Experiment 9 (Cognito)** is derived from the graph traversal:
```cypher
MATCH (cognito:Auth)<-[:AUTHENTICATES_WITH]-(user:User)
MATCH (cognito)-[:ISSUES_TOKEN]->(user)
MATCH (wsApi:API)-[:AUTHORIZES]->(cognito)
```
→ Cognito failure breaks JWT issuance AND REST API authorisation simultaneously. Every authenticated action in the system is affected. This is a P1 experiment that may not be immediately obvious without the graph.

---

### 8.9 How the Graph Stays Current as the Architecture Evolves

The chaos catalogue is only as useful as the dependency graph is accurate. The graph solves the staleness problem through source-controlled topology:

1. **Architecture change is made** → developer updates `architecture_graph.cypher` in the same PR
2. **Graph reloaded** → `python -m src.cli load docs/architecture_graph.cypher`
3. **SPOF and chokepoint queries re-run** → new experiment candidates surface automatically
4. **Existing experiments re-scored** → blast radius scores update if the architecture changed
5. **New experiments added to catalogue** → team reviews and schedules them

This means **the chaos catalogue evolves with the system** rather than becoming a static document that goes stale after the first architecture change.

---

### 8.10 Chaos Engineering Capabilities Summary

| Capability | Description |
|------------|-------------|
| SPOF-based experiment discovery | Auto-identifies highest-blast-radius targets via graph in-degree queries |
| Chokepoint identification | Finds the single component whose failure breaks the most workflow steps |
| Async gap discovery | Surfaces async paths without DLQs — the highest risk of silent data loss |
| Structured hypothesis generation | Pre-defines expected blast radius, detection requirements, and recovery behaviour from graph properties |
| Experiment prioritisation | Scores candidates by blast radius × coverage gap × workflow criticality |
| Event store integration | Records fault injection as events; validates root cause tool accuracy during experiments |
| Hypothesis scorecard | Post-experiment validation of predicted vs. actual behaviour |
| Living chaos catalogue | Auto-updated as architecture changes; experiments never go stale |
| Gap surfacing | Every experiment generates actionable architectural improvements (DLQ missing, alarm missing, etc.) |

### 8.11 Target Metrics

| Metric | Without Graph | With Graph | Target |
|--------|--------------|-----------|--------|
| Time to plan a chaos experiment | 4–8 hours (manual research) | 30 minutes (graph queries) | **-94%** |
| Experiment hypothesis completeness | Low (ad-hoc) | High (graph-derived) | Qualitative |
| Architecture coverage of experiments | Unknown | Measurable (% of SPOFs tested) | 100% SPOF coverage |
| Gaps discovered per experiment | 0–1 (incidental) | 2–4 (structured) | 3+ gaps per experiment |
| Experiments that surface production gaps | ~30% | > 80% | Qualitative improvement |

---

## 9. Architecture Overview

### 8.1 System Components

```
┌─────────────────────────────────────────────────────────┐
│                   Dependency Mapping Tool                │
│                                                         │
│  ┌──────────────┐     ┌───────────────┐                │
│  │  Neo4j Graph │     │  DynamoDB     │                │
│  │  (topology)  │     │  Event Store  │                │
│  │              │     │  (timeline)   │                │
│  └──────┬───────┘     └───────┬───────┘                │
│         │                     │                         │
│         └──────────┬──────────┘                         │
│                    │                                     │
│         ┌──────────▼──────────┐                         │
│         │   FastAPI Backend   │                         │
│         │  /api/graph/*       │                         │
│         │  /api/events/*      │                         │
│         │  /api/observability/│                         │
│         └──────────┬──────────┘                         │
│                    │                                     │
│    ┌───────────────┼───────────────┐                    │
│    │               │               │                    │
│  ┌─▼──────┐  ┌────▼──────┐  ┌────▼──────┐             │
│  │  Web   │  │   CLI     │  │  REST     │             │
│  │   UI   │  │ Interface │  │   API     │             │
│  │ (D3.js)│  │  (Click)  │  │ (Cypher) │             │
│  └────────┘  └───────────┘  └───────────┘             │
└─────────────────────────────────────────────────────────┘
```

### 8.2 Data Sources

| Source | What It Provides |
|--------|-----------------|
| `architecture_graph.cypher` | Version-controlled topology definition — nodes, edges, properties |
| DynamoDB Events Table | Real-time stream of deployments, config changes, alarms, anomalies |
| AWS CloudWatch (future) | Automated alarm ingestion via EventBridge |
| CI/CD Pipeline (future) | Automatic deployment event recording |

### 8.3 Graph Schema Summary

**Node Types:** `User`, `Frontend`, `CDN`, `Bucket`, `Auth`, `API`, `Lambda`, `Layer`, `Table`, `Model`, `KnowledgeBase`, `Queue`, `Scheduler`, `Email`, `Logging`, `Workflow`

**Relationship Types:** `ACCESSES`, `SERVES`, `READS_FROM`, `WRITES_TO`, `TRIGGERS`, `ROUTES_TO`, `USES_LAYER`, `STREAMS_FROM`, `RETRIEVES_FROM`, `PUSHES_TO`, `AUTHORIZES`, `INDEXES_INTO`, `FORWARDS_TO`, `GENERATES_WITH`, `SENDS_VIA`, `LOGS_TO`, `PART_OF`

---

## 9. Product Specification

### 9.1 Core Capabilities

#### Graph Management
- Load and reload graph topology from a version-controlled Cypher file
- Incremental updates — add/remove nodes and edges without full reload
- Graph validation — detect missing relationships, orphan nodes, incomplete workflow definitions

#### Query Interface
- 20+ pre-built Cypher queries covering discovery, dependencies, data access, security, workflows
- Custom Cypher execution via CLI and API
- Named query library with parameterisation (e.g., `deps --name <component>`)
- REST API for programmatic access from CI/CD and other tooling

#### Visualisation
- Interactive force-directed graph (D3.js) with zoom, pan, drag
- Component focus view: click any node to see its full dependency subgraph
- Direction filter: upstream only, downstream only, or both
- Workflow view: select a workflow to see its complete data flow
- Node health overlay: colour-code nodes by health status (healthy / warning / critical)
- Search and filter by component name or type

#### Observability Integration
- Event recording API (`POST /api/events/record`)
- Root cause analysis (`GET /api/observability/root-cause/{component}`)
- Impact analysis (`GET /api/observability/impact/{component}`)
- Enriched graph with live health (`GET /api/observability/enriched-graph`)
- Configurable relevance scoring (proximity × recency × type × severity)

#### CLI
- All graph and observability operations available as CLI commands
- Rich formatted output for terminal use
- Scriptable for integration into deployment pipelines

### 9.2 APIs

#### Graph API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/graph/overview` | GET | Node and edge counts by type |
| `/api/graph/component/{name}` | GET | Full subgraph for a specific component |
| `/api/graph/dependencies/{name}` | GET | Upstream dependencies (configurable depth) |
| `/api/graph/consumers/{name}` | GET | Downstream consumers (blast radius) |
| `/api/graph/workflow/{name}` | GET | All components in a workflow |
| `/api/graph/query` | POST | Execute custom Cypher query |

#### Events API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/events/record` | POST | Record a deployment, change, alarm, or anomaly |
| `/api/events/timeline` | GET | Event stream across all components |
| `/api/events/component/{name}` | GET | Events for a specific component |
| `/api/events/alarms` | GET | Currently active (unresolved) alarms |

#### Observability API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/observability/root-cause/{component}` | GET | Ranked probable causes for a symptomatic component |
| `/api/observability/impact/{component}` | GET | Full downstream blast radius |
| `/api/observability/enriched-graph` | GET | Topology with live health status overlay |
| `/api/observability/singletons` | GET | Components with no redundancy (SPOF candidates) |

### 9.3 Relevance Scoring (Root Cause Analysis)

```
score = proximity_score × recency_score × type_multiplier × severity_multiplier
```

| Factor | Range | Detail |
|--------|-------|--------|
| Proximity | 0.5–1.0 | 1.0 at 1 hop, decays with distance |
| Recency | 0.1–1.0 | Linear decay over configurable time window (default 24h) |
| Event type | 0.5–1.0 | deployment=1.0, change=0.95, anomaly=0.85, alarm=0.8 |
| Severity | 0.5–1.0 | critical=1.0, warning=0.8, info=0.5 |

Events with `score ≥ 0.6` are promoted to `probable_causes`. All events are returned as `correlated_events`.

**Causal floor:** Deployments and config changes receive a minimum score of `proximity × recency × 0.85` to prevent upstream deployments from being buried under low-severity alarms.

### 9.4 Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| Graph query latency | < 200ms for pre-built queries |
| Root cause API latency | < 2s including DynamoDB correlation |
| Web UI load time | < 3s for full architecture graph |
| Graph freshness | < 5 minutes from code merge to graph update (via CI/CD hook) |
| Event store retention | 90 days (DynamoDB TTL) |
| Availability | Best-effort (internal tooling) |

### 9.5 Integrations (Current and Planned)

| Integration | Status | Benefit |
|-------------|--------|---------|
| Neo4j Aura | ✅ Current | Managed graph database |
| DynamoDB Events Table | ✅ Current | Event storage and GSI queries |
| FastAPI REST API | ✅ Current | Programmatic access |
| D3.js Web UI | ✅ Current | Visual exploration |
| Click CLI | ✅ Current | Terminal and script use |
| GitHub Actions | 🔲 Planned | Auto-record deployments, auto-scope tests |
| CloudWatch Alarms (EventBridge) | 🔲 Planned | Auto-ingest alarms into event store |
| CI/CD test scoping | 🔲 Planned | API endpoint: "changed X, what tests to run?" |
| PagerDuty / alerting webhook | 🔲 Planned | Auto-trigger root cause on alert |
| Slack bot | 🔲 Planned | `/blame <component>` → probable causes in channel |

---

## 10. Value & ROI

### 10.1 Time Savings

| Activity | Current State | With Tool | Saves per Incident/PR |
|----------|--------------|-----------|----------------------|
| Incident root cause investigation | 45 min | 5 min | 40 min |
| Pre-deployment blast radius check | 20 min | 2 min | 18 min |
| Generating test plan for a PR | 2 hr | 5 min | ~115 min |
| Onboarding a new engineer to architecture | 2 weeks | 2 days | ~8 days |

### 10.2 Risk Reduction

- **Undetected SPOFs** → surfaced automatically; risk reviewed before incidents occur
- **Incomplete regression testing** → test scope derived from graph; fewer production bugs
- **Missed change impact** → blast radius calculated before every deployment
- **Slow incident response** → automated root cause ranking reduces MTTI by ~89%

### 10.3 Cost Efficiency

- Reduced on-call time per incident
- Smaller CI/CD test surface per PR → faster pipelines → faster delivery cycles
- Fewer production incidents from undetected regressions → lower incident cost

### 10.4 Engineering Culture

- Shared, queryable architecture model builds collective ownership
- New engineers become productive faster with an explorable, searchable graph
- SREs have a concrete, data-backed tool for resiliency conversations
- QA teams can write evidence-based test plans rather than relying on developer testimony

---

## 11. Adoption Roadmap

### Phase 1 — Foundation (Current State)
- ✅ Graph loaded and queryable via CLI and REST API
- ✅ Web UI with full topology and workflow views
- ✅ Manual event recording and root cause analysis
- ✅ Impact analysis API
- ✅ Enriched graph with live health status

### Phase 2 — Pipeline Integration (Next 30 Days)
- 🔲 GitHub Actions workflow: record deployment event automatically on merge to main
- 🔲 CI/CD step: call `/api/graph/consumers/{changed_component}` to compute test scope
- 🔲 PR comment bot: post blast radius and suggested test scope as a PR comment
- 🔲 Graph auto-refresh: update topology from `architecture_graph.cypher` on merge

### Phase 3 — Alerting Integration (Next 60 Days)
- 🔲 EventBridge rule: route CloudWatch alarms to event store automatically
- 🔲 On-call runbook: every alert auto-calls root cause API; result posted to incident channel
- 🔲 Slack `/blame` command: `@bot blame chat-message` returns probable causes

### Phase 4 — Advanced Resiliency (Next 90 Days)
- 🔲 SPOF dashboard: weekly review of components with no redundancy
- 🔲 Resilience score per workflow: tracked over time as architecture changes
- 🔲 Chaos engineering integration: auto-generate game day scenarios from blast radius data
- 🔲 Test gap analysis: compare test suite coverage to graph-derived integration surface

---

*This document should be reviewed and updated whenever significant architectural changes are made to the system. The architecture graph itself (`docs/architecture_graph.cypher`) is the authoritative source of truth and should be updated in the same PR as any infrastructure or application change.*
