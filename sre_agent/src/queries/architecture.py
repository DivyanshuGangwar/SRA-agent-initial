"""Pre-built architecture exploration queries for the SRE Agent."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Query:
    """A named, reusable Cypher query."""

    name: str
    description: str
    cypher: str
    category: str = "general"


# ============================================================================
# Query Library — Architecture Exploration
# ============================================================================

QUERIES: dict[str, Query] = {
    # ---- Component Discovery ----
    "overview": Query(
        name="Architecture Overview",
        description="Count all nodes and relationships by type",
        category="discovery",
        cypher="""
            MATCH (n)
            WITH labels(n)[0] AS label, count(n) AS count
            RETURN label, count
            ORDER BY count DESC
        """,
    ),
    "all-nodes": Query(
        name="All Components",
        description="List every component in the architecture with its type",
        category="discovery",
        cypher="""
            MATCH (n)
            WHERE NOT n:Workflow
            RETURN labels(n)[0] AS type, n.name AS name, n.description AS description
            ORDER BY labels(n)[0], n.name
        """,
    ),
    "workflows": Query(
        name="All Workflows",
        description="List all architectural workflows/data flows",
        category="discovery",
        cypher="""
            MATCH (wf:Workflow)
            RETURN wf.name AS workflow, wf.description AS description, wf.steps AS steps
        """,
    ),
    # ---- Dependency Analysis ----
    "deps": Query(
        name="Component Dependencies",
        description="Show all outgoing dependencies for a component (use $name parameter)",
        category="dependencies",
        cypher="""
            MATCH (n {name: $name})-[r]->(target)
            WHERE NOT target:Workflow
            RETURN n.name AS source, type(r) AS relationship,
                   r.description AS description,
                   labels(target)[0] AS targetType, target.name AS targetName
            ORDER BY type(r)
        """,
    ),
    "reverse-deps": Query(
        name="Reverse Dependencies",
        description="What depends on this component? (use $name parameter)",
        category="dependencies",
        cypher="""
            MATCH (source)-[r]->(n {name: $name})
            WHERE NOT source:Workflow
            RETURN source.name AS dependant, labels(source)[0] AS type,
                   type(r) AS relationship, r.description AS description
            ORDER BY type(r)
        """,
    ),
    "all-relationships": Query(
        name="All Relationships",
        description="Show every relationship in the graph (excluding workflows)",
        category="dependencies",
        cypher="""
            MATCH (s)-[r]->(t)
            WHERE NOT s:Workflow AND NOT t:Workflow
            RETURN s.name AS source, type(r) AS relationship,
                   t.name AS target, r.description AS description
            ORDER BY s.name, type(r)
        """,
    ),
    "hop-distance": Query(
        name="Hop Distance from User",
        description="How many hops from User to each component?",
        category="dependencies",
        cypher="""
            MATCH path = shortestPath((user:User)-[*]-(target))
            WHERE target <> user AND NOT target:Workflow
            RETURN target.name AS component, labels(target)[0] AS type,
                   length(path) AS hops
            ORDER BY hops
        """,
    ),
    # ---- Lambda Analysis ----
    "lambdas": Query(
        name="All Lambda Functions",
        description="List all Lambda functions with their config",
        category="lambda",
        cypher="""
            MATCH (l:Lambda)
            RETURN l.name AS name, l.handler AS handler,
                   l.timeout AS timeoutSec, l.memoryMB AS memoryMB,
                   l.role AS iamRole, l.description AS description
            ORDER BY l.timeout DESC
        """,
    ),
    "lambda-deps": Query(
        name="Lambda Dependencies",
        description="Show what each Lambda reads/writes/streams from",
        category="lambda",
        cypher="""
            MATCH (l:Lambda)-[r]->(target)
            WHERE NOT target:Workflow AND NOT target:Layer AND NOT target:Logging
            RETURN l.name AS lambda, type(r) AS action,
                   target.name AS target, labels(target)[0] AS targetType,
                   coalesce(r.api, r.operation) AS permission,
                   r.description AS description
            ORDER BY l.name, type(r)
        """,
    ),
    "lambda-iam": Query(
        name="Lambda IAM Permissions",
        description="Infer IAM actions each Lambda needs from its relationships",
        category="lambda",
        cypher="""
            MATCH (l:Lambda)-[r]->(target)
            WHERE r.api IS NOT NULL OR r.operation IS NOT NULL
            RETURN l.name AS lambda, l.role AS iamRole,
                   type(r) AS action, coalesce(r.api, r.operation) AS permission,
                   target.name AS resource
            ORDER BY l.name
        """,
    ),
    # ---- Data Flow ----
    "writers": Query(
        name="DynamoDB Writers",
        description="Which Lambdas write to DynamoDB tables?",
        category="data",
        cypher="""
            MATCH (lambda:Lambda)-[r:WRITES_TO]->(table:Table)
            RETURN lambda.name AS lambda, table.name AS table,
                   r.operation AS operation, r.description AS description
            ORDER BY lambda.name, table.name
        """,
    ),
    "readers": Query(
        name="DynamoDB Readers",
        description="Which Lambdas read from DynamoDB tables?",
        category="data",
        cypher="""
            MATCH (lambda:Lambda)-[r:READS_FROM]->(table:Table)
            RETURN lambda.name AS lambda, table.name AS table,
                   r.operation AS operation, r.description AS description
            ORDER BY lambda.name, table.name
        """,
    ),
    "table-access": Query(
        name="Table Access Map",
        description="Full read/write access map for a specific table (use $name parameter)",
        category="data",
        cypher="""
            MATCH (lambda:Lambda)-[r]->(table:Table {name: $name})
            RETURN lambda.name AS lambda, type(r) AS access,
                   r.operation AS operation, r.description AS description
            ORDER BY type(r), lambda.name
        """,
    ),
    # ---- Event-Driven ----
    "triggers": Query(
        name="Event Triggers",
        description="All async/event-driven trigger chains",
        category="events",
        cypher="""
            MATCH (source)-[r:TRIGGERS|FORWARDS_TO|INDEXES_INTO]->(target)
            RETURN source.name AS source, type(r) AS relationship,
                   target.name AS target, r.description AS description
        """,
    ),
    "what-triggers": Query(
        name="What Triggers a Component?",
        description="Find what triggers a specific component (use $name parameter)",
        category="events",
        cypher="""
            MATCH (source)-[r]->(target {name: $name})
            RETURN source.name AS source, labels(source)[0] AS sourceType,
                   type(r) AS relationship, r.description AS description
        """,
    ),
    # ---- Workflow Tracing ----
    "workflow-components": Query(
        name="Workflow Components",
        description="List all components in a specific workflow (use $name parameter)",
        category="workflow",
        cypher="""
            MATCH (component)-[r:PART_OF]->(wf:Workflow {name: $name})
            RETURN component.name AS component, labels(component)[0] AS type,
                   r.role AS role, r.step AS step, r.description AS description
            ORDER BY r.step
        """,
    ),
    "chat-trace": Query(
        name="Chat Message Trace",
        description="Trace the full path of a chat message (multi-hop)",
        category="workflow",
        cypher="""
            MATCH path = (user:User)-[:CONNECTS_VIA]->(:API {protocol: 'WebSocket'})
                         -[:ROUTES_TO]->(:Lambda {name: 'chat-message'})
                         -[:STREAMS_FROM]->(:Model)
            RETURN [n IN nodes(path) | n.name] AS pathNodes,
                   [r IN relationships(path) | type(r)] AS pathRelationships
        """,
    ),
    "orphans": Query(
        name="Orphan Components",
        description="Components not part of any workflow (potential gaps)",
        category="workflow",
        cypher="""
            MATCH (n)
            WHERE NOT (n)-[:PART_OF]->(:Workflow) AND NOT n:Workflow AND NOT n:Logging
            RETURN labels(n)[0] AS type, n.name AS name, n.description AS description
        """,
    ),
    # ---- Security ----
    "auth-flow": Query(
        name="Authentication Flow",
        description="Trace the full authentication and authorization chain",
        category="security",
        cypher="""
            MATCH (n)-[r:AUTHENTICATES_WITH|ISSUES_TOKEN|AUTHORIZES|USES_SDK]->(m)
            RETURN n.name AS source, type(r) AS relationship,
                   m.name AS target, r.description AS description
        """,
    ),
    # ---- Cost / Config ----
    "models": Query(
        name="Bedrock Models",
        description="List all AI/ML models with pricing and usage",
        category="config",
        cypher="""
            MATCH (m:Model)
            OPTIONAL MATCH (l:Lambda)-[r:STREAMS_FROM|GENERATES_WITH]->(m)
            RETURN m.name AS model, m.modelId AS modelId,
                   m.pricing AS pricing, m.purpose AS purpose,
                   collect(l.name) AS usedBy
        """,
    ),
    "tables": Query(
        name="DynamoDB Tables",
        description="All DynamoDB tables with keys and config",
        category="config",
        cypher="""
            MATCH (t:Table)
            RETURN t.name AS name, t.tableName AS tableName,
                   t.hashKey AS hashKey, t.sortKey AS sortKey,
                   t.gsi AS gsi, t.ttl AS ttl,
                   t.description AS description
            ORDER BY t.name
        """,
    ),
    # ---- Observability / Root Cause Analysis ----
    "impact-path": Query(
        name="Impact Path",
        description="Trace all downstream components affected by a change (use $name parameter)",
        category="observability",
        cypher="""
            MATCH path = (source)-[*1..3]->(n {name: $name})
            WHERE NOT source:Workflow
            WITH source, length(path) AS depth,
                 [node IN nodes(path) | node.name] AS pathNodes,
                 [rel IN relationships(path) | type(rel)] AS pathRels
            RETURN source.name AS component, labels(source)[0] AS type,
                   depth, pathNodes, pathRels
            ORDER BY depth
        """,
    ),
    "root-cause-path": Query(
        name="Root Cause Path",
        description="Trace upstream dependencies to find potential root causes (use $name parameter)",
        category="observability",
        cypher="""
            MATCH path = (n {name: $name})-[*1..3]->(upstream)
            WHERE NOT upstream:Workflow
            WITH upstream, length(path) AS depth,
                 [node IN nodes(path) | node.name] AS pathNodes,
                 [rel IN relationships(path) | type(rel)] AS pathRels
            RETURN upstream.name AS component, labels(upstream)[0] AS type,
                   depth, pathNodes, pathRels
            ORDER BY depth
        """,
    ),
    "dependency-chain": Query(
        name="Full Dependency Chain",
        description="Get both upstream and downstream dependency chain for a component (use $name parameter)",
        category="observability",
        cypher="""
            MATCH (center {name: $name})
            OPTIONAL MATCH upPath = (up)-[*1..3]->(center)
            WHERE NOT up:Workflow
            OPTIONAL MATCH downPath = (center)-[*1..3]->(down)
            WHERE NOT down:Workflow
            WITH center,
                 collect(DISTINCT {name: up.name, type: labels(up)[0], direction: 'upstream'}) AS upDeps,
                 collect(DISTINCT {name: down.name, type: labels(down)[0], direction: 'downstream'}) AS downDeps
            RETURN center.name AS component, upDeps AS upstream, downDeps AS downstream
        """,
    ),
    "blast-radius": Query(
        name="Blast Radius",
        description="Calculate blast radius — how many components are affected by a failure (use $name parameter)",
        category="observability",
        cypher="""
            MATCH (center {name: $name})
            OPTIONAL MATCH path = (affected)-[*1..4]->(center)
            WHERE NOT affected:Workflow AND affected <> center
            WITH center, count(DISTINCT affected) AS downstreamCount,
                 collect(DISTINCT affected.name) AS affectedNames
            RETURN center.name AS component,
                   downstreamCount AS blastRadius,
                   affectedNames AS affectedComponents
        """,
    ),
}


def get_query(name: str) -> Query | None:
    """Get a query by name."""
    return QUERIES.get(name)


def list_queries(category: str | None = None) -> list[Query]:
    """List all queries, optionally filtered by category."""
    queries = list(QUERIES.values())
    if category:
        queries = [q for q in queries if q.category == category]
    return queries


def get_categories() -> list[str]:
    """Get unique query categories."""
    return sorted(set(q.category for q in QUERIES.values()))
