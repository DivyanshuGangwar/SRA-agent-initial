"""Rich display helpers for SRE Agent CLI output."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from .models import GraphStats, QueryResult
from .queries.architecture import Query

console = Console()


def display_query_result(result: QueryResult) -> None:
    """Display a query result as a rich table."""
    if result.has_error:
        console.print(f"\n[bold red]✗ Error:[/bold red] {result.error}")
        return

    if result.is_empty:
        console.print(f"\n[yellow]No results for: {result.description}[/yellow]")
        return

    # Build table
    table = Table(
        title=f"  {result.query_name}",
        title_style="bold cyan",
        caption=f"{result.count} record{'s' if result.count != 1 else ''}",
        caption_style="dim",
        show_lines=True,
        padding=(0, 1),
    )

    for col in result.columns:
        style = _column_style(col)
        table.add_column(col, style=style, overflow="fold", max_width=80)

    for record in result.records:
        row = []
        for col in result.columns:
            val = record.get(col, "")
            row.append(_format_value(val))
        table.add_row(*row)

    console.print()
    console.print(table)


def display_graph_stats(stats: GraphStats) -> None:
    """Display graph statistics in a panel."""
    tree = Tree(
        f"[bold cyan]Graph Statistics[/bold cyan]  "
        f"({stats.total_nodes} nodes, {stats.total_relationships} relationships)"
    )

    # Node labels
    nodes_branch = tree.add("[bold green]Node Labels[/bold green]")
    for label, count in sorted(stats.node_labels.items(), key=lambda x: -x[1]):
        nodes_branch.add(f"[green]{label}[/green]: {count}")

    # Relationship types
    rels_branch = tree.add("[bold blue]Relationship Types[/bold blue]")
    for rel_type, count in sorted(stats.relationship_types.items(), key=lambda x: -x[1]):
        rels_branch.add(f"[blue]{rel_type}[/blue]: {count}")

    console.print()
    console.print(Panel(tree, border_style="cyan"))


def display_query_list(queries: list[Query], category: str | None = None) -> None:
    """Display available queries in a table."""
    title = "Available Queries"
    if category:
        title += f" — [{category}]"

    table = Table(title=title, title_style="bold cyan", show_lines=True, padding=(0, 1))
    table.add_column("Name", style="bold yellow", min_width=20)
    table.add_column("Category", style="dim")
    table.add_column("Description", style="white")

    for q in queries:
        needs_param = "$name" in q.cypher
        name_display = q.name
        if needs_param:
            name_display += " [dim](needs --name)[/dim]"
        table.add_row(name_display, q.category, q.description)

    console.print()
    console.print(table)


def display_banner() -> None:
    """Display the SRE Agent banner."""
    banner = Text()
    banner.append("SRE Agent", style="bold cyan")
    banner.append(" — ", style="dim")
    banner.append("Architecture Graph Intelligence", style="italic")
    console.print(Panel(banner, border_style="cyan", padding=(0, 2)))


def _column_style(col: str) -> str:
    """Choose a style based on column name."""
    col_lower = col.lower()
    if col_lower in ("name", "source", "lambda", "component"):
        return "bold yellow"
    if col_lower in ("type", "label", "relationship", "action", "access"):
        return "cyan"
    if col_lower in ("target", "targetname", "connectedto", "dependant", "resource"):
        return "green"
    if col_lower in ("description",):
        return "white"
    if col_lower in ("hops", "count", "step"):
        return "bold magenta"
    return ""


def _format_value(val) -> str:
    """Format a value for table display."""
    if val is None:
        return "[dim]—[/dim]"
    if isinstance(val, list):
        return ", ".join(str(v) for v in val)
    return str(val)
