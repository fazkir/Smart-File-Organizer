"""Command-line entry point for the Smart File Organizer.

Usage examples::

    # Preview how a folder would be organized, without moving anything
    python main.py organize ~/Downloads --dry-run

    # Actually organize a folder using the default config
    python main.py organize ~/Downloads

    # Organize into a different target directory with a custom rules file
    python main.py organize ~/Downloads --target ~/Sorted --config config/rules.json

    # Report duplicate files under a directory
    python main.py duplicates ~/Downloads

    # Undo the most recent organization run
    python main.py undo

    # Create a starter config file
    python main.py init-config
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from organizer.categorizer import build_plan, summarize_plan
from organizer.config import Config, ConfigError
from organizer.duplicate import find_duplicates
from organizer.logger import configure_logging
from organizer.mover import Mover
from organizer.scanner import scan_directory
from organizer.undo import UndoError, undo_last
from organizer.utils import human_readable_size

# Project-relative default locations. Resolving against this file keeps the tool
# working regardless of the current working directory.
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "rules.json"
LOG_DIR = PROJECT_ROOT / "logs"
MANIFEST_DIR = LOG_DIR / "manifests"

# Standard exit codes for scripting friendliness.
EXIT_SUCCESS = 0
EXIT_ERROR = 1


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser and its sub-commands."""
    parser = argparse.ArgumentParser(
        prog="smart-file-organizer",
        description="Organize a directory's files into category folders.",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Show debug-level output."
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    organize = subparsers.add_parser(
        "organize", help="Scan a directory and sort files into category folders."
    )
    organize.add_argument("directory", type=Path, help="Directory to organize.")
    organize.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Where category folders are created (defaults to the scanned dir).",
    )
    organize.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to the rules JSON file.",
    )
    organize.add_argument(
        "--no-recursive",
        action="store_true",
        help="Only organize the top level of the directory.",
    )
    organize.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview the moves without changing anything on disk.",
    )

    duplicates = subparsers.add_parser(
        "duplicates", help="Report duplicate files found under a directory."
    )
    duplicates.add_argument("directory", type=Path, help="Directory to inspect.")
    duplicates.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to the rules JSON file (for the ignore list).",
    )
    duplicates.add_argument(
        "--no-recursive",
        action="store_true",
        help="Only inspect the top level of the directory.",
    )

    undo = subparsers.add_parser("undo", help="Reverse the most recent run.")
    undo.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview the restore without changing anything on disk.",
    )

    subparsers.add_parser(
        "init-config", help="Write a starter rules.json to the config directory."
    )

    return parser


def _load_config(config_path: Path) -> Config:
    """Load config from ``config_path``, falling back to built-in defaults.

    A missing default config is not an error: the tool ships with sensible
    built-in rules. An explicitly-specified missing config, however, is.
    """
    if config_path.exists():
        return Config.load(config_path)
    if config_path == DEFAULT_CONFIG_PATH:
        return Config.default()
    raise ConfigError(f"Configuration file not found: {config_path}")


def command_organize(args: argparse.Namespace) -> int:
    """Handle the ``organize`` sub-command."""
    config = _load_config(args.config)
    source = args.directory
    target = args.target or source

    files = list(
        scan_directory(
            source,
            config,
            recursive=not args.no_recursive,
            # Never descend into the folders we are about to create.
            exclude_dirs=list(config.categories.keys()) + [config.default_category],
        )
    )
    if not files:
        print("No files found to organize.")
        return EXIT_SUCCESS

    plans = build_plan(files, config, target)
    if not plans:
        print("Everything is already organized. Nothing to do.")
        return EXIT_SUCCESS

    summary = summarize_plan(plans)
    print(f"\nPlanned {len(plans)} move(s):")
    for category, count in sorted(summary.items()):
        print(f"  {category:<15} {count} file(s)")

    mover = Mover(manifest_dir=MANIFEST_DIR, dry_run=args.dry_run)
    result = mover.execute(plans)

    print()
    if args.dry_run:
        print("Dry run complete. No files were moved.")
    else:
        print(f"Moved {len(result.records)} file(s).")
        if result.manifest_path is not None:
            print(f"Undo manifest: {result.manifest_path}")
    if result.failures:
        print(f"{len(result.failures)} file(s) could not be moved. See the log.")

    return EXIT_SUCCESS


def command_duplicates(args: argparse.Namespace) -> int:
    """Handle the ``duplicates`` sub-command."""
    config = _load_config(args.config)
    files = list(
        scan_directory(
            args.directory, config, recursive=not args.no_recursive
        )
    )
    duplicate_groups = find_duplicates(files)

    if not duplicate_groups:
        print("No duplicate files found.")
        return EXIT_SUCCESS

    print(f"\nFound {len(duplicate_groups)} group(s) of duplicate files:\n")
    for index, (digest, paths) in enumerate(duplicate_groups.items(), start=1):
        try:
            wasted = human_readable_size(paths[0].stat().st_size * (len(paths) - 1))
        except OSError:
            wasted = "unknown"
        print(f"Group {index} (sha256 {digest[:12]}…, ~{wasted} redundant):")
        for path in paths:
            print(f"  {path}")
        print()

    return EXIT_SUCCESS


def command_undo(args: argparse.Namespace) -> int:
    """Handle the ``undo`` sub-command."""
    result = undo_last(MANIFEST_DIR, dry_run=args.dry_run)
    if args.dry_run:
        print(f"Dry run: {result.restored} file(s) would be restored.")
    else:
        print(f"Restored {result.restored} file(s).")
    if result.failures:
        print(f"{len(result.failures)} file(s) could not be restored. See the log.")
    return EXIT_SUCCESS


def command_init_config(_args: argparse.Namespace) -> int:
    """Handle the ``init-config`` sub-command."""
    Config.write_default(DEFAULT_CONFIG_PATH)
    print(f"Wrote starter configuration to {DEFAULT_CONFIG_PATH}")
    return EXIT_SUCCESS


# Maps each sub-command name to the function that implements it.
_COMMANDS = {
    "organize": command_organize,
    "duplicates": command_duplicates,
    "undo": command_undo,
    "init-config": command_init_config,
}


def main(argv: Optional[List[str]] = None) -> int:
    """Program entry point.

    Args:
        argv: Optional argument list (used by tests). Defaults to ``sys.argv``.

    Returns:
        A process exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    configure_logging(LOG_DIR, verbose=args.verbose)

    handler = _COMMANDS[args.command]
    try:
        return handler(args)
    except (ConfigError, UndoError, NotADirectoryError) as exc:
        # Expected, user-facing errors: report cleanly without a traceback.
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
