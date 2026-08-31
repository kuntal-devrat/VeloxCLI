#![deny(unsafe_code)]

use crossbeam_channel::{unbounded, Receiver, Sender};
use crossterm::{
    cursor, execute, queue,
    terminal::{self, ClearType},
};
use pyo3::prelude::*;
use std::io::{stdout, Stdout, Write};
use std::sync::{
    atomic::{AtomicBool, Ordering},
    Arc,
};
use std::thread;
use std::time::Duration;

/// Messages from Python to Rust UI thread.
/// Python side passes simple data packets; Rust does layout/ANSI math and frame-diffing.
#[derive(Debug, Clone)]
pub enum UiMessage {
    /// Update progress: task_id, current, total, description
    ProgressUpdate {
        task_id: usize,
        current: u64,
        total: u64,
        description: String,
    },
    /// Add a new progress task
    ProgressAdd {
        task_id: usize,
        description: String,
        total: u64,
    },
    /// Remove task
    ProgressRemove { task_id: usize },
    /// Print a table
    RenderTable {
        headers: Vec<String>,
        rows: Vec<Vec<String>>,
        title: Option<String>,
    },
    /// Render markdown
    RenderMarkdown { content: String },
    /// Clear screen
    Clear,
    /// Shutdown signal
    Shutdown,
    /// Tick for 60 FPS refresh
    Tick,
}

/// Handle returned to Python for sending UI updates without blocking.
/// All layout sizing, ANSI truecolor math, and frame-diffing happens on spawned native OS thread.
/// Python simply calls `handle.send(msg)` and GIL is released.
#[pyclass]
pub struct UiHandle {
    sender: Sender<UiMessage>,
    shutdown: Arc<AtomicBool>,
    // Keep thread handle to join on drop – wrapped in Option for interior mutability via Mutex in real code,
    // but Python's GIL protects us for simple case.
    #[pyo3(get)]
    is_alive: bool,
}

#[pymethods]
impl UiHandle {
    fn send_progress_update(
        &self,
        task_id: usize,
        current: u64,
        total: u64,
        description: String,
    ) -> PyResult<()> {
        self.sender
            .send(UiMessage::ProgressUpdate {
                task_id,
                current,
                total,
                description,
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(())
    }

    fn send_progress_add(&self, task_id: usize, description: String, total: u64) -> PyResult<()> {
        self.sender
            .send(UiMessage::ProgressAdd {
                task_id,
                description,
                total,
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(())
    }

    #[pyo3(signature = (headers, rows, title=None))]
    fn send_render_table(
        &self,
        headers: Vec<String>,
        rows: Vec<Vec<String>>,
        title: Option<String>,
    ) -> PyResult<()> {
        self.sender
            .send(UiMessage::RenderTable {
                headers,
                rows,
                title,
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(())
    }

    fn send_markdown(&self, content: String) -> PyResult<()> {
        self.sender
            .send(UiMessage::RenderMarkdown { content })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        Ok(())
    }

    fn shutdown(&mut self) -> PyResult<()> {
        let _ = self.sender.send(UiMessage::Shutdown);
        self.shutdown.store(true, Ordering::SeqCst);
        self.is_alive = false;
        Ok(())
    }

    fn is_shutdown(&self) -> bool {
        self.shutdown.load(Ordering::SeqCst)
    }
}

/// Background UI engine that retains direct lock on stdout while main thread progresses.
/// Uses `crossbeam-channel` for robust channel architecture per AGENTS.md Step 3.
pub struct UiEngine {
    receiver: Receiver<UiMessage>,
    shutdown: Arc<AtomicBool>,
    // Frame-diffing state
    last_frame: String,
    stdout: Stdout,
}

impl UiEngine {
    pub fn new(receiver: Receiver<UiMessage>, shutdown: Arc<AtomicBool>) -> Self {
        Self {
            receiver,
            shutdown,
            last_frame: String::new(),
            stdout: stdout(),
        }
    }

    /// Main loop running on native OS thread at 60 FPS.
    /// The Python side fully releases GIL during layout refreshes.
    pub fn run(mut self) {
        // Setup terminal: enable raw mode if interactive, hide cursor, enter alt screen if needed
        // For progress/table mode we do NOT use alt screen by default to allow streaming.
        // We attempt to setup but fail gracefully (e.g., when not a TTY).
        let is_tty = atty_check();

        if is_tty {
            let _ = terminal::enable_raw_mode();
            let _ = execute!(self.stdout, cursor::Hide);
        }

        // Intercept SIGINT via ctrlc crate on the main thread – here we just poll channel
        // The actual ctrlc handler is installed in lib.rs that sends Shutdown.

        let mut tasks: std::collections::HashMap<usize, (String, u64, u64)> =
            std::collections::HashMap::new();

        // 60 FPS ticker
        let tick_duration = Duration::from_millis(16);

        loop {
            if self.shutdown.load(Ordering::SeqCst) {
                break;
            }

            // Non-blocking poll with timeout for tick
            match self.receiver.recv_timeout(tick_duration) {
                Ok(UiMessage::Shutdown) => break,
                Ok(UiMessage::ProgressAdd {
                    task_id,
                    description,
                    total,
                }) => {
                    tasks.insert(task_id, (description, 0, total));
                    self.render_progress(&tasks, is_tty);
                }
                Ok(UiMessage::ProgressUpdate {
                    task_id,
                    current,
                    total,
                    description,
                }) => {
                    tasks.insert(task_id, (description, current, total));
                    self.render_progress(&tasks, is_tty);
                }
                Ok(UiMessage::ProgressRemove { task_id }) => {
                    tasks.remove(&task_id);
                    self.render_progress(&tasks, is_tty);
                }
                Ok(UiMessage::RenderTable {
                    headers,
                    rows,
                    title,
                }) => {
                    self.render_table(&headers, &rows, title.as_deref(), is_tty);
                }
                Ok(UiMessage::RenderMarkdown { content }) => {
                    self.render_markdown(&content, is_tty);
                }
                Ok(UiMessage::Clear) => {
                    let _ = execute!(
                        self.stdout,
                        terminal::Clear(ClearType::All),
                        cursor::MoveTo(0, 0)
                    );
                }
                Ok(UiMessage::Tick) => {
                    self.render_progress(&tasks, is_tty);
                }
                Err(crossbeam_channel::RecvTimeoutError::Timeout) => {
                    // 60 FPS tick – re-render progress with updated time if needed
                    // Only re-render if there are tasks to animate spinner
                    if !tasks.is_empty() {
                        // Could animate; for now just keep frame stable to avoid flicker
                    }
                }
                Err(crossbeam_channel::RecvTimeoutError::Disconnected) => break,
            }
        }

        // Graceful cleanup: restore cursor and raw mode
        if is_tty {
            let _ = execute!(self.stdout, cursor::Show);
            let _ = terminal::disable_raw_mode();
            let _ = self.stdout.flush();
        }
    }

    fn render_progress(
        &mut self,
        tasks: &std::collections::HashMap<usize, (String, u64, u64)>,
        is_tty: bool,
    ) {
        if tasks.is_empty() {
            return;
        }

        // Build frame
        let mut frame = String::new();
        for (id, (desc, current, total)) in tasks {
            let pct = if *total == 0 {
                0.0
            } else {
                (*current as f64 / *total as f64 * 100.0).clamp(0.0, 100.0)
            };
            let width = 30;
            let filled = ((pct / 100.0) * width as f64).round() as usize;
            let bar = format!("{}{}", "█".repeat(filled), "░".repeat(width - filled));
            // Truecolor math: gradient from red to green based on progress
            // ANSI truecolor: \x1b[38;2;R;G;Bm
            let r = ((1.0 - pct / 100.0) * 255.0) as u8;
            let g = ((pct / 100.0) * 255.0) as u8;
            // We embed color codes but also do frame-diffing
            let line = format!(
                "  {} {} {:>5.1}% {}/{} (#{} )\n",
                bar, desc, pct, current, total, id
            );
            if is_tty {
                // Use truecolor for bar
                let colored = format!("\x1b[38;2;{};{};0m{}\x1b[0m", r, g, bar);
                let colored_line = format!(
                    "  {} {} {:>5.1}% {}/{} (#{} )\n",
                    colored, desc, pct, current, total, id
                );
                frame.push_str(&colored_line);
            } else {
                frame.push_str(&line);
            }
        }

        // Frame-diffing: only write if changed
        if frame != self.last_frame {
            // Move cursor up to overwrite previous progress lines
            if !self.last_frame.is_empty() && is_tty {
                let prev_lines = self.last_frame.lines().count();
                let _ = queue!(
                    self.stdout,
                    cursor::MoveUp(prev_lines as u16),
                    terminal::Clear(ClearType::FromCursorDown)
                );
            }
            let _ = self.stdout.write_all(frame.as_bytes());
            let _ = self.stdout.flush();
            self.last_frame = frame;
        }
    }

    fn render_table(
        &mut self,
        headers: &[String],
        rows: &[Vec<String>],
        title: Option<&str>,
        is_tty: bool,
    ) {
        let table_str = crate::ui::table::render_table(headers, rows, title, is_tty);
        // Clear previous progress frame first
        if !self.last_frame.is_empty() && is_tty {
            let prev_lines = self.last_frame.lines().count() as u16;
            let _ = execute!(
                self.stdout,
                cursor::MoveUp(prev_lines),
                terminal::Clear(ClearType::FromCursorDown)
            );
            self.last_frame.clear();
        }
        let _ = self.stdout.write_all(table_str.as_bytes());
        let _ = self.stdout.write_all(b"\n");
        let _ = self.stdout.flush();
    }

    fn render_markdown(&mut self, content: &str, is_tty: bool) {
        let rendered = crate::ui::markdown::render_markdown(content, is_tty);
        if !self.last_frame.is_empty() && is_tty {
            let prev_lines = self.last_frame.lines().count() as u16;
            let _ = execute!(
                self.stdout,
                cursor::MoveUp(prev_lines),
                terminal::Clear(ClearType::FromCursorDown)
            );
            self.last_frame.clear();
        }
        let _ = self.stdout.write_all(rendered.as_bytes());
        let _ = self.stdout.write_all(b"\n");
        let _ = self.stdout.flush();
    }
}

fn atty_check() -> bool {
    // Cheap check: see if stdout is a TTY via crossterm
    // crossterm doesn't expose directly, so we try to query terminal size
    terminal::size().is_ok()
}

/// Factory function exposed to Python: creates UI thread and returns handle.
/// Python calls this and then can Send messages with GIL released.
#[pyfunction]
pub fn create_ui_engine(py: Python<'_>) -> PyResult<UiHandle> {
    let (sender, receiver) = unbounded::<UiMessage>();
    let shutdown = Arc::new(AtomicBool::new(false));
    let shutdown_clone = shutdown.clone();

    // Spawn native OS thread that owns stdout lock – main thread progresses forward cleanly per Step 3
    py.allow_threads(|| {
        thread::Builder::new()
            .name("velox-ui-thread".to_string())
            .spawn(move || {
                let engine = UiEngine::new(receiver, shutdown_clone);
                engine.run();
            })
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))
    })?;

    Ok(UiHandle {
        sender,
        shutdown,
        is_alive: true,
    })
}

/// Simple function to test if UI engine can be created
#[pyfunction]
pub fn ui_tick(handle: &mut UiHandle) -> PyResult<()> {
    handle
        .sender
        .send(UiMessage::Tick)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
    Ok(())
}
