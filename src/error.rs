#![deny(unsafe_code)]

use pyo3::exceptions::{PyRuntimeError, PySystemExit};
use pyo3::prelude::*;
use thiserror::Error;

#[derive(Error, Debug)]
pub enum VeloxError {
    #[error("argument parsing failed: {0}")]
    ParseError(String),

    #[error("configuration error: {0}")]
    ConfigError(String),

    #[error("UI engine error: {0}")]
    UiError(String),

    #[error("completion generation error: {0}")]
    CompletionError(String),

    #[error("interrupted")]
    Interrupted,

    #[error("internal error: {0}")]
    Internal(String),
}

impl From<VeloxError> for PyErr {
    fn from(err: VeloxError) -> Self {
        match err {
            VeloxError::ParseError(msg) => {
                // Clap parse failures map to SystemExit(2) per spec Compliance 5.1
                // We create SystemExit with code 2 and message formatted as clap would.
                PySystemExit::new_err((2, msg))
            }
            VeloxError::Interrupted => PySystemExit::new_err((130, "interrupted")),
            VeloxError::ConfigError(msg) => PyRuntimeError::new_err(msg),
            VeloxError::UiError(msg) => PyRuntimeError::new_err(msg),
            VeloxError::CompletionError(msg) => PyRuntimeError::new_err(msg),
            VeloxError::Internal(msg) => PyRuntimeError::new_err(msg),
        }
    }
}

/// Helper to map `Result<T, VeloxError>` into `PyResult<T>` with proper exit codes.
pub fn map_parse_error<T>(result: Result<T, String>) -> PyResult<T> {
    result.map_err(|msg| VeloxError::ParseError(msg).into())
}
