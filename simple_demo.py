#!/usr/bin/env python3
"""
Simple vs Complex — VeloxCLI presets make gorgeous trivial.

Before (manual ANSI, 30 lines):
    C = {"c": "\x1b[38;2;6;182;212m", ...}
    print(f"{C['c']}{B}┌─ ...")
    t = Table(title="..."); t.add_column(...); ...

After (presets, 5 lines):
    from velox import Preset, Style, Colors
    print(Style.hero())
    print(Preset.table_cluster(rows))
    with Preset.progress("Deploying...") as p:
        ...

Run:
  python simple_demo.py              # simple showcase (5 lines)
  python simple_demo.py --help
  python ultimate_showcase.py        # complex showcase (still works)
"""

from __future__ import annotations

import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
except Exception:
    pass

from velox import Option, Preset, Style, Velox

app = Velox(name="simple-demo", version="1.0.0", help="Simple showcase — 5 lines to gorgeous.")


@app.command()
def deploy(
    env: str = Option("prod", help="Target environment"),
    dry_run: bool = Option(False, "--dry-run", help="Simulate"),
) -> None:
    """Simple deploy — presets do everything."""
    # 1 line hero vs 15 lines manual
    print(Style.hero())
    print(f"Mission → {env}  dry_run={dry_run}\n")

    # 1 line progress vs 10 lines manual
    with Preset.progress("Deploying...", total=100) as p:
        # Preset.progress returns Progress; we still need add_task (kept explicit for control)
        # Simplest: one task, one loop
        task = p.add_task("Deploying...", total=100)
        for _ in range(100):
            time.sleep(0.012)
            p.update(task, advance=1)

    # 1 line table vs 8 lines manual
    rows = [
        ["api-gateway", "✓ live", "3/3", "12ms", "us-east", "42%"],
        ["auth-service", "✓ live", "3/3", "9ms", "eu-west", "67%"],
        ["worker-pool", "● rolling", "2/3", "42ms", "apac", "51%"],
    ]
    print(Preset.table_cluster(rows, title=f"Cluster — {env}"))
    print()

    # 1 line styled success vs manual Colors
    if dry_run:
        print(Style.warning("DRY-RUN — no live traffic"))
    else:
        print(Style.success(f"Successfully deployed to {env}"))

    # 1 line next box vs 6 lines manual
    print(
        Preset.next_box(
            [
                ("$ python simple_demo.py --help", "# <10ms fast-path"),
                ("$ velox-cli complete generate --shell zsh > _velox", ""),
                ("$ source _velox && <TAB>", "# no Python"),
            ]
        )
    )


@app.command()
def table_demo() -> None:
    """One-liner table preset."""
    rows = [["api", "✓ live", "3/3"], ["worker", "● rolling", "2/3"]]
    # Before: 6 lines. After: 1 line.
    print(Preset.table_cluster(rows))
    # Or custom headers:
    from velox.style import Preset as P

    print(P.table_simple(["A", "B"], [["hello", "world"]], title="Simple"))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        deploy(env="prod", dry_run=False)
    else:
        app.run()
