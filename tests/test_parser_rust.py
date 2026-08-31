"""Test Rust parser integration if available."""

import pytest

try:
    from velox._velox import parse_args, get_help_text, is_fast_path

    HAS_RUST = True
except ImportError:
    HAS_RUST = False
    pytest.skip("Rust extension not built", allow_module_level=True)


def test_rust_parse_simple():
    spec = {
        "name": "myapp",
        "version": "1.0.0",
        "about": "test",
        "commands": [
            {
                "name": "deploy",
                "about": "deploy it",
                "args": [
                    {"name": "env", "type": "str", "help": "env", "required": True, "default": None, "long": "--env", "short": None, "is_flag": False},
                    {"name": "retries", "type": "int", "help": "retries", "required": False, "default": "3", "long": "--retries", "short": None, "is_flag": False},
                    {"name": "dry_run", "type": "bool", "help": "dry", "required": False, "default": None, "long": "--dry-run", "short": None, "is_flag": True},
                ],
            }
        ],
    }
    result = parse_args(spec, ["myapp", "deploy", "--env", "prod"])
    assert result["command"] == "deploy"
    assert result["env"] == "prod"
    assert result["retries"] == "3" or result["retries"] == 3  # depending on parser string vs int


def test_rust_fast_path_help():
    spec = {
        "name": "myapp",
        "version": "1.0.0",
        "about": "test",
        "commands": [],
    }
    result = parse_args(spec, ["myapp", "--help"])
    assert result["_velox_fast_path"] is True
    assert "Usage" in result["_velox_output"] or "myapp" in result["_velox_output"].lower()


def test_rust_fast_path_version():
    spec = {
        "name": "myapp",
        "version": "2.0.1",
        "about": "test",
        "commands": [],
    }
    result = parse_args(spec, ["myapp", "--version"])
    assert result["_velox_fast_path"] is True
    assert "2.0.1" in result["_velox_output"]


def test_rust_help_text():
    spec = {
        "name": "demo",
        "version": "0.1.0",
        "about": "demo app",
        "commands": [
            {"name": "hello", "about": "say hello", "args": []},
        ],
    }
    txt = get_help_text(spec)
    assert "demo" in txt.lower()
    assert "hello" in txt.lower()


def test_is_fast_path():
    assert is_fast_path(["prog", "--help"]) is True
    assert is_fast_path(["prog", "--version"]) is True
    assert is_fast_path(["prog", "deploy"]) is False
