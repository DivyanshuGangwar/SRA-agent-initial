"""Graph loader — reads Cypher scripts and loads them into Neo4j."""

from __future__ import annotations

import re
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .connection import Neo4jConnection

console = Console()


class GraphLoader:
    """Loads architecture graph from Cypher scripts into Neo4j."""

    def __init__(self, connection: Neo4jConnection):
        self.conn = connection

    def parse_cypher_file(self, file_path: str | Path) -> list[str]:
        """Parse a .cypher file into individual executable statements.

        Handles two formats:
        1. Semicolon-delimited statements
        2. Consecutive CREATE/MATCH blocks without semicolons (our architecture_graph.cypher)

        Strategy: Strip comments, then split on top-level CREATE/MATCH keywords
        that start at the beginning of a line, grouping MATCH...CREATE blocks together.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Cypher file not found: {path}")

        content = path.read_text(encoding="utf-8")

        # Remove single-line comments (lines starting with //)
        lines = []
        for line in content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("//"):
                continue
            lines.append(line)

        cleaned = "\n".join(lines)

        # If the file uses semicolons, split on those first
        if ";" in cleaned:
            # Check if semicolons are meaningful delimiters
            semi_parts = cleaned.split(";")
            semi_statements = [s.strip() for s in semi_parts if s.strip() and len(s.strip()) > 5]
            # If semicolons produced multiple valid statements, use them
            # But each statement might still contain multiple CREATE/MATCH blocks
            # So we further split each one
            all_statements = []
            for part in semi_statements:
                all_statements.extend(self._split_cypher_blocks(part))
            if all_statements:
                return all_statements

        # No semicolons or they didn't help — split on top-level keywords
        return self._split_cypher_blocks(cleaned)

    def _split_cypher_blocks(self, text: str) -> list[str]:
        """Split Cypher text into individual executable blocks.

        Groups MATCH...CREATE as one statement, standalone CREATE as another.
        Splits when a new top-level CREATE or MATCH appears after a completed block.
        """
        lines = text.split("\n")
        statements = []
        current_block = []
        in_match_block = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            # Detect top-level keywords (not indented, starting with CREATE or MATCH)
            is_top_create = re.match(r'^CREATE\s', stripped) and not line.startswith(' ') and not line.startswith('\t')
            is_top_match = re.match(r'^MATCH\s', stripped) and not line.startswith(' ') and not line.startswith('\t')

            if is_top_match:
                # Starting a new MATCH block — flush any existing block
                if current_block:
                    stmt = "\n".join(current_block).strip()
                    if stmt:
                        statements.append(stmt)
                current_block = [stripped]
                in_match_block = True
            elif is_top_create:
                if in_match_block:
                    # CREATE after MATCH — they belong together
                    current_block.append(stripped)
                    # Check if this is the last CREATE in the MATCH block
                    # We'll flush when we hit the next top-level MATCH or standalone CREATE
                else:
                    # Standalone CREATE — flush previous and start new
                    if current_block:
                        stmt = "\n".join(current_block).strip()
                        if stmt:
                            statements.append(stmt)
                    current_block = [stripped]
                    in_match_block = False
            else:
                # Continuation line (properties, closing parens, etc.)
                current_block.append(stripped)

        # Flush last block
        if current_block:
            stmt = "\n".join(current_block).strip()
            if stmt:
                statements.append(stmt)

        return [s for s in statements if len(s) > 5]

    def clear_graph(self) -> int:
        """Delete all nodes and relationships from the database.

        Returns the number of nodes deleted.
        """
        console.print("[yellow]⚠ Clearing all existing graph data...[/yellow]")
        result = self.conn.run_query("MATCH (n) DETACH DELETE n RETURN count(n) AS deleted")
        deleted = result[0]["deleted"] if result else 0
        console.print(f"[green]✓ Cleared {deleted} nodes[/green]")
        return deleted

    def load_cypher_file(
        self,
        file_path: str | Path,
        clear_first: bool = True,
    ) -> dict:
        """Load a complete Cypher file into Neo4j.

        Args:
            file_path: Path to the .cypher file
            clear_first: Whether to clear the graph before loading

        Returns:
            Stats dict with counts of statements executed, errors, etc.
        """
        statements = self.parse_cypher_file(file_path)
        stats = {"total": len(statements), "success": 0, "errors": 0, "error_details": []}

        if clear_first:
            self.clear_graph()

        console.print(f"\n[bold]Loading {stats['total']} Cypher statements...[/bold]")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Loading graph...", total=stats["total"])

            for i, statement in enumerate(statements, 1):
                # Extract a short description from the statement
                desc = self._describe_statement(statement)
                progress.update(task, description=f"[{i}/{stats['total']}] {desc}")

                try:
                    self.conn.run_write(statement)
                    stats["success"] += 1
                except Exception as e:
                    stats["errors"] += 1
                    stats["error_details"].append(
                        {"index": i, "error": str(e), "statement": statement[:200]}
                    )
                    console.print(f"\n[red]✗ Statement {i} failed: {e}[/red]")

                progress.advance(task)

        # Print summary
        console.print(f"\n[bold green]✓ Loaded {stats['success']}/{stats['total']} statements[/bold green]")
        if stats["errors"]:
            console.print(f"[bold red]✗ {stats['errors']} errors[/bold red]")

        return stats

    def verify_graph(self) -> dict:
        """Verify the loaded graph by counting nodes and relationships."""
        node_counts = self.conn.run_query(
            """
            MATCH (n)
            WITH labels(n)[0] AS label, count(n) AS count
            RETURN label, count
            ORDER BY count DESC
            """
        )

        rel_counts = self.conn.run_query(
            """
            MATCH ()-[r]->()
            WITH type(r) AS relType, count(r) AS count
            RETURN relType, count
            ORDER BY count DESC
            """
        )

        total_nodes = sum(r["count"] for r in node_counts)
        total_rels = sum(r["count"] for r in rel_counts)

        return {
            "total_nodes": total_nodes,
            "total_relationships": total_rels,
            "node_labels": {r["label"]: r["count"] for r in node_counts},
            "relationship_types": {r["relType"]: r["count"] for r in rel_counts},
        }

    def _describe_statement(self, statement: str) -> str:
        """Extract a short description from a Cypher statement."""
        statement = statement.strip()

        # Match CREATE (var:Label {name: 'xxx', ...})
        match = re.search(r"CREATE\s+\(\w+:(\w+)\s+\{[^}]*name:\s*'([^']+)'", statement)
        if match:
            return f"CREATE {match.group(1)}: {match.group(2)}"

        # Match relationship creation
        match = re.search(r"CREATE\s+\([^)]+\)-\[:(\w+)", statement)
        if match:
            return f"CREATE relationship: {match.group(1)}"

        # Match MATCH ... CREATE
        if statement.startswith("MATCH"):
            match = re.search(r"\[:(\w+)", statement)
            if match:
                return f"MATCH+CREATE: {match.group(1)}"
            return "MATCH+CREATE block"

        return statement[:60]
