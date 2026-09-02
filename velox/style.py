"""
velox.style — built-in colors, presets, and helpers.

Like Rich's console markup but zero-cost: all ANSI truecolor math lives in Rust,
Python just calls helpers. Simple 1-liners instead of manual C['c'] dicts.

Usage:
    from velox.style import Colors, Style, Preset

    print(Style.success("✔ Done"))
    print(Colors.cyan("hello", bold=True))
    table = Preset.table_cluster(rows)
    with Preset.progress("Deploying...") as p:
        ...
"""

from __future__ import annotations

from typing import Any, List

# --- Truecolor ANSI (Rust does same math, here for Python fallback) ---


class Colors:
    """Truecolor palette — same values as Rust `src/ui/*` for parity."""

    CYAN = "\x1b[38;2;6;182;212m"
    BLUE = "\x1b[38;2;59;130;246m"
    DIM = "\x1b[38;2;100;116;139m"
    GREEN = "\x1b[38;2;34;197;94m"
    ORANGE = "\x1b[38;2;249;115;22m"
    YELLOW = "\x1b[38;2;234;179;8m"
    RED = "\x1b[38;2;248;113;113m"
    WHITE = "\x1b[38;2;241;245;249m"
    RESET = "\x1b[0m"
    BOLD = "\x1b[1m"
    DIM_CODE = "\x1b[2m"
    UNDERLINE = "\x1b[4m"

    @staticmethod
    def wrap(text: str, color: str = "", bold: bool = False, dim: bool = False) -> str:
        prefix = ""
        if bold:
            prefix += Colors.BOLD
        if dim:
            prefix += Colors.DIM_CODE
        if color:
            prefix += color
        return f"{prefix}{text}{Colors.RESET}" if prefix else text

    @staticmethod
    def cyan(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.CYAN, bold=bold)

    @staticmethod
    def blue(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.BLUE, bold=bold)

    @staticmethod
    def green(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.GREEN, bold=bold)

    @staticmethod
    def orange(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.ORANGE, bold=bold)

    @staticmethod
    def yellow(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.YELLOW, bold=bold)

    @staticmethod
    def red(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.RED, bold=bold)

    @staticmethod
    def dim(text: str) -> str:
        return Colors.wrap(text, Colors.DIM)

    @staticmethod
    def white(text: str, bold: bool = False) -> str:
        return Colors.wrap(text, Colors.WHITE, bold=bold)


class Style:
    """Semantic helpers — like Rich's [success]/[warning] presets."""

    @staticmethod
    def success(text: str) -> str:
        return Colors.wrap(f"✔ {text}", Colors.GREEN, bold=True)

    @staticmethod
    def warning(text: str) -> str:
        return Colors.wrap(f"⚠ {text}", Colors.YELLOW, bold=True)

    @staticmethod
    def error(text: str) -> str:
        return Colors.wrap(f"✘ {text}", Colors.RED, bold=True)

    @staticmethod
    def info(text: str) -> str:
        return Colors.wrap(text, Colors.BLUE)

    @staticmethod
    def dim(text: str) -> str:
        return Colors.dim(text)

    @staticmethod
    def bold(text: str) -> str:
        return Colors.wrap(text, bold=True)

    @staticmethod
    def highlight(text: str) -> str:
        # orange on dim bg — used for code spans
        return f"\x1b[38;2;249;115;22m\x1b[48;2;30;41;59m {text} \x1b[0m"

    @staticmethod
    def banner(title: str, subtitle: str = "Fast-path <10ms · 60 FPS GIL-free · <15 MB RSS") -> str:
        c, b, d = Colors.CYAN, Colors.BOLD, Colors.DIM
        rst = Colors.RESET
        # 58 wide box, same as ultimate_showcase Next
        bw = 58
        top = f"{c}{b}┌─ {title} {'─' * (bw - 4 - len(title))}┐{rst}"
        mid = f"{c}│{rst}  {Colors.wrap(title, Colors.BLUE, bold=True)}  {d}·{rst}  {Colors.cyan('Crossterm')}  {d}·{rst}  {Colors.blue('Ratatui')}  {d}·{rst}  {Colors.cyan('Tokio')}  {d}·{rst}  {Colors.blue('PyO3')}     {c}│{rst}"
        sub = f"{c}│{rst}  {d}{subtitle}{rst}{' ' * (bw - 4 - len(subtitle))}{c}│{rst}"
        bot = f"{c}{b}└{'─' * (bw - 1)}┘{rst}"
        return f"{top}\n{mid}\n{sub}\n{bot}"

    @staticmethod
    def hero() -> str:
        c, b, d = Colors.CYAN, Colors.BOLD, Colors.DIM
        bl = Colors.BLUE
        rst = Colors.RESET
        logo = (
            f"{c}{b}██╗   ██╗███████╗██╗      ██████╗ ██╗  ██╗{rst}\n"
            f"{c}{b}██║   ██║██╔════╝██║     ██╔═══██╗╚██╗██╔╝{rst}\n"
            f"{bl}{b}██║   ██║█████╗  ██║     ██║   ██║ ╚███╔╝ {rst}\n"
            f"{bl}{b}╚██╗ ██╔╝██╔══╝  ██║     ██║   ██║ ██╔██╗ {rst}\n"
            f"{c} ╚████╔╝ ███████╗███████╗╚██████╔╝██╔╝ ██╗{rst}\n"
            f"{d}  ╚═══╝  ╚══════╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝  {rst}{d}CLI · Rust × Python{rst}"
        )
        banner = Style.banner("VeloxCLI Ultimate", "Fast-path <10ms · 60 FPS GIL-free · <15 MB RSS")
        return f"{logo}\n\n{banner}\n"


class Preset:
    """One-liner presets for Table and Progress — like Rich themes."""

    @staticmethod
    def table_cluster(rows: List[List[str]], title: str = "Cluster Status") -> str:
        """Gorgeous cluster table with one call. Rust truecolor + unicode-width."""
        from velox import Table

        t = Table(title=title)
        for h in ["Service", "Status", "Replicas", "Latency", "Region", "CPU"]:
            t.add_column(h)
        for r in rows:
            t.add_row(*r)
        return t.render()

    @staticmethod
    def table_simple(headers: List[str], rows: List[List[str]], title: str | None = None) -> str:
        from velox import Table

        t = Table(title=title)
        for h in headers:
            t.add_column(h)
        for r in rows:
            t.add_row(*r)
        return t.render()

    @staticmethod
    def progress(label: str = "Working...", total: int = 100) -> Any:
        """Preset progress — 60 FPS Rust, just `with Preset.progress() as p:`."""
        from velox import Progress

        p = Progress()
        # caller will do p.add_task inside; we just return Progress for `with`
        # attach label for convenience
        p._preset_label = label  # type: ignore[attr-defined]
        p._preset_total = total  # type: ignore[attr-defined]
        return p

    @staticmethod
    def next_box(lines: List[tuple[str, str]]) -> str:
        """Next-step box — pass [(cmd, note), ...]."""
        c, b, d = Colors.CYAN, Colors.BOLD, Colors.DIM
        rst = Colors.RESET
        bw = 58
        top = f"{c}{b}┌─ Next {'─' * (bw - 8)}┐{rst}"
        out = [top]
        for cmd, note in lines:
            content = f"  {cmd}"
            if note:
                content = f"{content:<45} {note}"
            visual_len = len(cmd) + (len(note) + 1 if note else 0) + 2
            pad = " " * max(1, bw - 2 - visual_len)
            out.append(f"{c}│{rst}{d}{content}{rst}{pad}{c}│{rst}")
        out.append(f"{c}{b}{'└' + '─' * (bw - 1) + '┘'}{rst}")
        return "\n".join(out)


# Convenience re-exports for `from velox.style import *` parity with Rich
__all__ = ["Colors", "Style", "Preset"]
