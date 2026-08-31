"""Table – Rust-accelerated rendering with crossterm/ratatui primitives."""

from __future__ import annotations

from typing import List, Optional


class Table:
    """High-performance table rendering. Delegates to Rust if available."""

    def __init__(
        self, title: Optional[str] = None, show_header: bool = True, show_lines: bool = False
    ) -> None:
        self.title = title
        self.show_header = show_header
        self.show_lines = show_lines
        self._headers: List[str] = []
        self._rows: List[List[str]] = []

    def add_column(self, header: str, **kwargs: object) -> None:
        self._headers.append(str(header))

    def add_row(self, *cells: object) -> None:
        self._rows.append([str(c) for c in cells])

    def render(self) -> str:
        """Return rendered table as string (for testing / non-interactive)."""
        try:
            from velox._velox import render_table_py

            result: str = render_table_py(self._headers, self._rows, self.title)
            return result
        except ImportError:
            pass
        except Exception:
            pass
        # Fallback
        return self._fallback_render()

    def _fallback_render(self) -> str:
        # Simple ASCII fallback
        if not self._headers and not self._rows:
            return ""
        col_count = max(len(self._headers), max((len(r) for r in self._rows), default=0))
        widths = [0] * col_count
        for i, h in enumerate(self._headers):
            widths[i] = max(widths[i], len(h))
        for row in self._rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(cell))

        lines: List[str] = []
        if self.title:
            lines.append(self.title)
            lines.append("-" * len(self.title))

        # Header
        if self._headers:
            header_line = " | ".join(h.ljust(widths[i]) for i, h in enumerate(self._headers))
            lines.append(header_line)
            lines.append("-+-".join("-" * widths[i] for i in range(len(self._headers))))

        for row in self._rows:
            line = " | ".join(
                (row[i] if i < len(row) else "").ljust(widths[i]) for i in range(col_count)
            )
            lines.append(line)
        return "\n".join(lines)

    def print(self) -> None:
        """Print to stdout using Rust background thread if available, else fallback."""
        try:
            from velox._velox import create_ui_engine

            handle = create_ui_engine()
            handle.send_render_table(self._headers, self._rows, self.title)
            handle.shutdown()
            return
        except ImportError:
            pass
        except Exception:
            pass
        print(self.render())

    def __str__(self) -> str:
        return self.render()
