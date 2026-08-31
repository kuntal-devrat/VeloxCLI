#![deny(unsafe_code)]
#![warn(clippy::all)]
#![allow(clippy::useless_conversion)]
#![allow(clippy::needless_borrow)]
#![allow(clippy::new_without_default)]
#![allow(clippy::needless_range_loop)]
#![allow(clippy::single_char_add_str)]
#![allow(clippy::lint_groups_priority)]

use pyo3::prelude::*;

pub mod completion;
pub mod config;
pub mod error;
pub mod parser;
pub mod ui;

/// VeloxCLI Core Engine – PyO3 initialization module.
/// Registers Python extension sub-modules per AGENTS.md System Module Allocation Matrix:
/// - parser.rs -> Clap Command factory
/// - ui/ -> terminal controls, crossterm bindings, layouts
/// - config.rs -> multi-source merging
/// - completion.rs -> clap_complete
#[pymodule]
fn _velox(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Install SIGINT handler that restores terminal state
    // This must be captured on native Rust thread per Compliance 5.2
    install_sigint_handler();

    // Parser submodule
    m.add_function(wrap_pyfunction!(parser::parse_args, m)?)?;
    m.add_function(wrap_pyfunction!(parser::is_fast_path, m)?)?;
    m.add_function(wrap_pyfunction!(parser::get_help_text, m)?)?;
    m.add_function(wrap_pyfunction!(parser::get_version_text, m)?)?;
    m.add_function(wrap_pyfunction!(parser::parse_args_json, m)?)?;

    // Config submodule
    m.add_function(wrap_pyfunction!(config::resolve_config, m)?)?;
    m.add_function(wrap_pyfunction!(config::load_config, m)?)?;

    // Completion submodule
    m.add_function(wrap_pyfunction!(completion::generate_completion, m)?)?;

    // UI submodule
    m.add_function(wrap_pyfunction!(ui::engine::create_ui_engine, m)?)?;
    m.add_function(wrap_pyfunction!(ui::engine::ui_tick, m)?)?;
    m.add_function(wrap_pyfunction!(ui::table::render_table_py, m)?)?;
    m.add_function(wrap_pyfunction!(ui::table::table_benchmark, m)?)?;
    m.add_function(wrap_pyfunction!(ui::table::truecolor_ansi, m)?)?;
    m.add_function(wrap_pyfunction!(ui::markdown::render_markdown_py, m)?)?;

    // Progress – exposed as class
    m.add_class::<ui::progress::ProgressHandle>()?;
    m.add_class::<ui::engine::UiHandle>()?;

    // Version info
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add("__rust_version__", env!("CARGO_PKG_RUST_VERSION"))?;

    // Expose fast check helper for Python fast-path without spec
    m.add_function(wrap_pyfunction!(fast_path_version_check, m)?)?;

    Ok(())
}

#[pyfunction]
fn fast_path_version_check(
    argv: Vec<String>,
    version: String,
    name: String,
) -> PyResult<Option<String>> {
    if argv.iter().any(|a| a == "--version" || a == "-V") {
        Ok(Some(format!("{} {}\n", name, version)))
    } else if argv.iter().any(|a| a == "--help" || a == "-h") {
        Ok(Some(format!(
            "Usage: {} [OPTIONS] [COMMAND]\nTry '{} --help' for more information.\n",
            name, name
        )))
    } else {
        Ok(None)
    }
}

fn install_sigint_handler() {
    // Use ctrlc crate to capture SIGINT / Ctrl+C instantly on native thread
    // Must restore terminal alternative screen buffering, show cursor, exit cleanly
    // without Python traceback dumps per Compliance 5.2
    let _ = ctrlc::set_handler(move || {
        // Restore terminal
        let _ = crossterm::terminal::disable_raw_mode();
        let mut stdout = std::io::stdout();
        let _ = crossterm::execute!(
            stdout,
            crossterm::terminal::LeaveAlternateScreen,
            crossterm::cursor::Show
        );
        // Exit with 130 (SIGINT) without traceback
        std::process::exit(130);
    });
}
