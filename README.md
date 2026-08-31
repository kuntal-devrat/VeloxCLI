# ⚡ VeloxCLI

<p align="center">
  <strong>High-Performance, Zero-Overhead Python CLI Framework Powered by Rust</strong><br>
  <em>Typer ergonomics + Rich beauty + Ruff speed — one compiled engine</em>
</p>

<p align="center">
  <a href="https://github.com/kuntal-devrat/VeloxCLI/actions"><img src="https://img.shields.io/github/actions/workflow/status/kuntal-devrat/VeloxCLI/ci.yml?branch=main&label=CI&logo=github" alt="CI"></a>
  <a href="https://github.com/kuntal-devrat/VeloxCLI/actions/workflows/release.yml"><img src="https://img.shields.io/github/actions/workflow/status/kuntal-devrat/VeloxCLI/release.yml?label=Release&logo=github" alt="Release"></a>
  <img src="https://img.shields.io/badge/python-3.9%20%E2%80%94%203.14-blue?logo=python" alt="Python 3.9-3.14">
  <img src="https://img.shields.io/badge/rust-1.70%2B-orange?logo=rust" alt="Rust">
  <img src="https://img.shields.io/badge/bindings-PyO3%200.22-red" alt="PyO3">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT">
  <img src="https://img.shields.io/badge/wheels-manylinux%20%7C%20musllinux%20%7C%20macOS%20universal2%20%7C%20win_amd64-lightgrey" alt="Platforms">
</p>

<p align="center">
  <code>pip install velox</code> · <code>&lt;10ms --help</code> · <code>&lt;15MB RSS</code> · <code>60 FPS</code> · <code>Zero GIL stalls</code>
</p>

---

## Why VeloxCLI?

| Pain | Typer / Click | **VeloxCLI** |
|------|---------------|--------------|
| Startup (`--help`) | 150–300ms Python import | **<10ms** Rust short-circuit |
| Progress FPS | GIL-blocked | **60 FPS** native thread |
| Memory (RSS) | 30–50 MB | **<15 MB** |
| Shell completions | Python on every `<TAB>` | **Static `clap_complete`** scripts |
| Config | Manual | **Rust: CLI > Env > .velox.toml > Defaults** |
| Errors | Traceback dump | `SystemExit(2)` + ANSI, SIGINT clean |

> **Vision:** A CLI that feels like *Ruff* — typed, gorgeous, instant. Python for business logic, Rust for everything else.

---

## Architecture

```mermaid
flowchart TB
    PY["Python App<br/>@velox.command, Type Hints, Table, Progress"] --> PYO3["PyO3 Extension<br/>velox._velox (abi3)"]
    PYO3 --> CORE["Velox Core Engine — Rust (Edition 2021, deny(unsafe_code))"]
    CORE --> CLAP["Clap v4<br/>Argument Parsing Node<br/>(sys.argv → ArgMatches)"]
    CORE --> UI["Background UI Thread<br/>Crossterm + Ratatui<br/>mpsc / crossbeam-channel"]
    CORE --> TOKIO["Tokio Async I/O Worker"]
    UI --> TERM["Terminal<br/>Truecolor · Frame-diff · Alt-screen"]
```

```
┌──────────────────────────────┐
│      Python Application      │  @velox.command, Option, Progress, Table
└──────────────┬───────────────┘
               │ PyO3 (abi3)
               ▼
┌─────────────────────────────────────────────────┐
│ Velox Core Engine (Rust)                        │
│  ┌──────────────┐  ┌──────────────────┐  ┌─────┐│
│  │ Clap v4      │  │ Bg UI Thread     │  │Tokio││
│  │ Parser Node  │  │ (Crossterm)      │  │ I/O ││
│  └──────────────┘  └──────────────────┘  └─────┘│
└─────────────────────────────────────────────────┘
```

- **Fast-Path** intercepted in Rust before importing app modules (cached declarative manifest)
- **GIL released** during layout math (`py.allow_threads`)
- **No panics** → `SystemExit(2)` Unix formatting, `SIGINT` restores cursor (`ctrlc`)

---

## Installation

```bash
# PyPI (pre-built wheels)
pip install velox

# From source — requires Rust stable + Python 3.9+
python -m venv .venv && source .venv/bin/activate  # .venv\Scripts\activate on Windows
pip install maturin pytest mypy ruff
maturin develop --release
```

**Supported:** `manylinux_2_28_x86_64` · `manylinux_2_28_aarch64` · `musllinux_1_1` · `macosx_11_0_universal2` (Intel+Silicon) · `win_amd64` · Python `3.9`–`3.14`

---

## ⚡ 30-Second Quick Start

```python
# deployer.py
from velox import Velox, Option, Progress

app = Velox(name="deployer", version="1.0.0")

@app.command()
def production_push(
    env: str = Option(..., help="Target cluster environment"),
    retries: int = Option(3, help="Max retries on timeout"),
    dry_run: bool = Option(False, "--dry-run", help="Simulate execution")
) -> None:
    """Safely deploys microservices to production infrastructure clusters."""
    with Progress() as p:
        task = p.add_task("Uploading assets...", total=100)
        for _ in range(100):
            # compute / io in Python; UI refresh in Rust (no GIL)
            p.update(task, advance=1)

    print(f"Successfully deployed to {env}")

if __name__ == "__main__":
    app.run()
```

```bash
python deployer.py --help              # <10ms via Rust
python deployer.py production_push --env prod --dry-run
python deployer.py production_push --env prod --retries 5
```

---

## 🎬 Animated Demo

We ship a fully animated showcase — **progress at 60 FPS, tables, markdown, truecolor** — all driven by the Rust thread-isolated engine.

```bash
# Clone & run the animated showcase
git clone https://github.com/kuntal-devrat/VeloxCLI.git && cd VeloxCLI
python demo.py --help
python demo.py showcase                  # full animated story
python demo.py launch --env prod --retries 3 --dry-run false
python demo.py status
python demo.py deploy --env staging --regions us,eu --dry-run
```

**What you’ll see:**

```
┌─ VeloxCLI Showcase ──────────────┐
│ ✓  Rust engine ready (0.8ms)     │
│ ●  Uploading assets ██████░░░░ 60% │
│ ●  Building containers ███░░░░░ 35% │
│ ●  Deploying regions ░░░░░░░░░ 0%  │
└──────────────────────────────────┘

┌─────────────────────┬────────┬─────────┐
│ Service             │ Status │ Latency │
├─────────────────────┼────────┼─────────┤
│ api-gateway         │ ✓ live │ 12ms    │
│ auth-service        │ ● roll │  45ms   │
│ worker-pool         │ ✓ live │  8ms    │
└─────────────────────┴────────┴─────────┘
```

> Run `python demo.py` directly to see the **self-animating** version without extra args.

Source: [`demo.py`](./demo.py) · [`examples/deployer.py`](./examples/deployer.py)

---

## Features Deep Dive

### 1. Fast-Path Short-Circuit (`--help`, `--version`, completions)
Rust checks `sys.argv` before Python app imports. `get_help_text` / `get_version_text` use `Command::write_help`. Config cached instantly.

```bash
time python -m velox.run --help   # ~5ms Rust + Python startup
```

### 2. Thread-Isolated UI (60 FPS, No GIL)
Python sends `data packets` (`task_id, current, total, description`). Rust does truecolor math, layout, frame-diff on a native OS thread (`crossbeam-channel`, `stdout` lock).

```python
with Progress() as p:
    tid = p.add_task("Training model...", total=1000)
    for batch in dataset:
        train(batch)
        p.update(tid, advance=1)  # GIL released during render
```

Tables and Markdown are also Rust-rendered (`ratatui` primitives, `unicode-width`):

```python
from velox import Table
t = Table(title="Cluster Status")
t.add_column("Node"); t.add_column("CPU"); t.add_column("Mem")
t.add_row("node-01", "42%", "7.2 GiB")
t.add_row("node-02", "67%", "12.1 GiB")
t.print()  # or t.render() -> str
```

### 3. Lag-Free Completions

```bash
velox-cli complete generate --shell zsh > _velox     # or bash/fish/powershell/elvish
source _velox   # now <TAB> is instant — no Python spawn
```

Generated via `clap_complete` fully in Rust.

### 4. Multi-Source Config (Rust)

Priority: `CLI Flags > Env (VELOX_<APP>_<VAR>) > .velox.toml/.velox.json > velox.toml > Defaults`

Auto-discovery walks `cwd → parents → $HOME`. TOML/JSON flattened, env parsed instantly.

```toml
# .velox.toml
retries = 5
env = "staging"
```

```bash
VELOX_DEPLOYER_ENV=prod python deployer.py production_push   # env var wins
python deployer.py production_push --env prod                 # CLI wins
```

### 5. Errors & Signals

- All `Result::Err` → `SystemExit(2)` with Clap’s Unix formatting (no traceback)
- Runtime failures → `SystemExit(1)`
- `Ctrl+C` captured on Rust thread, restores `LeaveAlternateScreen` + `Show` cursor, exits `130`

---

## Benchmarks

```bash
hyperfine "python -m velox.run --help"                # target <10ms (Rust only ~2ms)
hyperfine "python -m velox.run production_push --help"

# Memory
/usr/bin/time -v python -m velox.run --help | grep "Maximum resident"
# RSS <15 MB

# Rust micro-bench (inside `velox._velox`)
python -c "from velox._velox import table_benchmark; print(table_benchmark(['A','B'], [['1','2']]*10))"
```

---

## API Reference (Python Ergonomics)

```python
from velox import Velox, Option, Progress, Table
from velox.config import Config

app = Velox(name="myapp", version="1.0.0", help="...")

@app.command(name="my-cmd", help="...")  # or @app.command()
def my_cmd(
    env: str = Option(..., help="..."),           # required
    count: int = Option(3, help="..."),           # with default
    flag: bool = Option(False, "--dry-run", help="..."),  # boolean flag
    region: str = Option("us", choices=["us","eu"]) # choices
): ...

app.run()                    # parses sys.argv, dispatches
app.run(argv=["myapp", "my-cmd", "--env", "prod"])  # programmatic
```

**UI:**

```python
with Progress() as p:
    t = p.add_task("Doing", total=100)
    p.update(t, advance=10, description="Still doing")
    p.update(t, completed=100)

table = Table(title="Demo")
table.add_column("A"); table.add_row("hello")
print(table.render()); table.print()
```

**Config:**

```python
from velox.config import Config
cfg = Config("myapp", defaults={"retries": "3"})
cfg.resolve({"retries": "5"})  # merged dict
```

---

## Project Structure

```
D:/VeloxCLI
├── Cargo.toml                 # Rust crate, deny(unsafe_code)
├── pyproject.toml             # maturin>=1.5,<2.0, PyO3 abi3, ruff/mypy/pytest
├── rust-toolchain.toml
├── src/
│   ├── lib.rs                 # PyO3 module _velox
│   ├── parser.rs              # Clap factory + fast-path
│   ├── config.rs              # hierarchical merging
│   ├── completion.rs          # clap_complete
│   ├── error.rs               # thiserror → PySystemExit mapping
│   └── ui/
│       ├── mod.rs
│       ├── engine.rs          # crossbeam-channel + crossterm, 60 FPS, GIL-free
│       ├── progress.rs        # ProgressHandle
│       ├── table.rs           # ratatui truecolor + unicode-width
│       └── markdown.rs        # inline markdown → ANSI
├── velox/
│   ├── __init__.py            # public re-exports
│   ├── cli.py                 # Velox + @command decorator + type reflection
│   ├── _types.py              # Option(...)
│   ├── config.py
│   └── ui/{progress.py,table.py}
├── tests/                     # pytest: cli, parser_rust, ui, config, completion, example
├── .github/workflows/{ci.yml,release.yml}  # wheels: manylinux/musllinux/macos-universal2/win_amd64
├── demo.py                    # ★ animated showcase (this README)
├── examples/deployer.py       # PRD deployer example
└── velox/run.py               # hyperfine benchmark target
```

**Task Matrix (AGENTS.md):**
- `src/lib.rs` → PyO3 init
- `src/parser.rs` → Clap sys.argv → ArgMatches
- `src/ui/` → crossterm bindings & layouts
- `velox/` → typing + dispatch

---

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install maturin pytest mypy ruff

maturin develop --release          # build & install editable
pytest tests -v                    # 28 tests
mypy velox --strict                # type strict
ruff check velox && ruff format --check velox
cargo clippy --all-targets -- -D warnings
cargo fmt -- --check

# Benchmarks
python -m velox.run --help
hyperfine "python -m velox.run --help"
```

**CI** runs on push `main` + PRs; **Release** builds wheels via `PyO3/maturin-action` on `v*.*.*` and publishes to PyPI (OIDC).

---

## Distribution

- **Linux:** `manylinux_2_28_x86_64`, `manylinux_2_28_aarch64`, `musllinux_1_1`
- **macOS:** `macosx_11_0_universal2` (Intel + Apple Silicon)
- **Windows:** `win_amd64`
- `actions: PyO3/maturin-action@v1` + `pypa/gh-action-pypi-publish` on tag

```yaml
# .github/workflows/release.yml
uses: PyO3/maturin-action@v1
  with: { target: x86_64, manylinux: auto, args: --release --out dist }
```

---

## Compliance, Security, Errors

- `#![deny(unsafe_code)]` – unsafe banned except PyO3-required raw CPython bridges
- No `.unwrap()`/`.expect()` – `thiserror` enums
- `Result::Err` → `SystemExit(2)` with Clap Unix formatting; runtime → `1`; success → `0`
- `SIGINT` on Rust thread restores `LeaveAlternateScreen` + cursor, exits cleanly, no Python traceback

---

## License

MIT © VeloxCLI Team — see `LICENSE` (not yet bundled, defaults to MIT as per `Cargo.toml`/`pyproject.toml`).

> Built with ❤️ for developers who love instant feedback. PRs welcome at `https://github.com/kuntal-devrat/VeloxCLI`.
```

