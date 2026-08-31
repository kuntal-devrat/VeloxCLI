#![deny(unsafe_code)]

use clap::{value_parser, Arg, ArgAction, Command};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyString};
use std::collections::HashMap;

/// Convert Python list of strings to Vec<String> with proper error handling
fn pylist_to_vec(list: &Bound<'_, PyList>) -> PyResult<Vec<String>> {
    let mut vec = Vec::with_capacity(list.len());
    for item in list.iter() {
        let s = item.downcast::<PyString>()?.to_string();
        vec.push(s);
    }
    Ok(vec)
}

/// Build a `clap::Command` from a Python spec dict.
/// Spec format expected from Python Velox layer:
/// {
///   "name": "app",
///   "version": "1.0.0",
///   "about": "...",
///   "commands": [
///     {"name": "production_push", "about": "...", "args": [ {...}, ... ] }
///   ],
///   "global_args": [ {...} ]
/// }
///
/// Arg spec:
/// {
///   "name": "env",
///   "type": "str"|"int"|"float"|"bool",
///   "help": "...",
///   "required": bool,
///   "default": Optional[str/int/...],
///   "long": Optional[str]  e.g. "--dry-run",
///   "short": Optional[str] e.g. "-r",
///   "is_flag": bool,
///   "choices": Optional[list]
/// }
pub fn build_command_from_spec(spec: &Bound<'_, PyDict>) -> PyResult<Command> {
    let name: String = spec
        .get_item("name")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_else(|| "velox".to_string());

    let version: String = spec
        .get_item("version")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_else(|| "1.0.0".to_string());

    let about: String = spec
        .get_item("about")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_default();

    let mut cmd = Command::new(name.clone())
        .version(version)
        .about(about)
        .arg_required_else_help(false)
        .disable_help_flag(false)
        .disable_version_flag(false)
        .propagate_version(true);

    // Global args
    if let Some(global_args) = spec.get_item("global_args")? {
        if let Ok(list) = global_args.downcast::<PyList>() {
            for arg_spec in list.iter() {
                if let Ok(d) = arg_spec.downcast::<PyDict>() {
                    let arg = build_arg_from_spec(&d)?;
                    cmd = cmd.arg(arg);
                }
            }
        }
    }

    // Subcommands
    if let Some(commands) = spec.get_item("commands")? {
        if let Ok(list) = commands.downcast::<PyList>() {
            for cmd_spec in list.iter() {
                if let Ok(d) = cmd_spec.downcast::<PyDict>() {
                    let sub = build_subcommand_from_spec(&d)?;
                    cmd = cmd.subcommand(sub);
                }
            }
        }
    } else if let Some(args) = spec.get_item("args")? {
        // Single-command mode: args directly on root
        if let Ok(list) = args.downcast::<PyList>() {
            for arg_spec in list.iter() {
                if let Ok(d) = arg_spec.downcast::<PyDict>() {
                    let arg = build_arg_from_spec(&d)?;
                    cmd = cmd.arg(arg);
                }
            }
        }
    }

    // Also support top-level "args" as alias for global (validation only)
    let _ = spec.get_item("args")?;

    // Add built-in completion subcommand for spec-driven apps
    // `velox-cli complete generate --shell <SHELL>`
    // We keep it optional: if not already present, add it.
    let has_complete = cmd.get_subcommands().any(|c| c.get_name() == "complete");
    if !has_complete {
        let complete_cmd = Command::new("complete")
            .about("Generate shell completions")
            .subcommand(
                Command::new("generate")
                    .about("Generate completion script")
                    .arg(
                        Arg::new("shell")
                            .long("shell")
                            .short('s')
                            .required(true)
                            .value_parser(["bash", "zsh", "fish", "powershell", "elvish"])
                            .help("Target shell"),
                    ),
            );
        cmd = cmd.subcommand(complete_cmd);
    }

    Ok(cmd)
}

fn build_subcommand_from_spec(spec: &Bound<'_, PyDict>) -> PyResult<Command> {
    let name: String = spec
        .get_item("name")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_else(|| "command".to_string());

    let about: String = spec
        .get_item("about")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_default();

    let mut cmd = Command::new(name)
        .about(about)
        .arg_required_else_help(false);

    if let Some(args) = spec.get_item("args")? {
        if let Ok(list) = args.downcast::<PyList>() {
            for arg_spec in list.iter() {
                if let Ok(d) = arg_spec.downcast::<PyDict>() {
                    let arg = build_arg_from_spec(&d)?;
                    cmd = cmd.arg(arg);
                }
            }
        }
    }

    // Nested subcommands (for future)
    if let Some(subs) = spec.get_item("commands")? {
        if let Ok(list) = subs.downcast::<PyList>() {
            for sub_spec in list.iter() {
                if let Ok(d) = sub_spec.downcast::<PyDict>() {
                    let sub = build_subcommand_from_spec(&d)?;
                    cmd = cmd.subcommand(sub);
                }
            }
        }
    }

    Ok(cmd)
}

fn build_arg_from_spec(spec: &Bound<'_, PyDict>) -> PyResult<Arg> {
    let name: String = spec
        .get_item("name")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_else(|| "arg".to_string());

    let help: String = spec
        .get_item("help")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_default();

    let required: bool = spec
        .get_item("required")?
        .map(|v| v.extract::<bool>())
        .transpose()?
        .unwrap_or(false);

    let type_str: String = spec
        .get_item("type")?
        .map(|v| v.extract::<String>())
        .transpose()?
        .unwrap_or_else(|| "str".to_string());

    let is_flag: bool = spec
        .get_item("is_flag")?
        .map(|v| v.extract::<bool>())
        .transpose()?
        .unwrap_or(false);

    let long_opt: Option<String> = match spec.get_item("long")? {
        Some(v) if !v.is_none() => Some(v.extract::<String>()?),
        _ => None,
    };

    let short_opt: Option<String> = match spec.get_item("short")? {
        Some(v) if !v.is_none() => Some(v.extract::<String>()?),
        _ => None,
    };

    let default_val: Option<String> = if let Some(v) = spec.get_item("default")? {
        if v.is_none() {
            None
        } else {
            Some(v.str()?.to_string())
        }
    } else {
        None
    };

    // Infer long/short if not provided: --<name> with underscores to hyphens
    let inferred_long = format!("--{}", name.replace('_', "-"));
    let long = long_opt.unwrap_or(inferred_long);

    let mut arg = Arg::new(name.clone()).help(help).required(required);

    // Apply long/short
    // Clap expects long without -- prefix
    let long_trimmed = long.trim_start_matches('-').to_string();
    if is_flag || type_str == "bool" {
        arg = arg.long(long_trimmed).action(ArgAction::SetTrue);
        if let Some(s) = short_opt {
            let ch = s.trim_start_matches('-').chars().next().unwrap_or(' ');
            if ch != ' ' {
                arg = arg.short(ch);
            }
        } else if name.len() == 1 {
            // single char name could be short
        }
    } else {
        arg = arg.long(long_trimmed).action(ArgAction::Set);
        if let Some(s) = short_opt {
            let ch = s.trim_start_matches('-').chars().next().unwrap_or(' ');
            if ch != ' ' {
                arg = arg.short(ch);
            }
        }
        // Type-specific value parsers – we keep as string and let Python coerce,
        // but we add basic validation via clap value_parser for help messages.
        match type_str.as_str() {
            "int" => {
                arg = arg.value_parser(value_parser!(i64));
            }
            "float" => {
                arg = arg.value_parser(value_parser!(f64));
            }
            _ => {
                arg = arg.value_parser(value_parser!(String));
            }
        }

        if let Some(def) = default_val {
            // For bool false defaults, skip; else set default
            if !(is_flag && def == "False") {
                // Clap expects default as string
                // We need to handle Python's None vs string "None"
                if def != "None" && !def.is_empty() {
                    // Use leak to get 'static str – not ideal but okay for demo;
                    // Instead we use .default_value which clones.
                    arg = arg.default_value(def).required(false);
                }
            }
        }

        // Choices
        if let Some(choices_val) = spec.get_item("choices")? {
            if let Ok(list) = choices_val.downcast::<PyList>() {
                let choices: Vec<String> = list
                    .iter()
                    .filter_map(|v| v.extract::<String>().ok())
                    .collect();
                if !choices.is_empty() {
                    arg = arg.value_parser(choices);
                }
            }
        }
    }

    Ok(arg)
}

/// Fast-path short-circuit: Check if args contain pure static commands
/// that can be resolved in Rust without importing Python app modules.
/// Returns Some(output) if handled, None if should proceed to Python.
pub fn fast_path_check(args: &[String], cmd: &mut Command) -> Option<(String, i32)> {
    // Need to check for --help, -h, --version, -V, and completion generation
    // We do a cheap scan without full clap parsing to ensure <10ms path
    let has_help = args.iter().any(|a| a == "--help" || a == "-h");
    let has_version = args.iter().any(|a| a == "--version" || a == "-V");

    if has_help {
        let mut buf = Vec::new();
        // Clap's debug_assert will check; we render help
        let _ = cmd.write_help(&mut buf);
        let help_text = String::from_utf8_lossy(&buf).to_string();
        return Some((help_text, 0));
    }

    if has_version {
        let version = cmd.get_version().unwrap_or("0.0.0").to_string();
        let name = cmd.get_name().to_string();
        return Some((format!("{} {}\n", name, version), 0));
    }

    // Check for completion generation: `complete generate --shell <shell>`
    // This is also fast-path per PRD 3.3
    if args.len() >= 3
        && args.contains(&"complete".to_string())
        && args.contains(&"generate".to_string())
    {
        // Find shell value
        let mut shell_opt: Option<String> = None;
        for (i, a) in args.iter().enumerate() {
            if a == "--shell" || a == "-s" {
                if let Some(next) = args.get(i + 1) {
                    shell_opt = Some(next.clone());
                }
            } else if a.starts_with("--shell=") {
                shell_opt = Some(a.trim_start_matches("--shell=").to_string());
            }
        }
        if let Some(shell_str) = shell_opt {
            if let Some(shell) = crate::completion::shell_from_str(&shell_str) {
                let output = crate::completion::generate_completion_for_command(cmd, shell);
                return Some((output, 0));
            } else {
                return Some((format!("error: unsupported shell '{}'\n", shell_str), 2));
            }
        }
    }

    None
}

/// Main parsing entry point exposed to Python.
/// Takes spec dict and argv list, returns dict of parsed values or raises SystemExit(2) on error.
#[pyfunction]
pub fn parse_args(
    py: Python<'_>,
    spec: Bound<'_, PyDict>,
    argv: Bound<'_, PyList>,
) -> PyResult<PyObject> {
    let args_vec = pylist_to_vec(&argv)?;
    // Build command
    let mut cmd = build_command_from_spec(&spec)?;

    // Fast-path check before heavy parsing
    if let Some((output, code)) = fast_path_check(&args_vec, &mut cmd) {
        // Print to stdout/stderr via Python's sys.stdout to keep test capture
        // But also allow Rust to handle if needed – we return special dict signaling fast path
        let dict = PyDict::new_bound(py);
        dict.set_item("_velox_fast_path", true)?;
        dict.set_item("_velox_output", output)?;
        dict.set_item("_velox_exit_code", code)?;
        return Ok(dict.into());
    }

    // Release GIL during clap parsing for performance (even though it's milliseconds)
    let parse_result = py.allow_threads(|| {
        // Clap expects first arg to be bin name; ensure it is present
        let mut clap_args = args_vec.clone();
        if clap_args.is_empty() {
            clap_args.push("velox".to_string());
        }
        cmd.try_get_matches_from(clap_args)
    });

    match parse_result {
        Ok(matches) => {
            let result = PyDict::new_bound(py);
            // Build type map for safe extraction without panicking on mismatched generic types
            let mut type_map: std::collections::HashMap<String, String> =
                std::collections::HashMap::new();
            if let Ok(Some(commands_val)) = spec.get_item("commands") {
                if let Ok(list) = commands_val.downcast::<PyList>() {
                    for cmd_spec in list.iter() {
                        if let Ok(d) = cmd_spec.downcast::<PyDict>() {
                            if let Ok(Some(args_val)) = d.get_item("args") {
                                if let Ok(arg_list) = args_val.downcast::<PyList>() {
                                    for a in arg_list.iter() {
                                        if let Ok(ad) = a.downcast::<PyDict>() {
                                            if let Ok(Some(name_val)) = ad.get_item("name") {
                                                if let Ok(name) = name_val.extract::<String>() {
                                                    let t = ad
                                                        .get_item("type")
                                                        .ok()
                                                        .flatten()
                                                        .and_then(|v| {
                                                            if v.is_none() {
                                                                None
                                                            } else {
                                                                v.extract::<String>().ok()
                                                            }
                                                        })
                                                        .unwrap_or_else(|| "str".to_string());
                                                    type_map.insert(name, t);
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            // Also check top-level args (single-command mode)
            if let Ok(Some(args_val)) = spec.get_item("args") {
                if let Ok(arg_list) = args_val.downcast::<PyList>() {
                    for a in arg_list.iter() {
                        if let Ok(ad) = a.downcast::<PyDict>() {
                            if let Ok(Some(name_val)) = ad.get_item("name") {
                                if let Ok(name) = name_val.extract::<String>() {
                                    let t = ad
                                        .get_item("type")
                                        .ok()
                                        .flatten()
                                        .and_then(|v| {
                                            if v.is_none() {
                                                None
                                            } else {
                                                v.extract::<String>().ok()
                                            }
                                        })
                                        .unwrap_or_else(|| "str".to_string());
                                    type_map.insert(name, t);
                                }
                            }
                        }
                    }
                }
            }

            // Helper to extract typed value safely
            let insert_typed =
                |dict: &Bound<'_, PyDict>, key: &str, m: &clap::ArgMatches| -> PyResult<()> {
                    if key == "help" || key == "version" {
                        return Ok(());
                    }
                    let typ = type_map.get(key).map(|s| s.as_str()).unwrap_or("str");
                    match typ {
                        "int" => {
                            if let Some(v) = m.get_one::<i64>(key) {
                                dict.set_item(key, *v)?;
                            }
                        }
                        "float" => {
                            if let Some(v) = m.get_one::<f64>(key) {
                                dict.set_item(key, *v)?;
                            }
                        }
                        "bool" => {
                            if let Some(v) = m.get_one::<bool>(key) {
                                dict.set_item(key, *v)?;
                            }
                        }
                        _ => {
                            if let Some(v) = m.get_one::<String>(key) {
                                dict.set_item(key, v.clone())?;
                            }
                        }
                    }
                    Ok(())
                };

            // Handle subcommand
            if let Some((sub_name, sub_matches)) = matches.subcommand() {
                result.set_item("command", sub_name)?;

                // Check if subcommand is `complete generate` – though fast_path already handled,
                // we also handle here for completeness
                if sub_name == "complete" {
                    if let Some((gen_name, gen_matches)) = sub_matches.subcommand() {
                        if gen_name == "generate" {
                            if let Some(shell) = gen_matches.get_one::<String>("shell") {
                                // Generate completion for the root command (rebuild)
                                let mut root_cmd = build_command_from_spec(&spec)?;
                                if let Some(shell_enum) = crate::completion::shell_from_str(shell) {
                                    let out = crate::completion::generate_completion_for_command(
                                        &mut root_cmd,
                                        shell_enum,
                                    );
                                    result.set_item("_velox_fast_path", true)?;
                                    result.set_item("_velox_output", out)?;
                                    result.set_item("_velox_exit_code", 0)?;
                                    return Ok(result.into());
                                }
                            }
                        }
                    }
                }

                // Extract args for subcommand
                for id in sub_matches.ids() {
                    let key = id.as_str();
                    insert_typed(&result, key, sub_matches)?;
                }

                // Also include top-level matches (global args)
                for id in matches.ids() {
                    if id.as_str() == "complete" {
                        continue;
                    }
                    let key = id.as_str();
                    if result.contains(key)? {
                        continue;
                    }
                    insert_typed(&result, key, &matches)?;
                }
            } else {
                // No subcommand: extract root args
                for id in matches.ids() {
                    let key = id.as_str();
                    insert_typed(&result, key, &matches)?;
                }
            }
            result.set_item("_velox_fast_path", false)?;
            Ok(result.into())
        }
        Err(e) => {
            // Map clap error to SystemExit(2) per spec 5.1
            // Use clap's formatted error message (color disabled for test stability)
            let msg = e.to_string();
            // Also include help if error kind is DisplayHelp
            Err(crate::error::VeloxError::ParseError(msg).into())
        }
    }
}

/// Fast-path only helper: quickly test if argv would trigger help/version
#[pyfunction]
pub fn is_fast_path(argv: Bound<'_, PyList>) -> PyResult<bool> {
    let args = pylist_to_vec(&argv)?;
    Ok(args
        .iter()
        .any(|a| a == "--help" || a == "-h" || a == "--version" || a == "-V"))
}

/// Generate help text for a given spec without parsing argv
#[pyfunction]
pub fn get_help_text(spec: Bound<'_, PyDict>) -> PyResult<String> {
    let mut cmd = build_command_from_spec(&spec)?;
    let mut buf = Vec::new();
    cmd.write_help(&mut buf)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
    Ok(String::from_utf8_lossy(&buf).to_string())
}

/// Generate version string
#[pyfunction]
pub fn get_version_text(spec: Bound<'_, PyDict>) -> PyResult<String> {
    let cmd = build_command_from_spec(&spec)?;
    let name = cmd.get_name().to_string();
    let version = cmd.get_version().unwrap_or("0.0.0").to_string();
    Ok(format!("{} {}", name, version))
}

/// Expose argv parsing that returns structured dict for testing
#[pyfunction]
pub fn parse_args_json(spec: Bound<'_, PyDict>, argv: Bound<'_, PyList>) -> PyResult<String> {
    let py = spec.py();
    let obj = parse_args(py, spec, argv)?;
    let dict = obj.downcast_bound::<PyDict>(py)?;
    let json_str = serde_json::to_string_pretty(
        &dict
            .iter()
            .map(|(k, v)| {
                (
                    k.to_string(),
                    v.str().map(|s| s.to_string()).unwrap_or_default(),
                )
            })
            .collect::<HashMap<String, String>>(),
    )
    .unwrap_or_else(|_| "{}".to_string());
    Ok(json_str)
}
