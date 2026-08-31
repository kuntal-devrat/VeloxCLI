"""Test shell completion generation."""

import sys
import subprocess


def test_completion_via_velox_cli():
    from velox import Velox

    app = Velox(name="demo", version="1.0.0")

    @app.command()
    def hello(name: str = "world") -> None:
        print(name)

    # Test generation for each shell via direct Rust or fallback
    for shell in ["bash", "zsh", "fish", "powershell", "elvish"]:
        try:
            from velox._velox import generate_completion

            out = generate_completion(shell, "demo", "1.0.0")
            assert len(out) > 20
            assert "demo" in out.lower() or shell in out.lower() or "completion" in out.lower()
        except ImportError:
            # Fallback path: check Velox handles it via print + exit
            import io
            from contextlib import redirect_stdout
            import pytest

            f = io.StringIO()
            with redirect_stdout(f):
                try:
                    app.run(argv=["demo", "complete", "generate", "--shell", shell])
                except SystemExit as e:
                    assert e.code == 0
            out = f.getvalue()
            assert len(out) > 10


def test_completion_invalid_shell():
    try:
        from velox._velox import generate_completion

        import pytest

        with pytest.raises(Exception):
            generate_completion("invalidshell", "demo", "1.0.0")
    except ImportError:
        pass
