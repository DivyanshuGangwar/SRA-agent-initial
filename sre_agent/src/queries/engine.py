"""Query engine — executes architecture queries and returns structured results."""

from __future__ import annotations

from ..graph.connection import Neo4jConnection
from ..models import QueryResult
from .architecture import QUERIES, Query, get_categories, get_query, list_queries


class QueryEngine:
    """Executes pre-built or custom Cypher queries against Neo4j."""

    def __init__(self, connection: Neo4jConnection):
        self.conn = connection

    def run(self, query_name: str, parameters: dict | None = None) -> QueryResult:
        """Execute a named query from the query library.

        Args:
            query_name: Key from the QUERIES dict (e.g., 'deps', 'lambdas')
            parameters: Optional Cypher parameters (e.g., {'name': 'chat-message'})

        Returns:
            QueryResult with records or error
        """
        query = get_query(query_name)
        if not query:
            available = ", ".join(sorted(QUERIES.keys()))
            return QueryResult(
                query_name=query_name,
                description="Unknown query",
                error=f"Query '{query_name}' not found. Available: {available}",
            )

        return self._execute(query, parameters)

    def run_custom(self, cypher: str, description: str = "Custom query") -> QueryResult:
        """Execute a custom Cypher query.

        Args:
            cypher: Raw Cypher query string
            description: Human-readable description

        Returns:
            QueryResult with records or error
        """
        query = Query(name="custom", description=description, cypher=cypher)
        return self._execute(query)

    def _execute(self, query: Query, parameters: dict | None = None) -> QueryResult:
        """Execute a query and wrap results in a QueryResult."""
        try:
            records = self.conn.run_query(query.cypher, parameters)
            columns = list(records[0].keys()) if records else []
            return QueryResult(
                query_name=query.name,
                description=query.description,
                records=records,
                columns=columns,
            )
        except Exception as e:
            return QueryResult(
                query_name=query.name,
                description=query.description,
                error=str(e),
            )

    @staticmethod
    def available_queries(category: str | None = None) -> list[Query]:
        """List available pre-built queries."""
        return list_queries(category)

    @staticmethod
    def available_categories() -> list[str]:
        """List query categories."""
        return get_categories()
