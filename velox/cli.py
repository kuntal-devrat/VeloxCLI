"""Python ergonomic layer: Velox, command decorator, type reflection."""

from __future__ import annotations

import inspect
import sys
from typing import Any, Callable, Dict, List, Optional, get_type_hints

from velox._types import OptionInfo, REQUIRED

# Try to import Rust extension; fallback to pure Python
try:
    from velox._velox import (  # type: ignore[import]
        generate_completion as _rust_generate_completion,
    )
    from velox._velox import get_help_text as _rust_get_help_text
    from velox._velox import get_version_text as _rust_get_version_text
    from velox._velox import parse_args as _rust_parse_args

    _HAS_RUST = True
except ImportError:
    _HAS_RUST = False
    _rust_parse_args = None  # type: ignore[assignment]
    _rust_get_help_text = None  # type: ignore[assignment]
    _rust_get_version_text = None  # type: ignore[assignment]
    _rust_generate_completion = None  # type: ignore[assignment]


def _type_to_str(annotation: Any) -> str:
    if annotation is str or annotation == "str":
        return "str"
    if annotation is int:
        return "int"
    if annotation is float:
        return "float"
    if annotation is bool:
        return "bool"
    # Handle Optional[X] -> X
    origin = getattr(annotation, "__origin__", None)
    args = getattr(annotation, "__args__", None)
    if origin is not None and args:
        # Union with None
        non_none = [a for a in args if a is not type(None)]  # noqa: E721
        if non_none:
            return _type_to_str(non_none[0])
    name = getattr(annotation, "__name__", None)
    if name in ("str", "int", "float", "bool"):
        return name
    return "str"


def _extract_option_info(param: inspect.Parameter, type_hint: Any) -> Dict[str, Any]:
    default = param.default
    info: OptionInfo
    if isinstance(default, OptionInfo):
        info = default
        default_val = info.default
    else:
        # Bare default like `retries: int = 3`
        info = OptionInfo(
            default=default, help="", required=False, is_flag=isinstance(default, bool)
        )
        default_val = default

    # Determine type string
    type_str = _type_to_str(type_hint) if type_hint is not inspect.Parameter.empty else "str"
    if info.is_flag or type_str == "bool":
        type_str = "bool"
        info.is_flag = True

    # Determine required
    required = info.required
    if default_val is REQUIRED or default_val is Ellipsis:
        required = True
        default_val = None
    elif param.default is inspect.Parameter.empty:
        required = True
        default_val = None
    elif info.required:
        required = True
    else:
        required = False

    # Build long name
    long_name = info.long
    if not long_name:
        long_name = f"--{param.name.replace('_', '-')}"

    return {
        "name": param.name,
        "type": type_str,
        "help": info.help or "",
        "required": required,
        "default": default_val,
        "long": long_name,
        "short": info.short,
        "is_flag": info.is_flag,
        "choices": info.choices,
    }


class Velox:
    """Main CLI app class."""

    def __init__(
        self,
        name: str = "velox",
        version: str = "1.0.0",
        help: str = "",  # noqa: A002
        about: Optional[str] = None,
        add_completion: bool = True,
    ) -> None:
        self.name = name
        self.version = version
        self.help = help or about or ""
        self.add_completion = add_completion
        self._commands: Dict[str, Callable[..., Any]] = {}
        self._command_specs: Dict[str, Dict[str, Any]] = {}
        self._default_command: Optional[str] = None

    def command(
        self,
        name: Optional[str] = None,
        help: Optional[str] = None,  # noqa: A002
        about: Optional[str] = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator to register a command."""

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            cmd_name = name or fn.__name__.replace("_", "-")
            # Also keep underscore version for spec
            raw_name = name or fn.__name__
            doc = help or about or fn.__doc__ or ""
            doc = inspect.cleandoc(doc).strip()

            # Extract signature
            sig = inspect.signature(fn)
            try:
                hints = get_type_hints(fn)
            except Exception:
                hints = {}

            args: List[Dict[str, Any]] = []
            for param_name, param in sig.parameters.items():
                hint = hints.get(param_name, param.annotation)
                spec = _extract_option_info(param, hint)
                args.append(spec)

            self._commands[raw_name] = fn
            self._commands[cmd_name] = fn  # alias for hyphenated
            self._command_specs[raw_name] = {
                "name": raw_name,
                "about": doc,
                "args": args,
                "callback": fn,
            }
            # Also store hyphen alias spec pointer
            if cmd_name != raw_name:
                self._command_specs[cmd_name] = self._command_specs[raw_name]

            # Set default command if only one
            if len([k for k in self._commands.keys() if not k.startswith("_")]) == 1:
                # Only count unique callbacks to avoid double counting alias
                pass
            if self._default_command is None:
                self._default_command = raw_name

            return fn

        return decorator

    def _build_spec(self) -> Dict[str, Any]:
        # Deduplicate commands by callback id
        seen: Dict[int, Dict[str, Any]] = {}
        commands: List[Dict[str, Any]] = []
        for raw_name, spec in self._command_specs.items():
            # Only include underscore names as canonical (skip hyphens to avoid dup)
            if "-" in raw_name:
                continue
            fn_id = id(spec["callback"])
            if fn_id in seen:
                continue
            seen[fn_id] = spec
            commands.append(
                {
                    "name": spec["name"],
                    "about": spec["about"],
                    "args": spec["args"],
                }
            )

        return {
            "name": self.name,
            "version": self.version,
            "about": self.help,
            "commands": commands,
        }

    def _print_help(self, file: Any = None) -> None:
        if file is None:
            file = sys.stdout
        spec = self._build_spec()
        text: str
        if _HAS_RUST and _rust_get_help_text is not None:
            try:
                text = _rust_get_help_text(spec)  # type: ignore[arg-type]
            except Exception:
                text = self._fallback_help()
        else:
            text = self._fallback_help()
        print(text, file=file)

    def _fallback_help(self) -> str:
        lines: List[str] = []
        lines.append(f"{self.name} {self.version}")
        if self.help:
            lines.append(self.help)
        lines.append("")
        lines.append(f"Usage: {self.name} [OPTIONS] <COMMAND>")
        lines.append("")
        if self._command_specs:
            lines.append("Commands:")
            seen = set()
            for raw_name, spec in self._command_specs.items():
                if "-" in raw_name or id(spec["callback"]) in seen:
                    continue
                seen.add(id(spec["callback"]))
                about = spec["about"].splitlines()[0] if spec["about"] else ""
                lines.append(f"  {raw_name:<20} {about}")
            lines.append("")

        # Show args for default command if only one command
        if (
            len(self._command_specs) // 2 == 1
            or len(set(id(s["callback"]) for s in self._command_specs.values())) == 1
        ):
            # Single command mode - show its args
            for spec in self._command_specs.values():
                if "-" in spec["name"]:
                    continue
                if spec["args"]:
                    lines.append(f"Arguments for {spec['name']}:")
                    for a in spec["args"]:
                        req = " (required)" if a["required"] else ""
                        default = f" [default: {a['default']}]" if a["default"] is not None else ""
                        lines.append(f"  {a['long']:<20} {a['help']}{req}{default}")
                    lines.append("")
                break

        lines.append("Options:")
        lines.append("  -h, --help     Print help")
        lines.append("  -V, --version  Print version")
        return "\n".join(lines)

    def _print_version(self, file: Any = None) -> None:
        if file is None:
            file = sys.stdout
        if _HAS_RUST and _rust_get_version_text is not None:
            try:
                spec = self._build_spec()
                text = _rust_get_version_text(spec)  # type: ignore[arg-type]
                print(text, file=file)
                return
            except Exception:
                pass
        print(f"{self.name} {self.version}", file=file)

    def _handle_completion(self, shell: str) -> None:
        if _HAS_RUST and _rust_generate_completion is not None:
            try:
                out = _rust_generate_completion(shell, self.name, self.version)
                print(out, end="")
                return
            except Exception as e:
                print(f"error generating completion: {e}", file=sys.stderr)
                sys.exit(1)
        # Fallback pure Python completion (simplified)
        completions = {
            "bash": f'# bash completion for {self.name}\n_{self.name}_completion() {{ COMPREPLY=($(compgen -W "{" ".join(self._commands.keys())} --help --version" -- "${{COMP_WORDS[COMP_CWORD]}}")); }}; complete -F _{self.name}_completion {self.name}',
            "zsh": f"#compdef {self.name}\n_arguments '*: :({' '.join(self._commands.keys())} --help --version)'",
            "fish": f"complete -c {self.name} -f\n"
            + "\n".join(
                f"complete -c {self.name} -a {cmd}"
                for cmd in self._commands.keys()
                if "-" not in cmd
            ),
            "powershell": f"Register-ArgumentCompleter -Native -CommandName {self.name} -ScriptBlock {{ param($w,$p,$c) @('{'', ''.join(self._commands.keys())}') | Where-Object {{ $_ -like \"$w*\" }} | ForEach-Object {{ [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_) }} }}",
            "elvish": f"edit:completion:arg-completer[{self.name}] = [@words{{ put {' '.join(self._commands.keys())} --help --version }}]",
        }
        out = completions.get(shell.lower())
        if out is None:
            print(f"error: unsupported shell '{shell}'", file=sys.stderr)
            sys.exit(2)
        print(out)

    def run(
        self,
        argv: Optional[List[str]] = None,
        prog_name: Optional[str] = None,
    ) -> Any:
        """
        Parse argv and dispatch to command.
        Implements fast-path short-circuit for --help/--version before heavy dispatch.
        Returns command's return value or exits with appropriate POSIX code.
        """
        if argv is None:
            argv = sys.argv

        # Ensure prog_name is argv[0] if not supplied
        args_for_parse = argv[1:] if len(argv) > 0 else []

        # Fast-path check before building spec heavy logic: help/version/completion
        # Per PRD 3.1, must intercept in Rust before importing app modules.
        # Here Python layer still checks but delegates to Rust if available.

        # Special handling for `complete generate --shell ...` as top-level
        if (
            len(args_for_parse) >= 2
            and args_for_parse[0] == "complete"
            and args_for_parse[1] == "generate"
        ):
            shell = None
            for i, a in enumerate(args_for_parse):
                if a == "--shell" and i + 1 < len(args_for_parse):
                    shell = args_for_parse[i + 1]
                elif a.startswith("--shell="):
                    shell = a.split("=", 1)[1]
                elif a == "-s" and i + 1 < len(args_for_parse):
                    shell = args_for_parse[i + 1]
            if shell:
                self._handle_completion(shell)
                sys.exit(0)
            else:
                print("error: --shell is required", file=sys.stderr)
                sys.exit(2)

        # Global --help / --version without subcommand
        if not args_for_parse or args_for_parse[0] in ("--help", "-h"):
            # If single command, show its help; else show app help
            if len(args_for_parse) == 0 and len(self._command_specs) == 0:
                self._print_help()
                sys.exit(0)
            if "--help" in args_for_parse or "-h" in args_for_parse:
                # Check if its `cmd --help`
                if len(args_for_parse) >= 2 and args_for_parse[0] in self._commands:
                    # Command-specific help: show command args
                    cmd_name = args_for_parse[0]
                    spec = self._command_specs.get(cmd_name)
                    if spec:
                        print(f"{cmd_name} - {spec['about']}\n")
                        for a in spec["args"]:
                            print(
                                f"  {a['long']:<20} {a['help']} {'(required)' if a['required'] else ''} [type: {a['type']}]"
                            )
                        sys.exit(0)
                self._print_help()
                sys.exit(0)

        if args_for_parse and args_for_parse[0] in ("--version", "-V"):
            self._print_version()
            sys.exit(0)

        # If help/version requested via subcommand position, handle
        if len(args_for_parse) >= 1 and args_for_parse[-1] in ("--help", "-h"):
            cmd_candidate = args_for_parse[0] if args_for_parse[0] not in ("--help", "-h") else None
            if cmd_candidate and cmd_candidate in self._commands:
                spec = self._command_specs.get(cmd_candidate)
                if spec:
                    print(f"{cmd_candidate} - {spec['about']}\n")
                    for a in spec["args"]:
                        print(
                            f"  {a['long']:<20} {a['help']} {'(required)' if a['required'] else ''}"
                        )
                    sys.exit(0)
            self._print_help()
            sys.exit(0)

        # Try Rust parser for full dispatch
        spec = self._build_spec()

        # Edge: no commands registered – treat as simple help
        if not spec["commands"]:
            if args_for_parse and args_for_parse[0] not in ("--help", "-h", "--version", "-V"):
                print(f"error: no commands registered, got '{args_for_parse[0]}'", file=sys.stderr)
                sys.exit(2)
            self._print_help()
            sys.exit(0)

        parsed: Optional[Dict[str, Any]] = None

        if _HAS_RUST and _rust_parse_args is not None:
            try:
                # Rust expects argv list including prog name?
                # Our parser handles both; we pass prog + args
                full_argv = [self.name] + args_for_parse
                result = _rust_parse_args(spec, full_argv)  # type: ignore[arg-type]
                # Check fast-path signal
                if isinstance(result, dict) and result.get("_velox_fast_path"):
                    output = result.get("_velox_output", "")
                    code = result.get("_velox_exit_code", 0)
                    if code == 0:
                        print(output, end="" if output.endswith("\n") else "\n")
                        sys.exit(0)
                    else:
                        print(output, file=sys.stderr, end="")
                        sys.exit(code)
                parsed = result  # type: ignore[assignment]
            except SystemExit as se:
                # Handle Rust's tuple-encoded SystemExit(2, msg) -> map to SystemExit(2) with stderr output
                if isinstance(se.code, tuple) and len(se.code) == 2 and se.code[0] == 2:
                    print(se.code[1], file=sys.stderr)
                    sys.exit(2)
                raise
            except BaseException:
                # For other exceptions, fallback to Python parsing to get nice errors
                parsed = None

        if parsed is None:
            parsed = self._fallback_parse(spec, args_for_parse)

        # Dispatch
        return self._dispatch(parsed, args_for_parse)

    def _fallback_parse(self, spec: Dict[str, Any], argv: List[str]) -> Dict[str, Any]:
        """Pure Python fallback parsing (simplified clap emulation)."""
        # Find command
        commands = {c["name"]: c for c in spec["commands"]}
        # Also allow hyphens
        command_name: Optional[str] = None
        remaining = list(argv)

        if remaining and remaining[0] in commands:
            command_name = remaining.pop(0)
        elif remaining and remaining[0].replace("-", "_") in commands:
            command_name = remaining[0].replace("-", "_")
            remaining.pop(0)
        else:
            # Handle help/version already done; if no command but single command mode, use default
            if len(commands) == 1:
                command_name = list(commands.keys())[0]
            else:
                if not remaining or remaining[0].startswith("-"):
                    # Might be global help; but we already handled
                    pass
                if not command_name:
                    # No command found
                    print(
                        f"error: unexpected argument '{remaining[0] if remaining else ''}'",
                        file=sys.stderr,
                    )
                    print(f"Try '{self.name} --help' for more information.", file=sys.stderr)
                    sys.exit(2)

        if command_name is None:
            # No command, return empty
            return {"command": None or "_velox_fast_path"}

        cmd_spec = commands[command_name]
        # Also map by long name without --
        long_map = {a["long"].lstrip("-"): a for a in cmd_spec["args"]}
        long_map.update({a["long"].lstrip("-").replace("-", "_"): a for a in cmd_spec["args"]})

        result: Dict[str, Any] = {"command": command_name}
        # Set defaults
        for a in cmd_spec["args"]:
            if a["default"] is not None and a["default"] is not REQUIRED:
                result[a["name"]] = a["default"]
            elif a["is_flag"]:
                result[a["name"]] = False

        i = 0
        while i < len(remaining):
            token = remaining[i]
            if token in ("--help", "-h", "--version", "-V"):
                i += 1
                continue
            if token.startswith("--"):
                key = token[2:]
                # Handle --key=value
                if "=" in key:
                    key, val = key.split("=", 1)
                    spec_arg = long_map.get(key) or long_map.get(key.replace("-", "_"))
                    if not spec_arg:
                        print(f"error: unexpected argument '--{key}'", file=sys.stderr)
                        sys.exit(2)
                    if spec_arg["is_flag"]:
                        result[spec_arg["name"]] = True
                    else:
                        result[spec_arg["name"]] = self._coerce(val, spec_arg["type"])
                else:
                    spec_arg = long_map.get(key) or long_map.get(key.replace("-", "_"))
                    if not spec_arg:
                        print(f"error: unexpected argument '--{key}'", file=sys.stderr)
                        sys.exit(2)
                    if spec_arg["is_flag"]:
                        result[spec_arg["name"]] = True
                    else:
                        if i + 1 >= len(remaining):
                            print(f"error: argument '--{key}' requires a value", file=sys.stderr)
                            sys.exit(2)
                        val = remaining[i + 1]
                        result[spec_arg["name"]] = self._coerce(val, spec_arg["type"])
                        i += 1
            elif token.startswith("-") and len(token) > 1:
                # Short flag(s)
                # For simplicity, handle single char
                key = token[1:]
                # Find by short
                found = None
                for a in cmd_spec["args"]:
                    if a["short"] and a["short"].lstrip("-") == key:
                        found = a
                        break
                    if a["long"].lstrip("-")[0] == key and len(key) == 1:
                        # heuristic fallback
                        pass
                if not found:
                    # Try long map first char?
                    found = long_map.get(key)
                if not found:
                    print(f"error: unexpected argument '-{key}'", file=sys.stderr)
                    sys.exit(2)
                if found["is_flag"]:
                    result[found["name"]] = True
                else:
                    if i + 1 >= len(remaining):
                        print(f"error: argument '-{key}' requires a value", file=sys.stderr)
                        sys.exit(2)
                    val = remaining[i + 1]
                    result[found["name"]] = self._coerce(val, found["type"])
                    i += 1
            else:
                # Positional – not yet supported, treat as error
                print(f"error: unexpected argument '{token}'", file=sys.stderr)
                sys.exit(2)
            i += 1

        # Validate required
        for a in cmd_spec["args"]:
            if a["required"] and a["name"] not in result:
                print(
                    f"error: the following required arguments were not provided: --{a['name'].replace('_', '-')}",
                    file=sys.stderr,
                )
                sys.exit(2)

        result["_velox_fast_path"] = False
        return result

    def _coerce(self, val: str, type_str: str) -> Any:
        if type_str == "int":
            try:
                return int(val)
            except ValueError:
                print(
                    f"error: invalid value '{val}' for '--<arg>': expected integer", file=sys.stderr
                )
                sys.exit(2)
        if type_str == "float":
            try:
                return float(val)
            except ValueError:
                print(
                    f"error: invalid value '{val}' for '--<arg>': expected float", file=sys.stderr
                )
                sys.exit(2)
        if type_str == "bool":
            return val.lower() in ("1", "true", "yes", "on")
        return val

    def _dispatch(self, parsed: Dict[str, Any], raw_argv: List[str]) -> Any:
        # Handle fast path already
        if parsed.get("_velox_fast_path"):
            output = parsed.get("_velox_output", "")
            code = parsed.get("_velox_exit_code", 0)
            if code == 0:
                print(output, end="" if output.endswith("\n") else "\n")
                sys.exit(0)
            else:
                print(output, file=sys.stderr)
                sys.exit(code)

        command_name = parsed.get("command")
        if not command_name:
            # Try to infer single command
            if len(self._commands) == 1:
                # Get the only key
                for k in self._commands.keys():
                    if "-" not in k:
                        command_name = k
                        break
            if not command_name:
                self._print_help()
                sys.exit(0)

        # Normalize hyphen vs underscore
        fn = self._commands.get(command_name) or self._commands.get(command_name.replace("-", "_"))
        if fn is None:
            # Try underscore version
            fn = self._commands.get(command_name.replace("-", "_"))
        if fn is None:
            print(f"error: unrecognized command '{command_name}'", file=sys.stderr)
            self._print_help(file=sys.stderr)
            sys.exit(2)

        spec = self._command_specs.get(command_name) or self._command_specs.get(
            command_name.replace("-", "_")
        )
        if spec is None:
            print(f"error: spec not found for '{command_name}'", file=sys.stderr)
            sys.exit(1)

        # Build kwargs for fn
        kwargs: Dict[str, Any] = {}
        sig = inspect.signature(fn)
        for param_name, param in sig.parameters.items():
            if param_name in parsed:
                kwargs[param_name] = parsed[param_name]
            else:
                # Check default handling: if param has OptionInfo with default, use parsed or fallback
                # Already handled via parsed defaults, but ensure required detection
                if param.default is not inspect.Parameter.empty and not isinstance(
                    param.default, OptionInfo
                ):
                    # Has Python default
                    if param_name not in kwargs:
                        kwargs[param_name] = param.default
                elif isinstance(param.default, OptionInfo):
                    info: OptionInfo = param.default
                    if (
                        info.default is not REQUIRED
                        and info.default is not Ellipsis
                        and param_name not in parsed
                    ):
                        kwargs[param_name] = info.default
                    elif info.is_flag and param_name not in parsed:
                        kwargs[param_name] = False

        # Merge config hierarchical: CLI > Env > File > Defaults
        # We compute config for this command
        try:
            from velox.config import Config

            # Collect defaults from spec
            defaults = {}
            for a in spec["args"]:
                if a["default"] is not None:
                    defaults[a["name"]] = str(a["default"])
            cfg = Config(self.name, defaults)
            # CLI overrides are parsed values (excluding command)
            cli_overrides = {
                k: v
                for k, v in parsed.items()
                if k not in ("command", "_velox_fast_path", "_velox_output", "_velox_exit_code")
            }
            merged = cfg.resolve(cli_overrides)
            # Inject merged into kwargs where not already set and key matches
            for k, v in merged.items():
                # Only inject if param exists and not already in kwargs via CLI
                if k in sig.parameters and k not in kwargs:
                    # Coerce based on annotation
                    try:
                        hint = sig.parameters[k].annotation
                        type_str = (
                            _type_to_str(hint) if hint is not inspect.Parameter.empty else "str"
                        )
                        kwargs[k] = self._coerce(v, type_str)
                    except Exception:
                        kwargs[k] = v
                elif k in sig.parameters and k in kwargs:
                    # CLI already wins, do nothing
                    pass
        except Exception:
            pass

        # Validate required after merge
        for arg_spec in spec["args"]:
            if arg_spec["required"] and kwargs.get(arg_spec["name"]) is None:
                print(
                    f"error: the following required arguments were not provided: --{arg_spec['name'].replace('_', '-')}",
                    file=sys.stderr,
                )
                sys.exit(2)

        try:
            return fn(**kwargs)
        except SystemExit:
            raise
        except Exception as e:
            # Map user runtime failure to exit 1 per spec POSIX compliance (0 normal, 1 runtime, 2 flag errors)
            print(f"error: {e}", file=sys.stderr)
            sys.exit(1)


def main() -> None:
    """Entry point for `velox-cli` console script."""
    # This is the management CLI that Velox itself exposes.
    # It provides `velox-cli complete generate --shell <shell>` without needing user app.

    # Fast-path: if invoked with complete generate, delegate to Velox's completion logic
    app = Velox(name="velox-cli", version="1.0.0", help="VeloxCLI management tool")

    @app.command()
    def complete() -> None:
        """Generate shell completions (use: velox-cli complete generate --shell <shell>)."""
        pass

    # If no args, show help and exit 0 (fast-path <10ms)
    if len(sys.argv) == 1:
        app._print_help()
        sys.exit(0)

    # Let Velox handle dispatch – it already implements `complete generate` fast path
    app.run()
