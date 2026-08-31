#![deny(unsafe_code)]

use clap::{arg, value_parser, Command};
use clap_complete::{generate, shells, Shell};
use pyo3::prelude::*;
use std::io::Cursor;

/// Generate shell completion script for the given shell.
/// Production Boundary: Must generate static scripts with `velox-cli complete generate --shell zsh`
/// to prevent spawning heavy Python runtime on every <TAB>.
#[pyfunction]
pub fn generate_completion(shell: String, app_name: String, version: String) -> PyResult<String> {
    let mut cmd = build_base_command(&app_name, &version);
    // Add the `complete` subcommand structure for generation – we generate for the root cmd
    let shell_enum = parse_shell(&shell)?;
    let mut buf = Cursor::new(Vec::new());
    generate(shell_enum, &mut cmd, app_name.clone(), &mut buf);
    let output = String::from_utf8(buf.into_inner())
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("utf8 error: {}", e)))?;
    Ok(output)
}

fn parse_shell(shell: &str) -> PyResult<Shell> {
    match shell.to_lowercase().as_str() {
        "bash" => Ok(Shell::Bash),
        "zsh" => Ok(Shell::Zsh),
        "fish" => Ok(Shell::Fish),
        "powershell" | "power-shell" | "ps" => Ok(Shell::PowerShell),
        "elvish" => Ok(Shell::Elvish),
        _ => Err(pyo3::exceptions::PyValueError::new_err(format!(
            "unsupported shell '{}'; choose from bash, zsh, fish, powershell, elvish",
            shell
        ))),
    }
}

fn build_base_command(name: &str, version: &str) -> Command {
    Command::new(name.to_string())
        .version(version.to_string())
        .about(format!("{} - powered by VeloxCLI", name))
        .arg(
            arg!(-v --verbose "Enable verbose output")
                .value_parser(value_parser!(bool))
                .required(false),
        )
}

/// Rust-native completion generation used by parser when `complete` subcommand is invoked.
/// This is called from Rust short-circuit path before Python imports.
pub fn generate_completion_for_command(cmd: &mut Command, shell: Shell) -> String {
    let mut buf = Cursor::new(Vec::new());
    let bin_name = cmd.get_name().to_string();
    generate(shell, cmd, bin_name, &mut buf);
    String::from_utf8_lossy(&buf.into_inner()).to_string()
}

/// Helper to check if shell string is valid and return Shell
pub fn shell_from_str(s: &str) -> Option<Shell> {
    match s.to_lowercase().as_str() {
        "bash" => Some(Shell::Bash),
        "zsh" => Some(Shell::Zsh),
        "fish" => Some(Shell::Fish),
        "powershell" => Some(Shell::PowerShell),
        "elvish" => Some(Shell::Elvish),
        _ => None,
    }
}

// Re-export shells for possible Python introspection
pub use shells::{Bash, Elvish, Fish, PowerShell, Zsh};
