"""SRE Agent CLI — Architecture graph intelligence."""

from __future__ import annotations

import click
from rich.console import Console

from .display import display_banner, display_graph_stats, display_query_list, display_query_result
from .graph import GraphLoader, Neo4jConnection
from .models import GraphStats, QueryResult
from .queries import get_categories, get_query, list_queries
from .queries.engine import QueryEngine

console = Console()


def _get_connection() -> Neo4jConnection:
    """Create and verify a Neo4j connection."""
    try:
        conn = Neo4jConnection()
        conn.verify()
        console.print("[green]✓ Connected to Neo4j[/green]")
        return conn
    except Exception as e:
        console.print(f"[bold red]✗ Connection failed:[/bold red] {e}")
        raise SystemExit(1)


@click.group()
@click.version_option(version="0.1.0")
def main():
    """SRE Agent — Architecture graph intelligence powered by Neo4j."""
    pass


@main.command()
@click.argument("cypher_file", type=click.Path(exists=True))
@click.option("--no-clear", is_flag=True, help="Don't clear existing data before loading")
def load(cypher_file: str, no_clear: bool):
    """Load architecture graph from a Cypher file into Neo4j."""
    display_banner()
    conn = _get_connection()
    loader = GraphLoader(conn)

    stats = loader.load_cypher_file(cypher_file, clear_first=not no_clear)

    # Verify
    verification = loader.verify_graph()
    graph_stats = GraphStats(**verification)
    display_graph_stats(graph_stats)

    conn.close()


@main.command()
def verify():
    """Verify the graph and show statistics."""
    display_banner()
    conn = _get_connection()
    loader = GraphLoader(conn)

    verification = loader.verify_graph()
    graph_stats = GraphStats(**verification)
    display_graph_stats(graph_stats)

    conn.close()


@main.command("list")
@click.option("--category", "-c", help="Filter by category")
def list_cmd(category: str | None):
    """List available pre-built queries."""
    display_banner()
    queries = list_queries(category)
    if not queries:
        console.print(f"[yellow]No queries found for category: {category}[/yellow]")
        categories = get_categories()
        console.print(f"[dim]Available categories: {', '.join(categories)}[/dim]")
        return

    display_query_list(queries, category)


@main.command()
@click.argument("query_name")
@click.option("--name", "-n", help="Component name parameter (for queries that need $name)")
def query(query_name: str, name: str | None):
    """Run a pre-built architecture query."""
    display_banner()

    # Check if query exists
    q = get_query(query_name)
    if not q:
        console.print(f"[red]Unknown query: {query_name}[/red]")
        console.print("[dim]Run 'sre-agent list' to see available queries[/dim]")
        raise SystemExit(1)

    # Check if query needs $name parameter
    params = {}
    if "$name" in q.cypher:
        if not name:
            console.print(f"[red]Query '{query_name}' requires --name parameter[/red]")
            console.print(f"[dim]{q.description}[/dim]")
            raise SystemExit(1)
        params["name"] = name

    conn = _get_connection()
    engine = QueryEngine(conn)

    result = engine.run(query_name, params if params else None)
    display_query_result(result)

    conn.close()


@main.command()
@click.argument("cypher")
def run(cypher: str):
    """Run a custom Cypher query."""
    display_banner()
    conn = _get_connection()
    engine = QueryEngine(conn)

    result = engine.run_custom(cypher)
    display_query_result(result)

    conn.close()


@main.command()
@click.option("--host", default="0.0.0.0", help="Host to bind to")
@click.option("--port", "-p", default=8050, help="Port to listen on")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development")
def ui(host: str, port: int, reload: bool):
    """Launch the interactive web visualization UI."""
    import uvicorn

    display_banner()
    console.print(f"\n[bold cyan]Starting SRE Agent UI...[/bold cyan]")
    console.print(f"[green]➜ http://localhost:{port}[/green]\n")

    uvicorn.run(
        "src.server:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    main()
