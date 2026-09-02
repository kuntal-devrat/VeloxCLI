"""
Backward compat — re-export presets from style.
`from velox.presets import TablePreset` etc.
"""

from velox.style import Colors, Preset, Style

__all__ = ["Colors", "Style", "Preset"]
