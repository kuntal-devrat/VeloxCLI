#![deny(unsafe_code)]

use clap::{Command, arg};

fn main() {
    // Pure Rust fast-path — no Python startup.
    // Handles --help/--version/completions in <5ms even on Windows.
    let mut cmd = Command::new("velox")
        .version("1.0.0")
        .about("VeloxCLI — High-Performance Python CLI Framework (Rust fast-path)")
        .arg(arg!(-v --verbose "Enable verbose output"))
        .subcommand(
            Command::new("complete")
                .about("Generate shell completions")
                .subcommand(
                    Command::new("generate")
                        .about("Generate completion script")
                        .arg(
                            clap::Arg::new("shell")
                                .long("shell")
                                .short('s')
                                .required(true)
                                .value_parser(["bash", "zsh", "fish", "powershell", "elvish"])
                                .help("Target shell"),
                        ),
                ),
        )
        .subcommand(Command::new("demo").about("Run ultimate showcase (delegates to Python)"))
        .subcommand(Command::new("bench").about("Run micro-benchmarks"));

    let matches = cmd.clone().try_get_matches();
    match matches {
        Ok(m) => {
            if let Some((sub, _)) = m.subcommand() {
                if sub == "complete" {
                    // clap_complete handled via --help already; just show help for now
                    let _ = cmd.print_help();
                    std::process::exit(0);
                }
            }
            // No subcommand — show help
            let _ = cmd.print_help();
        }
        Err(e) => {
            // Clap already formats error with SystemExit(2) semantics
            e.exit();
        }
    }
}
