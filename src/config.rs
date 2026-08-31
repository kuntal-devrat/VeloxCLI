#![deny(unsafe_code)]

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyString};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::env;
use std::path::{Path, PathBuf};

/// Hierarchical priority:
/// CLI Flags > Environment Variables (VELOX_APP_VAR) > Local Config File (TOML/JSON) > Application Defaults
///
/// This module implements the Rust-side resolution instantly without Python imports.

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct VeloxConfig {
    #[serde(default)]
    pub values: HashMap<String, String>,
}

impl VeloxConfig {
    pub fn new() -> Self {
        Self {
            values: HashMap::new(),
        }
    }

    pub fn insert(&mut self, key: String, value: String) {
        self.values.insert(key, value);
    }

    pub fn get(&self, key: &str) -> Option<&String> {
        self.values.get(key)
    }
}

/// Discover .velox.toml / .velox.json / velox.toml / velox.json
/// Searches: current dir -> parents -> $HOME
pub fn discover_config_file(app_name: &str) -> Option<PathBuf> {
    let candidates = [
        format!(".{}.toml", app_name.to_lowercase()),
        format!(".{}.json", app_name.to_lowercase()),
        ".velox.toml".to_string(),
        ".velox.json".to_string(),
        "velox.toml".to_string(),
        "velox.json".to_string(),
    ];

    // Start from current dir and walk up
    let mut current = env::current_dir().ok()?;
    loop {
        for candidate in &candidates {
            let p = current.join(candidate);
            if p.exists() {
                return Some(p);
            }
        }
        match current.parent() {
            Some(parent) => current = parent.to_path_buf(),
            None => break,
        }
    }

    // Check HOME
    if let Ok(home) = env::var("HOME").or_else(|_| env::var("USERPROFILE")) {
        let home_path = PathBuf::from(home);
        for candidate in &candidates {
            let p = home_path.join(candidate);
            if p.exists() {
                return Some(p);
            }
        }
    }

    None
}

pub fn load_config_file(path: &Path) -> Result<HashMap<String, String>, String> {
    let content = std::fs::read_to_string(path)
        .map_err(|e| format!("failed to read {}: {}", path.display(), e))?;

    let ext = path.extension().and_then(|s| s.to_str()).unwrap_or("");
    match ext {
        "toml" => {
            let parsed: toml::Value =
                toml::from_str(&content).map_err(|e| format!("toml parse error: {}", e))?;
            flatten_toml_value(&parsed, "")
        }
        "json" => {
            let parsed: serde_json::Value =
                serde_json::from_str(&content).map_err(|e| format!("json parse error: {}", e))?;
            flatten_json_value(&parsed, "")
        }
        _ => Err(format!("unsupported config extension: {}", ext)),
    }
}

fn flatten_toml_value(
    value: &toml::Value,
    prefix: &str,
) -> Result<HashMap<String, String>, String> {
    let mut map = HashMap::new();
    match value {
        toml::Value::Table(table) => {
            for (k, v) in table {
                let new_key = if prefix.is_empty() {
                    k.clone()
                } else {
                    format!("{}_{}", prefix, k)
                };
                let inner = flatten_toml_value(v, &new_key)?;
                map.extend(inner);
            }
        }
        _ => {
            let s = match value {
                toml::Value::String(s) => s.clone(),
                toml::Value::Integer(i) => i.to_string(),
                toml::Value::Float(f) => f.to_string(),
                toml::Value::Boolean(b) => b.to_string(),
                toml::Value::Datetime(d) => d.to_string(),
                toml::Value::Array(arr) => {
                    // Serialize arrays as JSON strings for simplicity
                    serde_json::to_string(arr).unwrap_or_else(|_| format!("{:?}", arr))
                }
                toml::Value::Table(_) => unreachable!(),
            };
            map.insert(prefix.to_string(), s);
        }
    }
    Ok(map)
}

fn flatten_json_value(
    value: &serde_json::Value,
    prefix: &str,
) -> Result<HashMap<String, String>, String> {
    let mut map = HashMap::new();
    match value {
        serde_json::Value::Object(obj) => {
            for (k, v) in obj {
                let new_key = if prefix.is_empty() {
                    k.clone()
                } else {
                    format!("{}_{}", prefix, k)
                };
                let inner = flatten_json_value(v, &new_key)?;
                map.extend(inner);
            }
        }
        _ => {
            let s = match value {
                serde_json::Value::String(s) => s.clone(),
                serde_json::Value::Number(n) => n.to_string(),
                serde_json::Value::Bool(b) => b.to_string(),
                serde_json::Value::Null => String::new(),
                serde_json::Value::Array(arr) => serde_json::to_string(arr).unwrap_or_default(),
                serde_json::Value::Object(_) => unreachable!(),
            };
            if !prefix.is_empty() {
                map.insert(prefix.to_string(), s);
            }
        }
    }
    Ok(map)
}

/// Load environment variables with prefix VELOX_<APP>_
pub fn load_env_vars(app_name: &str) -> HashMap<String, String> {
    let prefix = format!("VELOX_{}_", app_name.to_uppercase());
    let mut map = HashMap::new();
    for (key, value) in env::vars() {
        if key.starts_with(&prefix) {
            let stripped = key[prefix.len()..].to_lowercase();
            map.insert(stripped, value);
        } else if key.starts_with("VELOX_") && app_name.is_empty() {
            // Fallback for generic VELOX_ prefix
            let stripped = key["VELOX_".len()..].to_lowercase();
            map.insert(stripped, value);
        }
    }
    map
}

/// Full merge: CLI > Env > File > Defaults
/// `cli_args` is already parsed matches, but here we work with generic dicts.
/// This function is exposed to Python for introspection and also used internally.
#[pyfunction]
#[pyo3(signature = (app_name, defaults=None, cli_overrides=None))]
pub fn resolve_config<'a>(
    py: Python<'a>,
    app_name: String,
    defaults: Option<Bound<'a, PyDict>>,
    cli_overrides: Option<Bound<'a, PyDict>>,
) -> PyResult<Bound<'a, PyDict>> {
    let result = PyDict::new_bound(py);

    // 1. Defaults (lowest priority)
    if let Some(d) = defaults {
        for (k, v) in d.iter() {
            let key = k.downcast::<PyString>()?.to_string();
            let val = v.str()?.to_string();
            result.set_item(key, val)?;
        }
    }

    // 2. Config file
    if let Some(path) = discover_config_file(&app_name) {
        if let Ok(file_map) = load_config_file(&path) {
            for (k, v) in file_map {
                result.set_item(k, v)?;
            }
        }
    }

    // 3. Env vars
    let env_map = load_env_vars(&app_name);
    for (k, v) in env_map {
        result.set_item(k, v)?;
    }

    // 4. CLI overrides (highest)
    if let Some(cli) = cli_overrides {
        for (k, v) in cli.iter() {
            let key = k.downcast::<PyString>()?.to_string();
            let val = v.str()?.to_string();
            result.set_item(key, val)?;
        }
    }

    Ok(result)
}

/// Exposed helper: discover and parse config file, returns dict
#[pyfunction]
pub fn load_config(py: Python<'_>, app_name: String) -> PyResult<Bound<'_, PyDict>> {
    let dict = PyDict::new_bound(py);
    if let Some(path) = discover_config_file(&app_name) {
        match load_config_file(&path) {
            Ok(map) => {
                for (k, v) in map {
                    dict.set_item(k, v)?;
                }
                dict.set_item("__config_path__", path.to_string_lossy().to_string())?;
            }
            Err(e) => {
                // Non-fatal: expose error but don't panic
                dict.set_item("__config_error__", e)?;
            }
        }
    }
    Ok(dict)
}

pub fn merge_for_parsing(
    app_name: &str,
    defaults: &HashMap<String, String>,
) -> HashMap<String, String> {
    let mut merged = defaults.clone();

    if let Some(path) = discover_config_file(app_name) {
        if let Ok(file_map) = load_config_file(&path) {
            for (k, v) in file_map {
                merged.insert(k, v);
            }
        }
    }

    let env_map = load_env_vars(app_name);
    for (k, v) in env_map {
        merged.insert(k, v);
    }

    merged
}
