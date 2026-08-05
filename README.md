# Smart File Organizer

A modular, production-quality command-line tool that brings order to messy
directories. It scans a folder, sorts files into category folders based on
configurable rules, detects duplicate files by content, keeps a detailed audit
log of everything it does, and can **undo** its most recent run.

> Built with the Python standard library only — no runtime dependencies.

---

## Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Screenshots](#screenshots)
- [Design Principles](#design-principles)
- [Future Improvements](#future-improvements)
- [License](#license)

---

## Features

- **Recursive scanning** — walk an entire directory tree, or just its top level.
- **Rule-based categorization** — group files by extension into folders such as
  `Images`, `Documents`, `Audio`, and more.
- **JSON-driven configuration** — customise categories and ignored files without
  touching any code.
- **Duplicate detection** — find identical files by SHA-256 content hash,
  regardless of their names, with a size pre-filter for speed.
- **Detailed logging** — every run writes a timestamped, debug-level log file.
- **Safe by design** — collision-free moves (never overwrites), a `--dry-run`
  preview mode, and a full **undo** of the last run.
- **Clean CLI** — an `argparse`-powered interface with sub-commands and helpful
  output.
- **Well tested** — a unit and integration test suite covering every core module.

---

## Installation

Requires **Python 3.9 or newer**.

```bash
# 1. Clone the repository
git git clone https://github.com/fazkir/smart-file-organizer.git
cd smart-file-organizer

# 2. (Optional) create a virtual environment
python -m venv .venv
source .venv/bin/activate      # On Windows: .venv\Scripts\activate

# 3. Install the (development) dependencies
pip install -r requirements.txt
```

The application itself needs no third-party packages; `requirements.txt` only
lists `pytest`, used for the test suite.

---

## Usage

The tool is invoked through `main.py` and exposes four sub-commands.

### Organize a directory

```bash
# Preview what would happen — nothing is moved
python main.py organize ~/Downloads --dry-run

# Actually organize the folder
python main.py organize ~/Downloads

# Sort into a separate target folder, using a custom rules file
python main.py organize ~/Downloads --target ~/Sorted --config config/rules.json

# Only touch the top level (do not recurse)
python main.py organize ~/Downloads --no-recursive
```

### Find duplicate files

```bash
python main.py duplicates ~/Downloads
```

### Undo the most recent run

```bash
python main.py undo            # reverse the last organize run
python main.py undo --dry-run  # preview the restore first
```

### Generate a starter configuration

```bash
python main.py init-config     # writes config/rules.json
```

Add `-v` / `--verbose` to any command for debug-level console output.

---

## Configuration

Categorization is driven by `config/rules.json`:

```json
{
  "categories": {
    "Images": [".jpg", ".jpeg", ".png", ".gif"],
    "Documents": [".pdf", ".docx", ".txt", ".md"]
  },
  "default_category": "Others",
  "ignored_names": [".DS_Store", "Thumbs.db"]
}
```

- **`categories`** — maps a folder name to the extensions that belong in it.
- **`default_category`** — where files with an unrecognised extension go.
- **`ignored_names`** — files that are never organized (e.g. OS metadata).

If no config file is present, the tool falls back to sensible built-in defaults.

---

## Architecture

The project follows a **plan-then-execute pipeline** in which each module owns a
single responsibility and data flows in one direction.

```
                 ┌─────────────┐
                 │   main.py   │  CLI / composition root
                 └──────┬──────┘
                        │
      ┌─────────────────┼────────────────────────────┐
      ▼                 ▼                             ▼
 ┌─────────┐      ┌───────────┐                 ┌──────────┐
 │ config  │      │  logger   │                 │  undo    │
 └────┬────┘      └───────────┘                 └────▲─────┘
      │                                              │ reads
      ▼                                              │ manifest
 ┌─────────┐   FileInfo   ┌─────────────┐  MovePlan  ┌────────┐
 │ scanner │ ───────────▶ │ categorizer │ ─────────▶ │ mover  │
 └────┬────┘              └─────────────┘            └────────┘
      │  FileInfo                                    writes manifest
      ▼
 ┌───────────┐
 │ duplicate │
 └───────────┘
```

Key ideas:

- **Immutable data objects** (`FileInfo`, `MovePlan`, `MoveRecord`) are passed
  between stages, so no module mutates another's state.
- **Planning is separate from execution.** The categorizer produces a list of
  intended moves; the mover carries them out. This is what makes `--dry-run`,
  previews, and testing straightforward.
- **`mover` and `undo` communicate only through an on-disk JSON manifest**, not
  through direct calls. That decoupling is why undo works across separate
  process invocations.
- **All destructive power lives in `mover`**, the single module that touches the
  filesystem, which keeps the code auditable.

---

## Project Structure

```
smart-file-organizer/
│
├── main.py                 # CLI entry point (argparse, sub-command dispatch)
├── organizer/
│   ├── __init__.py
│   ├── config.py           # Load & validate rules.json
│   ├── utils.py            # Shared pure helpers (sizes, collision-safe names)
│   ├── logger.py           # Central logging configuration
│   ├── scanner.py          # Recursive directory discovery -> FileInfo
│   ├── categorizer.py      # FileInfo + Config -> MovePlan (planning)
│   ├── duplicate.py        # SHA-256 duplicate detection
│   ├── mover.py            # Execute plans, write undo manifest
│   └── undo.py             # Reverse the most recent run from a manifest
│
├── config/
│   └── rules.json          # Default categorization rules
│
├── logs/                   # Timestamped run logs + undo manifests (gitignored)
├── tests/                  # pytest unit & integration tests
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Testing

The suite mixes fast unit tests (pure logic) with integration tests that run a
real organize → undo round trip against a temporary filesystem.

```bash
pytest            # run everything
pytest -v         # verbose
pytest tests/test_mover_undo.py   # a single file
```

---

## Screenshots



## Design Principles

This project deliberately demonstrates a number of software-engineering
practices expected in production code:

- **Single Responsibility Principle** — each module does one thing.
- **Separation of concerns** — discovery, planning, execution, and logging are
  all independent.
- **Fail fast** — configuration is validated up front with clear error messages.
- **Defensive programming** — per-file error handling means one bad file never
  aborts a whole run.
- **Idempotency** — re-running `organize` is safe; already-sorted files are
  skipped.
- **Reversibility** — every destructive run can be undone.
- **Type hints & docstrings throughout** for readability and tooling support.

---

## Future Improvements

See the roadmap below for planned v2 work, including parallel hashing, a
plugin-based categorization system, an interactive TUI, and configurable
duplicate-resolution strategies.

- Categorize by MIME type / file signature rather than extension alone.
- Parallelise duplicate hashing with a process pool for large trees.
- Interactive mode to confirm or edit the plan before executing.
- Configurable duplicate handling (skip, quarantine, or hard-link).
- A multi-level undo history rather than a single last run.
- Optional packaging as a `pip`-installable console script.

---

## License

Released under the MIT License. See `LICENSE` for details.
