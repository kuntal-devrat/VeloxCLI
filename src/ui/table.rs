#![deny(unsafe_code)]

use pyo3::prelude::*;
use unicode_width::UnicodeWidthStr;

/// Render a table with Ratatui-style primitives but using manual ANSI for speed.
/// This is called on the background UI thread – Python just passes data packets.
///
/// Layout sizing, ANSI truecolor math, and frame-diffing happen here.
pub fn render_table(
    headers: &[String],
    rows: &[Vec<String>],
    title: Option<&str>,
    _is_tty: bool,
) -> String {
    if headers.is_empty() && rows.is_empty() {
        return String::new();
    }

    // Calculate column widths based on unicode width
    let col_count = headers
        .len()
        .max(rows.iter().map(|r| r.len()).max().unwrap_or(0));
    let mut widths = vec![0usize; col_count];

    for (i, h) in headers.iter().enumerate() {
        widths[i] = widths[i].max(UnicodeWidthStr::width(h.as_str()));
    }
    for row in rows {
        for (i, cell) in row.iter().enumerate() {
            if i < col_count {
                widths[i] = widths[i].max(UnicodeWidthStr::width(cell.as_str()));
            }
        }
    }

    // Enforce minimum width and max terminal width (80 fallback)
    let term_width = crossterm::terminal::size()
        .map(|(w, _)| w as usize)
        .unwrap_or(80);
    let total_width: usize = widths.iter().sum::<usize>() + 3 * col_count + 1;
    let scale = if total_width > term_width {
        term_width as f64 / total_width as f64
    } else {
        1.0
    };
    if scale < 1.0 {
        for w in &mut widths {
            *w = ((*w as f64 * scale).floor() as usize).max(3);
        }
    }

    let mut out = String::new();

    if let Some(t) = title {
        // Title with truecolor: deep blue #3B82F6
        out.push_str(&format!("\x1b[38;2;59;130;246m\x1b[1m{}\x1b[0m\n", t));
    }

    // Top border: ┌ ─ ┬ ─ ┐
    out.push('┌');
    for (i, w) in widths.iter().enumerate() {
        out.push_str(&"─".repeat(*w + 2));
        if i + 1 < widths.len() {
            out.push('┬');
        }
    }
    out.push_str("┐\n");

    // Header row
    out.push('│');
    for (i, h) in headers.iter().enumerate() {
        let w = widths[i];
        let padded = format_cell(h, w);
        // Header truecolor: cyan + bold
        out.push_str(&format!(" \x1b[38;2;6;182;212m\x1b[1m{}\x1b[0m │", padded));
    }
    // Fill missing header cells
    for i in headers.len()..col_count {
        let w = widths[i];
        out.push_str(&format!(" {} │", " ".repeat(w)));
    }
    out.push('\n');

    // Header separator: ├─┼─┤
    out.push('├');
    for (i, w) in widths.iter().enumerate() {
        out.push_str(&"─".repeat(*w + 2));
        if i + 1 < widths.len() {
            out.push('┼');
        }
    }
    out.push_str("┤\n");

    // Rows
    for row in rows {
        out.push('│');
        for i in 0..col_count {
            let w = widths[i];
            let cell = row.get(i).map(|s| s.as_str()).unwrap_or("");
            let padded = format_cell(cell, w);
            out.push_str(&format!(" {} │", padded));
        }
        out.push('\n');
    }

    // Bottom border: └─┴─┘
    out.push('└');
    for (i, w) in widths.iter().enumerate() {
        out.push_str(&"─".repeat(*w + 2));
        if i + 1 < widths.len() {
            out.push('┴');
        }
    }
    out.push_str("┘");

    out
}

fn format_cell(content: &str, width: usize) -> String {
    let cw = UnicodeWidthStr::width(content);
    if cw >= width {
        // Truncate with ellipsis
        let mut truncated = String::new();
        let mut w = 0;
        for ch in content.chars() {
            let ch_w = UnicodeWidthStr::width(ch.to_string().as_str());
            if w + ch_w > width - 1 {
                truncated.push('…');
                break;
            }
            truncated.push(ch);
            w += ch_w;
        }
        // Pad if needed
        let tw = UnicodeWidthStr::width(truncated.as_str());
        if tw < width {
            truncated.push_str(&" ".repeat(width - tw));
        }
        truncated
    } else {
        format!("{}{}", content, " ".repeat(width - cw))
    }
}

/// PyO3 wrapper for direct table rendering (for Python fallback testing)
#[pyfunction]
#[pyo3(signature = (headers, rows, title=None))]
pub fn render_table_py(
    headers: Vec<String>,
    rows: Vec<Vec<String>>,
    title: Option<String>,
) -> PyResult<String> {
    Ok(render_table(&headers, &rows, title.as_deref(), false))
}

/// Simple helper to measure table rendering performance
#[pyfunction]
pub fn table_benchmark(headers: Vec<String>, rows: Vec<Vec<String>>) -> PyResult<u64> {
    let start = std::time::Instant::now();
    for _ in 0..1000 {
        let _ = render_table(&headers, &rows, None, false);
    }
    Ok(start.elapsed().as_micros() as u64)
}

/// Style helper: expose truecolor math to Python
#[pyfunction]
pub fn truecolor_ansi(r: u8, g: u8, b: u8, text: String) -> PyResult<String> {
    Ok(format!("\x1b[38;2;{};{};{}m{}\x1b[0m", r, g, b, text))
}
