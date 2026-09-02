"""
VeloxCLI - High-Performance, Zero-Overhead Python CLI Framework Powered by Rust.

Public API mirrors Typer/Rich ergonomics but delegates to Rust core.
"""

from __future__ import annotations

from velox._types import Option
from velox.cli import Velox
from velox.config import Config
from velox.style import Colors, Preset, Style
from velox.ui.progress import Progress
from velox.ui.table import Table

try:
    from velox._velox import __version__ as __rust_version__
except ImportError:
    __rust_version__ = "0.0.0-pure-python"

__version__ = "1.0.0"
__all__ = [
    "Velox",
    "Option",
    "Progress",
    "Table",
    "Config",
    "Style",
    "Colors",
    "Preset",
    "__version__",
]
