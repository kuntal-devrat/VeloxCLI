"""Test the PRD example: deployer app with Progress."""

from velox import Velox, Option, Progress, Table
import io
from contextlib import redirect_stdout, redirect_stderr
import sys


def test_prd_example():
    app = Velox(name="deployer", version="1.0.0")

    @app.command()
    def production_push(
        env: str = Option(..., help="Target cluster environment"),
        retries: int = Option(3, help="Max retries on timeout"),
        dry_run: bool = Option(False, "--dry-run", help="Simulate execution"),
    ) -> None:
        """Safely deploys microservices to production infrastructure clusters."""
        with Progress() as p:
            task = p.add_task("Uploading assets...", total=3)
            for i in range(3):
                p.update(task, advance=1)
        print(f"Successfully deployed to {env}")

    f = io.StringIO()
    with redirect_stdout(f):
        app.run(argv=["deployer", "production_push", "--env", "prod"])
    out = f.getvalue()
    assert "Successfully deployed to prod" in out

    # Test help fast path for this app
    f = io.StringIO()
    try:
        with redirect_stdout(f):
            app.run(argv=["deployer", "--help"])
    except SystemExit as e:
        assert e.code == 0
    assert "deployer" in f.getvalue().lower()


def test_graceful_error_no_traceback(capsys):
    app = Velox(name="myapp", version="1.0.0")

    @app.command()
    def failing_cmd(value: str = Option(..., help="value")) -> None:
        raise ValueError("runtime failure example")

    import pytest

    with pytest.raises(SystemExit) as exc:
        app.run(argv=["myapp", "failing_cmd", "--value", "x"])
    # Should be exit 1 for runtime failure, not 2, and without traceback
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "runtime failure" in err
    assert "Traceback" not in err
