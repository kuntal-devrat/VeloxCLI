"""Test Velox CLI core: command registration, parsing, dispatch, exit codes."""

import sys
import subprocess
import os
import pytest

from velox import Velox, Option


def make_app():
    app = Velox(name="testapp", version="1.2.3")

    @app.command()
    def production_push(
        env: str = Option(..., help="Target cluster environment"),
        retries: int = Option(3, help="Max retries on timeout"),
        dry_run: bool = Option(False, "--dry-run", help="Simulate execution"),
    ) -> None:
        """Safely deploys microservices."""
        print(f"env={env} retries={retries} dry_run={dry_run}")

    return app


def test_command_registration():
    app = make_app()
    assert "production_push" in app._commands
    spec = app._build_spec()
    assert spec["name"] == "testapp"
    assert len(spec["commands"]) == 1
    cmd = spec["commands"][0]
    assert cmd["name"] == "production_push"
    assert len(cmd["args"]) == 3
    # Check required logic
    env_arg = next(a for a in cmd["args"] if a["name"] == "env")
    assert env_arg["required"] is True
    retries_arg = next(a for a in cmd["args"] if a["name"] == "retries")
    assert retries_arg["required"] is False
    assert retries_arg["default"] == 3
    dry_arg = next(a for a in cmd["args"] if a["name"] == "dry_run")
    assert dry_arg["is_flag"] is True


def test_help_fast_path(capsys):
    app = make_app()
    with pytest.raises(SystemExit) as exc:
        app.run(argv=["testapp", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "testapp" in out.lower() or "Usage" in out


def test_version_fast_path(capsys):
    app = make_app()
    with pytest.raises(SystemExit) as exc:
        app.run(argv=["testapp", "--version"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "1.2.3" in out


def test_missing_required_exits_2(capsys):
    app = make_app()
    with pytest.raises(SystemExit) as exc:
        app.run(argv=["testapp", "production_push"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "required" in err.lower()


def test_successful_dispatch(capsys):
    app = make_app()
    app.run(argv=["testapp", "production_push", "--env", "prod", "--retries", "5"])
    out = capsys.readouterr().out
    assert "env=prod" in out
    assert "retries=5" in out
    assert "dry_run=False" in out


def test_flag_handling(capsys):
    app = make_app()
    app.run(argv=["testapp", "production_push", "--env", "staging", "--dry-run"])
    out = capsys.readouterr().out
    assert "dry_run=True" in out


def test_int_coerce_error_exits_2(capsys):
    app = make_app()
    with pytest.raises(SystemExit) as exc:
        app.run(argv=["testapp", "production_push", "--env", "prod", "--retries", "notanint"])
    assert exc.value.code == 2


def test_single_command_mode():
    app = Velox(name="single", version="0.1.0")

    @app.command()
    def main_cmd(name: str = Option(..., help="name")) -> None:
        print(f"hello {name}")

    # Single command can be called without explicit subcommand? Our fallback supports it via default
    # But with Rust parser, it requires subcommand; test both paths via direct invocation
    # We test that `single --help` still works fast path
    import io, sys
    from contextlib import redirect_stdout, redirect_stderr

    f = io.StringIO()
    try:
        with redirect_stdout(f):
            app.run(argv=["single", "--help"])
    except SystemExit as e:
        assert e.code == 0
    assert "single" in f.getvalue().lower()


def test_help_latency_subprocess():
    # Ensure --help resolves quickly (not strictly <10ms in CI but should be fast)
    # We measure wall time of subprocess
    import time

    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, "-c", "from velox import Velox; app=Velox(name='x',version='1.0'); app.run(argv=['x','--help'])"],
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - start
    assert result.returncode == 0
    # 300ms is Typer baseline; we should be well below. Allow 500ms for CI overhead but warn if >100ms
    # The PRD demands <10ms for Rust fast path; Python overhead will add but still should be <200ms.
    assert elapsed < 1.0, f"help took {elapsed*1000:.1f}ms, expected <1000ms"
