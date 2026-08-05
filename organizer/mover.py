"""File moving and undo-manifest recording for the Smart File Organizer.

The mover executes a list of :class:`MovePlan` objects produced by the
categorizer. Every successful move is recorded in a JSON *manifest* so the run
can later be reversed by :mod:`organizer.undo`. When run in dry-run mode, no
files are touched and no manifest is written.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Sequence

from organizer.categorizer import MovePlan
from organizer.logger import get_logger
from organizer.utils import ensure_directory, timestamp, unique_destination

logger = get_logger()

# Prefix used for manifest files so undo can find the most recent one.
MANIFEST_PREFIX = "manifest_"


@dataclass(frozen=True)
class MoveRecord:
    """A completed move, stored in the manifest for undo purposes."""

    source: str
    destination: str
    category: str


@dataclass
class MoveResult:
    """Outcome of executing a plan.

    Attributes:
        records: Successfully completed moves.
        failures: ``(plan, error_message)`` pairs for moves that failed.
        manifest_path: Where the undo manifest was written, or ``None`` for a
            dry run or a run with no successful moves.
    """

    records: List[MoveRecord]
    failures: List[tuple]
    manifest_path: Path | None


class Mover:
    """Executes move plans and records them for later undo."""

    def __init__(self, manifest_dir: Path, dry_run: bool = False) -> None:
        """Initialise the mover.

        Args:
            manifest_dir: Directory in which undo manifests are written.
            dry_run: When ``True``, log intended actions without moving files.
        """
        self.manifest_dir = manifest_dir
        self.dry_run = dry_run

    def execute(self, plans: Sequence[MovePlan]) -> MoveResult:
        """Execute every move in ``plans``.

        Individual failures are captured and reported without aborting the rest
        of the run, so one locked or unreadable file does not prevent the others
        from being organized.

        Args:
            plans: The moves to perform.

        Returns:
            A :class:`MoveResult` summarising what happened.
        """
        records: List[MoveRecord] = []
        failures: List[tuple] = []

        for plan in plans:
            try:
                record = self._execute_single(plan)
                if record is not None:
                    records.append(record)
            except OSError as exc:
                logger.error("Failed to move %s: %s", plan.source, exc)
                failures.append((plan, str(exc)))

        manifest_path = None
        if records and not self.dry_run:
            manifest_path = self._write_manifest(records)

        logger.info(
            "Move phase complete: %d moved, %d failed%s.",
            len(records),
            len(failures),
            " (dry run)" if self.dry_run else "",
        )
        return MoveResult(
            records=records, failures=failures, manifest_path=manifest_path
        )

    def _execute_single(self, plan: MovePlan) -> MoveRecord | None:
        """Perform one move, resolving name collisions safely.

        Returns:
            A :class:`MoveRecord` for the completed move, or ``None`` in dry-run
            mode.
        """
        destination = unique_destination(plan.destination)

        if self.dry_run:
            logger.info("[dry-run] %s -> %s", plan.source, destination)
            return None

        ensure_directory(destination.parent)
        # shutil.move handles cross-filesystem moves (copy + delete) correctly,
        # unlike Path.rename which fails across devices.
        shutil.move(str(plan.source), str(destination))
        logger.info("Moved %s -> %s", plan.source, destination)

        return MoveRecord(
            source=str(plan.source),
            destination=str(destination),
            category=plan.category,
        )

    def _write_manifest(self, records: List[MoveRecord]) -> Path:
        """Write ``records`` to a timestamped JSON manifest and return its path."""
        ensure_directory(self.manifest_dir)
        manifest_path = self.manifest_dir / f"{MANIFEST_PREFIX}{timestamp()}.json"

        payload = {
            "created_at": timestamp("%Y-%m-%d %H:%M:%S"),
            "moves": [asdict(record) for record in records],
        }
        manifest_path.write_text(
            json.dumps(payload, indent=2) + "\n", encoding="utf-8"
        )
        logger.debug("Undo manifest written to %s", manifest_path)
        return manifest_path
