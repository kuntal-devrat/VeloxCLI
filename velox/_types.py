"""Type reflection for `var: int = Option(...)` pattern."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

# Sentinel for required args (like `...`)
REQUIRED = Ellipsis


@dataclass
class OptionInfo:
    """Metadata extracted from `Option(...)` declarations."""

    default: Any = None
    help: str = ""
    short: Optional[str] = None
    long: Optional[str] = None
    required: bool = False
    is_flag: bool = False
    choices: Optional[list[str]] = None
    envvar: Optional[str] = None
    show_default: bool = True

    # Derived
    name: str = field(default="", repr=False)
    type_hint: Any = field(default=None, repr=False)


def Option(  # noqa: N802 - match Typer API
    default: Any = None,
    *args: Any,
    help: str = "",  # noqa: A002
    short: Optional[str] = None,
    long: Optional[str] = None,
    required: Optional[bool] = None,
    is_flag: Optional[bool] = None,
    choices: Optional[list[str]] = None,
    envvar: Optional[str] = None,
    show_default: bool = True,
    **kwargs: Any,
) -> Any:
    """
    Declares a CLI option. Mirrors Typer's `Option`.

    Usage:
        def cmd(
            env: str = Option(..., help="Target environment"),
            retries: int = Option(3, help="Max retries"),
            dry_run: bool = Option(False, "--dry-run", help="Simulate"),
        ): ...

    Positional args are treated as alternative flag names (e.g., "--dry-run").
    """
    # Handle positional flag names like Option(False, "--dry-run")
    detected_long: Optional[str] = long
    detected_short: Optional[str] = short

    for a in args:
        if isinstance(a, str):
            if a.startswith("--"):
                detected_long = a
            elif a.startswith("-"):
                detected_short = a
        # ignore other types

    # Also handle kwargs long/short aliases
    if "long_name" in kwargs:
        detected_long = kwargs.pop("long_name")
    if "short_name" in kwargs:
        detected_short = kwargs.pop("short_name")

    # Infer is_flag from type or default
    inferred_flag = False
    if is_flag is not None:
        inferred_flag = is_flag
    elif isinstance(default, bool):
        inferred_flag = True
    elif default is False or default is True:
        inferred_flag = True

    # Determine required: Ellipsis means required
    is_required = False
    if required is not None:
        is_required = required
    elif default is REQUIRED or default is Ellipsis:
        is_required = True

    # Normalize help
    help_str = help or kwargs.get("help_text", "") or kwargs.get("description", "")

    return OptionInfo(
        default=default,
        help=help_str,
        short=detected_short,
        long=detected_long,
        required=is_required,
        is_flag=inferred_flag,
        choices=choices,
        envvar=envvar,
        show_default=show_default,
    )


# Alias for compatibility
Argument = Option
