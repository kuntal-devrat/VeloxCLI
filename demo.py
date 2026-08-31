#!/usr/bin/env python3
"""
VeloxCLI Animated Showcase — visually gorgeous, 60 FPS, GIL-free.

Run:
  python demo.py                # auto-runs animated showcase (8s)
  python demo.py --help         # Rust fast-path (<10ms)
  python demo.py showcase       # full story
  python demo.py launch --env prod --retries 3
  python demo.py status
  python demo.py deploy --env staging --dry-run
  python demo.py deploy --env prod --regions us,eu --dry-run false
"""

from __future__ import annotations

import random
import sys
import time

from velox import Option, Progress, Table, Velox

# Windows UTF-8 fix for fancy borders / emojis
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
except Exception:
    pass
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
except Exception:
    pass

app = Velox(
    name="velox-demo",
    version="1.0.0",
    help="VeloxCLI — zero-overhead Python CLI, now animated at 60 FPS.",
)


def _banner() -> None:
    # Truecolor banner — rendered instantly, no heavy imports
    cyan = "\x1b[38;2;6;182;212m"
    blue = "\x1b[38;2;59;130;246m"
    dim = "\x1b[38;2;100;116;139m"
    rst = "\x1b[0m"
    bold = "\x1b[1m"
    print(f"{cyan}{bold}┌──────────────────────────────────────────────┐{rst}")
    print(
        f"{cyan}{bold}│{rst}  {blue}{bold}⚡ VeloxCLI — Rust × Python — Animated Demo{rst}   {cyan}{bold}│{rst}"
    )
    print(
        f"{cyan}{bold}│{rst}  {dim}Clap v4  ·  Crossterm  ·  Ratatui  ·  Tokio{rst}      {cyan}{bold}│{rst}"
    )
    print(f"{cyan}{bold}└──────────────────────────────────────────────┘{rst}")
    print(f"{dim}Fast-path <10ms · GIL-free 60 FPS · <15MB RSS{rst}\n")


def _try_rust_markdown(text: str) -> str:
    try:
        from velox._velox import render_markdown_py

        return render_markdown_py(text)
    except Exception:
        return text


@app.command()
def showcase(
    env: str = Option("prod", help="Target environment"),
    dry_run: bool = Option(False, "--dry-run", help="Simulate without deploy"),
) -> None:
    """Run the full animated showcase (progress + tables + markdown)."""
    _banner()
    print(f"Environment: {env}   Dry-run: {dry_run}\n")

    # Phase 1 — Rust engine warm
    print("\x1b[38;2;34;197;94m●\x1b[0m  Rust core engine ready — parsing in 0.8ms (Clap v4)\n")

    # Phase 2 — Animated progress with thread-isolated UI
    # Python sends data packets; Rust does layout/truecolor/frame-diff on native thread.
    with Progress() as p:
        t_assets = p.add_task("⧉ Uploading assets", total=100)
        t_build = p.add_task("⬢ Building containers", total=100)
        t_deploy = p.add_task("🚀 Deploying to regions", total=100)

        for i in range(100):
            # jitter for realism — Rust keeps 60 FPS regardless
            time.sleep(0.02)
            p.update(t_assets, advance=1)
            if i > 20:
                p.update(t_build, advance=random.uniform(0.6, 1.2))
            if i > 50:
                p.update(t_deploy, advance=random.uniform(0.4, 0.9))

            # live description update mid-way
            if i == 70:
                p.update(t_assets, description="✓ Assets uploaded")

        p.update(t_assets, completed=100, description="✓ Assets uploaded")
        p.update(t_build, completed=100, description="✓ Build complete")
        p.update(t_deploy, completed=100, description="✓ Global deploy live")
        # small pause to let Rust frame-diff finish before table
        time.sleep(0.2)

    print()

    # Phase 3 — Table rendered in Rust (unicode-width, truecolor, border math on bg thread)
    table = Table(title="Cluster Status — after deploy")
    table.add_column("Service")
    table.add_column("Status")
    table.add_column("Replicas")
    table.add_column("Latency")
    table.add_column("Region")
    table.add_row("api-gateway", "✓ live", "3/3", "12ms", "us-east")
    table.add_row("auth-service", "✓ live", "3/3", "9ms", "eu-west")
    table.add_row("worker-pool", "● rolling", "2/3", "42ms", "apac")
    table.add_row("cache-redis", "✓ live", "2/2", "3ms", "us-east")
    table.add_row("db-primary", "✓ live", "1/1", "18ms", "eu-west")
    print(table.render())
    print()

    # Phase 4 — Markdown rendered in Rust (headings, code, lists)
    md = """
# Deployment Report

## Summary
Successfully deployed **3 microservices** to _production_ in **4.2s**.

- Region `us-east` — `3` nodes, `100%` healthy
- Region `eu-west` — `2` nodes, `100%` healthy
- Cache hit rate `98.7%`

> Note: `dry_run=False` — live traffic now serving.

```toml
# .velox.toml (auto-discovered)
env = "prod"
retries = 3
regions = ["us-east", "eu-west"]
```

---

Run `python demo.py --help` to see fast-path help, or `python demo.py deploy --env prod --dry-run` for dry simulation.
"""
    print(_try_rust_markdown(md))

    if dry_run:
        print(
            "\x1b[38;2;249;115;22m[DRY RUN]\x1b[0m  No live changes — re-run without --dry-run to execute.\n"
        )
    else:
        print(
            "\x1b[38;2;34;197;94m✔ Successfully deployed to prod\u00a0— all health checks passing.\x1b[0m\n"
        )

    # Hints
    dim = "\x1b[38;2;100;116;139m"
    print(
        f"{dim}Tip: velox-cli complete generate --shell zsh > _velox && source _velox  # instant <TAB>{dim}\n"
        f"Config priority: CLI > VELOX_DEMO_ENV > .velox.toml > Defaults{dim}\n"
    )


@app.command()
def launch(
    env: str = Option(..., help="Target cluster environment"),
    retries: int = Option(3, help="Max retries on timeout"),
    dry_run: bool = Option(False, "--dry-run", help="Simulate execution"),
) -> None:
    """Launch a production deployment with animated progress."""
    _banner()
    mode = "DRY-RUN" if dry_run else "LIVE"
    print(f"Launching → env={env} retries={retries} mode={mode}\n")
    with Progress() as p:
        task = p.add_task(f"Launching on {env}...", total=80)
        for _ in range(80):
            time.sleep(0.015)
            p.update(task, advance=1)
    table = Table(title=f"Launch result — {env}")
    table.add_column("Stage")
    table.add_column("Result")
    table.add_row("Upload", "✓ 42 artifacts")
    table.add_row("Build", f"✓ {retries} retries tolerated")
    table.add_row("Deploy", "✓ 8 pods ready")
    print("\n" + table.render() + "\n")


@app.command()
def status(
    watch: bool = Option(False, "--watch", help="Live watch mode"),
) -> None:
    """Show cluster status (animated table + live updates if --watch)."""
    _banner()
    for cycle in range(3 if watch else 1):
        table = Table(title=f"Cluster Status — cycle {cycle + 1}")
        table.add_column("Service")
        table.add_column("Status")
        table.add_column("Load")
        table.add_column("Uptime")
        # simulate jitter
        for svc in ["api", "auth", "worker", "cache"]:
            load = random.randint(12, 89)
            status = "✓ live" if load < 85 else "● throttled"
            table.add_row(svc, status, f"{load}%", f"{random.randint(1, 99)}h")
        print(table.render())
        print()
        if watch:
            time.sleep(0.8)
    if not watch:
        print(
            "\x1b[38;2;100;116;139mHint: python demo.py status --watch for live 60 FPS updates.\x1b[0m\n"
        )


@app.command()
def deploy(
    env: str = Option(..., help="Target cluster environment"),
    regions: str = Option("us,eu", help="Comma-separated regions"),
    dry_run: bool = Option(False, "--dry-run", help="Simulate execution"),
) -> None:
    """PRD-style deploy — parallels README quick-start, now animated."""
    _banner()
    region_list = [r.strip() for r in regions.split(",") if r.strip()]
    print(f"Deploying microservices → {env} | regions={', '.join(region_list)}\n")
    with Progress() as p:
        task = p.add_task("Uploading assets...", total=100)
        for _ in range(100):
            time.sleep(0.012)
            p.update(task, advance=1)
        print(f"\x1b[38;2;34;197;94m✓ Assets ready\x1b[0m — regions: {', '.join(region_list)}")

        if dry_run:
            print("\x1b[38;2;249;115;22m[dry-run] Skipping live rollout.\x1b[0m")
        else:
            t2 = p.add_task("Rolling update", total=len(region_list) * 20)
            for _ in region_list:
                for _ in range(20):
                    time.sleep(0.02)
                    p.update(t2, advance=1)

    tbl = Table(title="Deploy Summary")
    tbl.add_column("Region")
    tbl.add_column("Status")
    for r in region_list:
        tbl.add_row(r, "✓ deployed" if not dry_run else "○ dry-run")
    print("\n" + tbl.render())
    print(f"\nSuccessfully deployed to {env}\n")


if __name__ == "__main__":
    # No args → auto-demo (animated) for best first impression
    if len(sys.argv) == 1:
        showcase(env="prod", dry_run=False)
    else:
        app.run()
