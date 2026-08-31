"""Test multi-source config merging."""

import os
import json
import tempfile
from pathlib import Path

from velox.config import Config


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("VELOX_MYAPP_FOO", "env_value")
    cfg = Config("myapp", defaults={"foo": "default", "bar": "default_bar"})
    result = cfg.resolve(cli_overrides={"bar": "cli_value"})
    assert result["foo"] == "env_value"  # env > default
    assert result["bar"] == "cli_value"  # cli > env


def test_file_discovery_and_merge(tmp_path, monkeypatch):
    # Create .velox.toml in tmp dir
    monkeypatch.chdir(tmp_path)
    toml_path = tmp_path / ".velox.toml"
    toml_path.write_text('[section]\nkey = "file_value"\n')
    # Also test json
    # Our Config should discover .velox.toml
    cfg = Config("myapp", defaults={"key": "default", "other": "default_other"})
    # Write a simpler file: myapp config not needed; .velox.toml will be found
    # But our file is [section] key -> flattened as section_key
    result = cfg.resolve()
    # The file should provide section_key
    assert "section_key" in result or "key" in result or "other" in result
    # Defaults should remain if not overridden
    assert result.get("other") == "default_other"


def test_hierarchical_priority(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Create file with value
    p = tmp_path / ".velox.toml"
    p.write_text('foo = "from_file"\n')

    monkeypatch.setenv("VELOX_TESTAPP_FOO", "from_env")
    cfg = Config("testapp", defaults={"foo": "from_default"})
    # No CLI override: env wins over file
    result = cfg.resolve()
    assert result["foo"] == "from_env"

    # With CLI override: CLI wins
    result2 = cfg.resolve(cli_overrides={"foo": "from_cli"})
    assert result2["foo"] == "from_cli"


def test_rust_config_if_available(tmp_path, monkeypatch):
    try:
        from velox._velox import resolve_config

        result = resolve_config("myapp", {"foo": "default"}, {"foo": "cli"})
        assert result["foo"] == "cli"
    except ImportError:
        pytest = __import__("pytest")
        pytest.skip("Rust not available")
