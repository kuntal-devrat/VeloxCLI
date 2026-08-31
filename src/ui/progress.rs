#![deny(unsafe_code)]

use crossbeam_channel::{unbounded, Receiver, Sender};
use pyo3::prelude::*;
use std::sync::{
    atomic::{AtomicBool, AtomicU64, Ordering},
    Arc,
};
use std::thread;
use std::time::Duration;

use super::engine::{UiEngine, UiMessage};

/// Progress-specific messages – internal helper that wraps UiMessage
#[derive(Debug, Clone)]
pub enum ProgressMessage {
    Add {
        task_id: usize,
        description: String,
        total: u64,
    },
    Update {
        task_id: usize,
        advance: u64,
        completed: Option<u64>,
        description: Option<String>,
    },
    Remove {
        task_id: usize,
    },
    Shutdown,
}

/// Handle for Python Progress context manager.
/// Mirrors Rich's Progress API: with Progress() as p: task = p.add_task(...)
#[pyclass]
pub struct ProgressHandle {
    next_id: Arc<AtomicU64>,
    sender: Sender<UiMessage>,
    shutdown: Arc<AtomicBool>,
    // Track tasks locally for fast reads
    tasks: std::collections::HashMap<usize, (String, u64, u64)>,
}

#[pymethods]
impl ProgressHandle {
    #[new]
    fn new() -> PyResult<Self> {
        // Create underlying UI engine channel
        let (sender, receiver) = unbounded::<UiMessage>();
        let shutdown = Arc::new(AtomicBool::new(false));
        let shutdown_clone = shutdown.clone();

        // Spawn background thread isolated for progress rendering at 60 FPS
        thread::Builder::new()
            .name("velox-progress-thread".to_string())
            .spawn(move || {
                let engine = UiEngine::new(receiver, shutdown_clone);
                engine.run();
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;

        Ok(Self {
            next_id: Arc::new(AtomicU64::new(1)),
            sender,
            shutdown,
            tasks: std::collections::HashMap::new(),
        })
    }

    #[pyo3(signature = (description, total=None))]
    fn add_task(&mut self, description: String, total: Option<u64>) -> PyResult<usize> {
        let total_val = total.unwrap_or(100);
        let id = self.next_id.fetch_add(1, Ordering::SeqCst) as usize;
        self.tasks.insert(id, (description.clone(), 0, total_val));
        self.sender
            .send(UiMessage::ProgressAdd {
                task_id: id,
                description,
                total: total_val,
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(id)
    }

    #[pyo3(signature = (task_id, advance=None, completed=None, description=None, total=None))]
    fn update(
        &mut self,
        task_id: usize,
        advance: Option<u64>,
        completed: Option<u64>,
        description: Option<String>,
        total: Option<u64>,
    ) -> PyResult<()> {
        let entry = self.tasks.get_mut(&task_id);
        if let Some((desc, current, tot)) = entry {
            if let Some(d) = description.clone() {
                *desc = d;
            }
            if let Some(c) = completed {
                *current = c;
            } else if let Some(a) = advance {
                *current = current.saturating_add(a);
            }
            if let Some(t) = total {
                *tot = t;
            }
            let cur = *current;
            let tot_val = *tot;
            let desc_clone = desc.clone();
            // Send update without holding GIL
            self.sender
                .send(UiMessage::ProgressUpdate {
                    task_id,
                    current: cur,
                    total: tot_val,
                    description: desc_clone,
                })
                .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        } else {
            return Err(pyo3::exceptions::PyKeyError::new_err(format!(
                "task {} not found",
                task_id
            )));
        }
        Ok(())
    }

    fn remove_task(&mut self, task_id: usize) -> PyResult<()> {
        self.tasks.remove(&task_id);
        self.sender
            .send(UiMessage::ProgressRemove { task_id })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(())
    }

    fn stop(&mut self) -> PyResult<()> {
        let _ = self.sender.send(UiMessage::Shutdown);
        self.shutdown.store(true, Ordering::SeqCst);
        // Give thread time to restore terminal
        thread::sleep(Duration::from_millis(50));
        Ok(())
    }

    fn __enter__(slf: PyRefMut<'_, Self>) -> PyResult<PyRefMut<'_, Self>> {
        Ok(slf)
    }

    #[pyo3(signature = (_exc_type=None, _exc_val=None, _exc_tb=None))]
    fn __exit__(
        &mut self,
        _exc_type: Option<PyObject>,
        _exc_val: Option<PyObject>,
        _exc_tb: Option<PyObject>,
    ) -> PyResult<bool> {
        self.stop()?;
        Ok(false)
    }
}

// Internal Rust API for progress without PyO3 (used by table/tests)
#[allow(dead_code)]
pub struct NativeProgress {
    sender: Sender<ProgressMessage>,
    receiver: Receiver<ProgressMessage>,
}

impl NativeProgress {
    pub fn new() -> Self {
        let (s, r) = unbounded();
        Self {
            sender: s,
            receiver: r,
        }
    }

    pub fn handle(&self) -> Sender<ProgressMessage> {
        self.sender.clone()
    }
}
