"""Support `python -m velox.run --help` for hyperfine benchmark per CLAUDE.md."""

from velox import Velox

app = Velox(name="velox", version="1.0.0", help="VeloxCLI demo app for benchmarking")


@app.command()
def hello(name: str = "world") -> None:
    """Say hello."""
    print(f"hello {name}")


if __name__ == "__main__":
    app.run()
