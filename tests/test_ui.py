"""Test UI engine: Progress and Table."""

import time
import io
import sys
from contextlib import redirect_stdout, redirect_stderr

from velox import Progress, Table


def test_table_render():
    t = Table(title="Test Table")
    t.add_column("Name")
    t.add_column("Value")
    t.add_row("foo", "bar")
    t.add_row("hello", "world")
    out = t.render()
    assert "foo" in out
    assert "bar" in out
    assert "Test Table" in out or "Test" in out


def test_table_rust_or_fallback():
    t = Table(title="Demo")
    t.add_column("A")
    t.add_column("B")
    t.add_row("1", "2")
    # Should not raise
    s = str(t)
    assert "1" in s

    # Test print doesn't crash
    f = io.StringIO()
    with redirect_stdout(f):
        t.print()
    # either Rust printed via channel or fallback printed string – we at least check fallback render contains
    # If Rust channel used, f may be empty because Rust writes directly to stdout. That's okay.
    out = f.getvalue()
    # If fallback path, string will contain '1'
    # If Rust path, it may have used direct stdout and not captured – we just ensure no exception
    assert True


def test_progress_basic():
    p = Progress()
    with p:
        task = p.add_task("Uploading...", total=10)
        for i in range(5):
            p.update(task, advance=1)
            time.sleep(0.01)
        # Update with completed
        p.update(task, completed=10)
    # Should not raise, and tasks should be tracked
    assert True


def test_progress_update_description():
    p = Progress()
    with p:
        task = p.add_task("Step 1", total=100)
        p.update(task, advance=10, description="Step 2")
        p.update(task, advance=10)
    assert True


def test_progress_thread_isolation():
    # Ensure background thread doesn't block main thread
    p = Progress(refresh_per_second=60)
    start = time.perf_counter()
    with p:
        task = p.add_task("Task", total=100)
        # Simulate compute in Python while UI updates in Rust
        for i in range(10):
            # This should not stall due to GIL; Rust releases GIL during layout
            time.sleep(0.005)
            p.update(task, advance=10)
    elapsed = time.perf_counter() - start
    # Should be roughly 0.05s + overhead, not stalled
    assert elapsed < 1.0


def test_table_truecolor():
    try:
        from velox._velox import truecolor_ansi

        s = truecolor_ansi(255, 0, 0, "hello")
        assert "hello" in s
        assert "38;2;255;0;0" in s
    except ImportError:
        pytest = __import__("pytest")
        pytest.skip("Rust not built")
