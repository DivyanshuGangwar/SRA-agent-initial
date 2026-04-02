"""Neo4j connection manager for SRE Agent."""

from __future__ import annotations

import os
from contextlib import contextmanager

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


class Neo4jConnection:
    """Manages Neo4j Aura database connections."""

    def __init__(
        self,
        uri: str | None = None,
        username: str | None = None,
        password: str | None = None,
    ):
        self.uri = uri or os.environ.get("NEO4J_URI", "")
        self.username = username or os.environ.get("NEO4J_USERNAME", "neo4j")
        self.password = password or os.environ.get("NEO4J_PASSWORD", "")

        if not self.uri or not self.password:
            raise ValueError(
                "NEO4J_URI and NEO4J_PASSWORD must be set. "
                "Copy .env.example to .env and fill in your Neo4j Aura credentials."
            )

        self._driver = GraphDatabase.driver(
            self.uri, auth=(self.username, self.password)
        )

    def verify(self) -> bool:
        """Verify the connection is working."""
        try:
            self._driver.verify_connectivity()
            return True
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Neo4j: {e}") from e

    @contextmanager
    def session(self):
        """Context manager for a Neo4j session."""
        session = self._driver.session()
        try:
            yield session
        finally:
            session.close()

    def run_query(self, query: str, parameters: dict | None = None) -> list[dict]:
        """Execute a Cypher query and return results as list of dicts."""
        with self.session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def run_write(self, query: str, parameters: dict | None = None) -> None:
        """Execute a write Cypher query."""
        with self.session() as session:
            session.run(query, parameters or {})

    def close(self):
        """Close the driver connection."""
        self._driver.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
