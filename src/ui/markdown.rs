#![deny(unsafe_code)]
#![allow(unused_assignments)]

use pyo3::prelude::*;

/// Minimal markdown renderer implemented in Rust for 60 FPS performance.
/// Handles headings, bold, italic, code, lists, blockquotes, horizontal rules.
/// Layout sizing and ANSI math happen on background thread.
pub fn render_markdown(content: &str, _is_tty: bool) -> String {
    let mut out = String::new();
    let lines: Vec<&str> = content.lines().collect();
    let mut in_code_block = false;
    let mut code_lang = String::new();
    let _ = &code_lang;

    for line in lines {
        if line.trim_start().starts_with("```") {
            if !in_code_block {
                in_code_block = true;
                code_lang = line
                    .trim_start()
                    .trim_start_matches("```")
                    .trim()
                    .to_string();
                out.push_str(&format!(
                    "\x1b[38;2;100;116;139m┌─ {} ─┐\x1b[0m\n",
                    if code_lang.is_empty() {
                        "code".to_string()
                    } else {
                        code_lang.clone()
                    }
                ));
            } else {
                in_code_block = false;
                let label = if code_lang.is_empty() {
                    "code".to_string()
                } else {
                    code_lang.clone()
                };
                out.push_str(&format!("\x1b[38;2;100;116;139m└─ {} ─┘\x1b[0m\n", label));
            }
            continue;
        }

        if in_code_block {
            // Code block: dim + preserve
            out.push_str(&format!("\x1b[38;2;148;163;184m  {}\x1b[0m\n", line));
            continue;
        }

        let trimmed = line.trim();

        if trimmed.is_empty() {
            out.push('\n');
            continue;
        }

        if trimmed.starts_with("# ") {
            let text = trimmed.trim_start_matches("# ").trim();
            out.push_str(&format!(
                "\x1b[38;2;59;130;246m\x1b[1m\x1b[4m{}\x1b[0m\n",
                text.to_uppercase()
            ));
        } else if trimmed.starts_with("## ") {
            let text = trimmed.trim_start_matches("## ").trim();
            out.push_str(&format!("\x1b[38;2;96;165;250m\x1b[1m{}\x1b[0m\n", text));
        } else if trimmed.starts_with("### ") {
            let text = trimmed.trim_start_matches("### ").trim();
            out.push_str(&format!("\x1b[38;2;147;197;253m\x1b[1m{}\x1b[0m\n", text));
        } else if trimmed.starts_with("- ")
            || trimmed.starts_with("* ")
            || trimmed.starts_with("+ ")
        {
            let text = trimmed[2..].trim();
            let rendered = render_inline(text);
            out.push_str(&format!("  \x1b[38;2;34;197;94m•\x1b[0m {}\n", rendered));
        } else if trimmed
            .chars()
            .next()
            .map(|c| c.is_ascii_digit())
            .unwrap_or(false)
            && trimmed.contains(". ")
        {
            // Ordered list
            if let Some(dot_pos) = trimmed.find(". ") {
                let num = &trimmed[..dot_pos];
                let text = trimmed[dot_pos + 2..].trim();
                let rendered = render_inline(text);
                out.push_str(&format!(
                    "  \x1b[38;2;34;197;94m{}. \x1b[0m{}\n",
                    num, rendered
                ));
            } else {
                out.push_str(&format!("{}\n", render_inline(trimmed)));
            }
        } else if trimmed.starts_with("> ") {
            let text = trimmed.trim_start_matches("> ").trim();
            let rendered = render_inline(text);
            out.push_str(&format!("\x1b[38;2;148;163;184m▎ {}\x1b[0m\n", rendered));
        } else if trimmed == "---" || trimmed == "***" || trimmed == "___" {
            out.push_str("\x1b[38;2;100;116;139m────────────────────────────────────────\x1b[0m\n");
        } else {
            out.push_str(&format!("{}\n", render_inline(trimmed)));
        }
    }

    out
}

fn render_inline(text: &str) -> String {
    let mut result = String::new();
    let mut chars = text.chars().peekable();
    let mut buffer = String::new();
    let mut in_bold = false;
    let mut in_italic = false;
    let mut in_code = false;

    while let Some(ch) = chars.next() {
        if ch == '`' && !in_bold && !in_italic {
            if in_code {
                // Close code
                result.push_str(&format!(
                    "\x1b[38;2;249;115;22m\x1b[48;2;30;41;59m {} \x1b[0m",
                    buffer
                ));
                buffer.clear();
                in_code = false;
            } else {
                // Flush buffer
                result.push_str(&buffer);
                buffer.clear();
                in_code = true;
            }
            continue;
        }

        if in_code {
            buffer.push(ch);
            continue;
        }

        if ch == '*' && chars.peek() == Some(&'*') {
            chars.next(); // consume second *
            if in_bold {
                result.push_str(&format!("\x1b[1m{}\x1b[0m", buffer));
                buffer.clear();
                in_bold = false;
            } else {
                result.push_str(&buffer);
                buffer.clear();
                in_bold = true;
            }
            continue;
        }

        if ch == '_' && !in_bold {
            if in_italic {
                result.push_str(&format!("\x1b[3m{}\x1b[0m", buffer));
                buffer.clear();
                in_italic = false;
            } else {
                result.push_str(&buffer);
                buffer.clear();
                in_italic = true;
            }
            continue;
        }

        if ch == '[' {
            // Try to parse link [text](url)
            let mut link_text = String::new();
            let mut found = false;
            let mut temp = String::new();
            temp.push(ch);
            // Look ahead
            let remaining: String = chars.clone().collect();
            if let Some(close_bracket) = remaining.find(']') {
                if remaining[close_bracket + 1..].starts_with('(') {
                    if let Some(close_paren) = remaining[close_bracket + 1..].find(')') {
                        link_text = remaining[..close_bracket].to_string();
                        let url = &remaining[close_bracket + 2..close_bracket + 1 + close_paren];
                        // Consume chars
                        for _ in 0..(close_bracket + 2 + close_paren) {
                            chars.next();
                        }
                        buffer.push_str(&format!("\x1b[38;2;59;130;246m\x1b[4m{}\x1b[0m \x1b[38;2;148;163;184m({})\x1b[0m", link_text, url));
                        found = true;
                    }
                }
            }
            if !found {
                buffer.push(ch);
            }
            continue;
        }

        buffer.push(ch);
    }

    // Flush remaining
    if in_bold {
        result.push_str(&format!("\x1b[1m{}\x1b[0m", buffer));
    } else if in_italic {
        result.push_str(&format!("\x1b[3m{}\x1b[0m", buffer));
    } else {
        result.push_str(&buffer);
    }

    result
}

#[pyfunction]
pub fn render_markdown_py(content: String) -> PyResult<String> {
    Ok(render_markdown(&content, true))
}
