"""Query module — pre-built architecture queries."""

from .architecture import (
    QUERIES,
    Query,
    get_categories,
    get_query,
    list_queries,
)

__all__ = ["QUERIES", "Query", "get_query", "list_queries", "get_categories"]
