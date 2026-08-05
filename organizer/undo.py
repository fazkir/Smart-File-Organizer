"""Undo support for the Smart File Organizer.

Undo works by reading the most recent manifest written by :mod:`organizer.mover`
and moving each file from its destination back to its original source location.
Manifests are consumed (deleted) after a successful undo so the same run cannot
be reversed twice.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from organizer.logger import get_logger
from organizer.mover import MANIFEST_PREFIX
from organizer.utils import ensure_directory, unique_destination

logger = get_logger()


class UndoError(Exception):
    """Raised when an undo operation cannot be performed."""


@dataclass
class UndoResult:
    """Outcome of an undo operation.

    Attributes:
        restored: Number of files successfully moved back.
        failures: ``(destination, error_message)`` pairs for files that could
            not be restored.
        manifest_path: The manifest that was processed.
    """

    restored: int
    failures: List[tuple]
    manifest_path: Path


def find_latest_manifest(manifest_dir: Path) -> Optional[Path]:
    """Return the most recent manifest in ``manifest_dir``, or ``None``.

    Manifest file names embed a sortable timestamp, so lexical ordering of the
    names matches chronological ordering.
    """
    if not manifest_dir.is_dir():
        return None
    manifests = sorted(manifest_dir.glob(f"{MANIFEST_PREFIX}*.json"))
    return manifests[-1] if manifests else None


def undo_last(manifest_dir: Path, dry_run: bool = False) -> UndoResult:
    """Reverse the most recent organization run.

    Args:
        manifest_dir: Directory where manifests are stored.
        dry_run: When ``True``, report what would be restored without moving
            files or deleting the manifest.

    Returns:
        An :class:`UndoResult` describing the outcome.

    Raises:
        UndoError: If there is no manifest to undo or it cannot be parsed.
    """
    manifest_path = find_latest_manifest(manifest_dir)
    if manifest_path is None:
        raise UndoError("No previous organization run was found to undo.")

    moves = _load_moves(manifest_path)
    logger.info("Undoing %d move(s) from %s", len(moves), manifest_path.name)

    restored = 0
    failures: List[tuple] = []

    # Reverse order so that files are restored in the opposite sequence to how
    # they were moved, which is the natural inverse of the original operation.
    for move in reversed(moves):
        current = Path(move["destination"])
        original = Path(move["source"])

        try:
            _restore_one(current, original, dry_run=dry_run)
            restored += 1
        except OSError as exc:
            logger.error("Could not restore %s: %s", current, exc)
            failures.append((str(current), str(exc)))

    if not dry_run:
        # Consume the manifest so this run cannot be undone a second time.
        manifest_path.unlink(missing_ok=True)
        logger.debug("Consumed manifest %s", manifest_path)

    logger.info(
        "Undo complete: %d restored, %d failed%s.",
        restored,
        len(failures),
        " (dry run)" if dry_run else "",
    )
    return UndoResult(
        restored=restored, failures=failures, manifest_path=manifest_path
    )


def _load_moves(manifest_path: Path) -> List[dict]:
    """Load and validate the ``moves`` list from a manifest file."""
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UndoError(f"Could not read manifest {manifest_path}: {exc}") from exc

    moves = payload.get("moves")
    if not isinstance(moves, list):
        raise UndoError(f"Manifest {manifest_path} is missing a 'moves' list.")
    return moves


def _restore_one(current: Path, original: Path, dry_run: bool) -> None:
    """Move a single file from ``current`` back to ``original``.

    If the original location is now occupied by a different file, a
    collision-free name is chosen so nothing is overwritten.
    """
    if not current.exists():
        raise OSError(f"file no longer exists at {current}")

    if dry_run:
        logger.info("[dry-run] restore %s -> %s", current, original)
        return

    destination = unique_destination(original)
    ensure_directory(destination.parent)
    shutil.move(str(current), str(destination))
    logger.info("Restored %s -> %s", current, destination)
