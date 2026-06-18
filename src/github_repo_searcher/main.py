"""GitHub Repo SearcherCLI入口

Usage:
    uv run github-repo-searcher "find Python libraries for RAG"
"""

import asyncio
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .config.settings import settings
from .agents.workflow import SearchWorkflow

console = Console()


async def run_query(query: str) -> None:
    workflow = SearchWorkflow(settings)

    try:
        console.print(Panel(f"[bold cyan]Searching for:[/] {query}"))
        result = await workflow.run(query)

        table = Table(title="Recommendations", show_lines=True)
        table.add_column("#", style="dim", width=3)
        table.add_column("Repository", style="cyan", width=30)
        table.add_column("Stars", justify="right", width=8)
        table.add_column("Score", justify="right", width=6)
        table.add_column("Reason", style="green", width=50)

        for i, rec in enumerate(result.recommendations, 1):
            table.add_row(
                str(i),
                rec.repo.full_name,
                str(rec.repo.watchers),
                f"{rec.score:.0f}",
                rec.reason,
            )

        console.print(table)
        console.print(
            Panel(
                f"\n[dim]Evaluated {result.total_candidates} candidates[/]",
                title="Summary",
            )
        )

    finally:
        await workflow.close()


def app() -> None:
    if len(sys.argv) < 2:
        console.print("[red]Usage:[/] github-repo-searcher <query>")
        console.print(
            "[dim]Example: github-repo-searcher 'find Python libraries for RAG'[/]"
        )
        sys.exit(1)

    query = " ".join(sys.argv[1:])
    asyncio.run(run_query(query))


if __name__ == "__main__":
    app()
