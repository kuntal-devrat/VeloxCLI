"""Multi-source configuration merging: CLI > Env > File > Defaults (Rust-accelerated)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional


def _try_rust_resolve(
    app_name: str, defaults: Dict[str, Any], cli_overrides: Dict[str, Any]
) -> Optional[Dict[str, str]]:
    try:
        from velox._velox import resolve_config

        result = resolve_config(app_name, defaults, cli_overrides)
        return dict(result)
    except ImportError:
        return None
    except Exception:
        return None


def _discover_config_file(app_name: str) -> Optional[Path]:
    candidates = [
        f".{app_name.lower()}.toml",
        f".{app_name.lower()}.json",
        ".velox.toml",
        ".velox.json",
        "velox.toml",
        "velox.json",
    ]
    cur = Path.cwd()
    for parent in [cur, *cur.parents]:
        for cand in candidates:
            p = parent / cand
            if p.exists():
                return p
    home = Path.home()
    for cand in candidates:
        p = home / cand
        if p.exists():
            return p
    return None


def _load_file(path: Path) -> Dict[str, str]:
    try:
        if path.suffix == ".toml":
            import tomllib  # Python 3.11+

            with open(path, "rb") as f:
                data = tomllib.load(f)
            return _flatten_dict(data)
        elif path.suffix == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return _flatten_dict(data)
    except Exception:
        pass
    return {}


def _flatten_dict(d: Dict[str, Any], prefix: str = "") -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in d.items():
        new_key = f"{prefix}_{k}" if prefix else k
        if isinstance(v, dict):
            from typing import cast

            out.update(_flatten_dict(cast(Dict[str, Any], v), new_key))
        else:
            out[new_key.lower()] = str(v)
    return out


def _load_env(app_name: str) -> Dict[str, str]:
    prefix = f"VELOX_{app_name.upper()}_"
    out: Dict[str, str] = {}
    for k, v in os.environ.items():
        if k.startswith(prefix):
            out[k[len(prefix) :].lower()] = v
        elif k.startswith("VELOX_") and not app_name:
            out[k[6:].lower()] = v
    return out


class Config:
    """Hierarchical config resolver."""

    def __init__(self, app_name: str, defaults: Optional[Dict[str, Any]] = None) -> None:
        self.app_name = app_name
        self.defaults = {k.lower(): str(v) for k, v in (defaults or {}).items()}

    def resolve(self, cli_overrides: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        cli = {k.lower(): str(v) for k, v in (cli_overrides or {}).items() if v is not None}
        # Try Rust fast path
        rust = _try_rust_resolve(self.app_name, self.defaults, cli)
        if rust is not None:
            return rust

        # Pure Python fallback
        merged: Dict[str, str] = {}
        merged.update(self.defaults)
        cfg_path = _discover_config_file(self.app_name)
        if cfg_path:
            merged.update(_load_file(cfg_path))
        merged.update(_load_env(self.app_name))
        merged.update(cli)
        return merged

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self.resolve().get(key.lower(), default)
