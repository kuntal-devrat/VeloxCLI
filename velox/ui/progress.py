"""Progress bar – Rust-accelerated, GIL-free, 60 FPS."""

from __future__ import annotations

import sys
import threading
from typing import Dict, Optional


class Progress:
    """
    Native rendering of progress loops, entirely managed by Rust background engine.
    Falls back to pure Python if Rust extension unavailable.
    API mirrors Rich's Progress.
    """

    def __init__(self, transient: bool = False, refresh_per_second: int = 60) -> None:
        self.transient = transient
        self.refresh_per_second = refresh_per_second
        self._rust_handle: Optional[object] = None
        self._fallback_tasks: Dict[int, Dict[str, object]] = {}
        self._fallback_next_id = 1
        self._closed = False
        self._use_rust = False
        self._lock = threading.Lock()

        try:
            from velox._velox import ProgressHandle

            self._rust_handle = ProgressHandle()
            self._use_rust = True
        except ImportError:
            self._use_rust = False
        except Exception:
            self._use_rust = False

    def add_task(self, description: str, total: Optional[float] = 100, **kwargs: object) -> int:
        total_val = int(total) if total is not None else 100
        if self._use_rust and self._rust_handle is not None:
            try:
                # Release GIL during Rust update? PyO3 already does.
                task_id: int = self._rust_handle.add_task(description, total_val)  # type: ignore[attr-defined]
                return task_id
            except Exception:
                self._use_rust = False  # fallback

        # Fallback
        with self._lock:
            tid = self._fallback_next_id
            self._fallback_next_id += 1
            self._fallback_tasks[tid] = {
                "description": description,
                "total": total_val,
                "completed": 0,
            }
            self._render_fallback()
            return tid

    def update(
        self,
        task_id: int,
        advance: Optional[float] = None,
        completed: Optional[float] = None,
        description: Optional[str] = None,
        total: Optional[float] = None,
        **kwargs: object,
    ) -> None:
        if self._use_rust and self._rust_handle is not None:
            try:
                # Normalize to u64
                adv = int(advance) if advance is not None else None
                comp = int(completed) if completed is not None else None
                tot = int(total) if total is not None else None
                self._rust_handle.update(task_id, adv, comp, description, tot)  # type: ignore[attr-defined]
                return
            except Exception:
                self._use_rust = False

        with self._lock:
            task = self._fallback_tasks.get(task_id)
            if task is None:
                return
            if description is not None:
                task["description"] = description
            if completed is not None:
                task["completed"] = int(completed)
            elif advance is not None:
                task["completed"] = int(str(task["completed"])) + int(advance)
            if total is not None:
                task["total"] = int(total)
            self._render_fallback()

    def advance(self, task_id: int, advance: float = 1) -> None:
        self.update(task_id, advance=advance)

    def _render_fallback(self) -> None:
        # Simple terminal rendering without crossterm
        # Move cursor up and rewrite if interactive
        if not self._fallback_tasks:
            return
        # Build lines
        lines = []
        for _tid, t in self._fallback_tasks.items():
            desc = str(t["description"])
            total = int(str(t["total"]))
            completed = int(str(t["completed"]))
            pct = (completed / total * 100) if total else 0
            width = 30
            filled = int(pct / 100 * width)
            bar = "█" * filled + "░" * (width - filled)
            lines.append(f"  {bar} {desc} {pct:5.1f}% {completed}/{total}")

        # For fallback, just print new lines; background thread diffing not available
        # We use \r to overwrite if not redirected
        if sys.stdout.isatty():
            # Clear previous lines by moving up
            # Simplistic: write carriage return and clear
            sys.stdout.write("\x1b[2K\r" + "\n".join(lines) + "\r")
            sys.stdout.flush()
        else:
            # Non-TTY: don't spam, only print at completion thresholds? For tests, don't spam.
            pass

    def stop(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._use_rust and self._rust_handle is not None:
            try:
                self._rust_handle.stop()  # type: ignore[attr-defined]
            except Exception:
                pass
        else:
            with self._lock:
                if sys.stdout.isatty():
                    sys.stdout.write("\n")
                    sys.stdout.flush()

    def __enter__(self) -> Progress:
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        self.stop()

    # Alias for compatibility
    def __del__(self) -> None:
        try:
            self.stop()
        except Exception:
            pass
