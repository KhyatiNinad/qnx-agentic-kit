"""Main entry point for qak CLI.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

import argparse
import os
import sys

# Ensure cli dir is in sys.path when invoked directly
CLI_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if CLI_DIR not in sys.path:
    sys.path.insert(0, CLI_DIR)

try:
    from qak import __version__
    from qak.approve import main as approve_main
    from qak.attest import main as attest_main
    from qak.bundle import main as bundle_main
    from qak.config import main as config_main
    from qak.doctor import main as doctor_main
    from qak.install import main as install_main, SUPPORTED_CLIENTS, SUPPORTED_HOSTS
    from qak.ledger import main as ledger_main
    from qak.lint import main as lint_main
    from qak.replay import main as replay_main
    from qak.scrub import main as scrub_main
except ImportError:
    from cli.qak import __version__
    from cli.qak.approve import main as approve_main
    from cli.qak.attest import main as attest_main
    from cli.qak.bundle import main as bundle_main
    from cli.qak.config import main as config_main
    from cli.qak.doctor import main as doctor_main
    from cli.qak.install import main as install_main, SUPPORTED_CLIENTS, SUPPORTED_HOSTS
    from cli.qak.ledger import main as ledger_main
    from cli.qak.lint import main as lint_main
    from cli.qak.replay import main as replay_main
    from cli.qak.scrub import main as scrub_main


_DELEGATED_SUBCOMMANDS = {
    "lint": ("Run QNX 8.0 RT static lint (R01-R09) on C/C++ files", lint_main),
    "ledger": ("Manage and verify the SHA-256 evidence ledger", ledger_main),
    "attest": ("Generate PR/build attestation JSON", attest_main),
    "scrub": ("Redact secrets and PII from logs or bundles", scrub_main),
    "approve": ("Issue or verify L3 target-actuate approval tokens", approve_main),
    "bundle": ("Create a reproducible evidence bundle (.tar.gz/.zip)", bundle_main),
    "replay": ("Replay a recorded evidence bundle offline", replay_main),
    "config": ("Print or write MCP config for an AI harness", config_main),
}


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="qak",
        description="qak: CLI for QNX Agentic Kit (SP-1).",
    )
    parser.add_argument("--version", action="version", version=f"qak {__version__}")
    subparsers = parser.add_subparsers(dest="subcommand", help="Available subcommands")

    # doctor
    doc_parser = subparsers.add_parser("doctor", help="Check QNX 8.0 SDP, compilers, QEMU, KVM, and utilities")
    doc_parser.add_argument("--brief", action="store_true", help="Print brief 1-line status")
    doc_parser.add_argument("--json", action="store_true", help="Output JSON")

    # install
    inst_parser = subparsers.add_parser("install", help="Install qnx-kit MCP server and hooks for an AI harness")
    inst_parser.add_argument(
        "--client",
        required=True,
        choices=[*SUPPORTED_CLIENTS, "all"],
        help="Target AI harness client (or 'all')",
    )
    inst_parser.add_argument(
        "--host",
        default="wsl",
        choices=list(SUPPORTED_HOSTS),
        help="Host OS for MCP launcher command (default: wsl)",
    )
    inst_parser.add_argument("--dry-run", action="store_true", help="Print what would be written without writing")

    # Delegated SP-1 Phase 4 subcommands (forward all flags including --help)
    for name, (help_text, _) in _DELEGATED_SUBCOMMANDS.items():
        subparsers.add_parser(name, add_help=False, help=help_text)

    args, remaining = parser.parse_known_args()

    if args.subcommand == "doctor":
        doc_argv = [*remaining]
        if args.brief:
            doc_argv.append("--brief")
        if args.json:
            doc_argv.append("--json")
        return doctor_main(doc_argv)

    if args.subcommand == "install":
        install_argv = ["--client", args.client, "--host", args.host]
        if args.dry_run:
            install_argv.append("--dry-run")
        install_argv.extend(remaining)
        return install_main(install_argv)

    if args.subcommand in _DELEGATED_SUBCOMMANDS:
        _, handler = _DELEGATED_SUBCOMMANDS[args.subcommand]
        return handler(remaining)

    if not args.subcommand:
        parser.print_help()
        return 0

    print(f"Subcommand '{args.subcommand}' not yet implemented or in development.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
