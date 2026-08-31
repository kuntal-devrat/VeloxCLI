"""Rich table + progress — for benchmarking vs VeloxCLI Rust UI."""
from rich.console import Console
from rich.table import Table
from rich.progress import Progress

console = Console()


def test_table():
    table = Table(title="Cluster Status")
    table.add_column("Service")
    table.add_column("Status")
    table.add_column("Replicas")
    table.add_row("api-gateway", "live", "3/3")
    console.print(table)


def test_progress():
    with Progress() as progress:
        task = progress.add_task("Uploading...", total=100)
        for _ in range(100):
            progress.update(task, advance=1)


if __name__ == "__main__":
    test_table()
