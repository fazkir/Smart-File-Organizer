"""Categorization and move planning for the Smart File Organizer.

This module turns raw :class:`FileInfo` records into a concrete *plan*: a list
of source -> destination moves. Planning is kept separate from execution so the
plan can be inspected, logged, or previewed (``--dry-run``) before any file is
touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

from organizer.config import Config
from organizer.logger import get_logger
from organizer.scanner import FileInfo

logger = get_logger()


@dataclass(frozen=True)
class MovePlan:
    """A single intended file move.

    Attributes:
        source: Current path of the file.
        destination: Proposed path after organizing.
        category: The category folder the file was assigned to.
    """

    source: Path
    destination: Path
    category: str


def categorize(file_info: FileInfo, config: Config) -> str:
    """Return the category name for a single file.

    Files without an extension are always placed in the default category.
    """
    if not file_info.extension:
        return config.default_category
    return config.category_for_extension(file_info.extension)


def build_plan(
    files: Iterable[FileInfo],
    config: Config,
    target_root: Path,
) -> List[MovePlan]:
    """Build an ordered list of moves for the given files.

    Each file is assigned to ``target_root / <category> / <filename>``. Files
    already sitting in their correct category folder are skipped so re-running
    the organizer is safe and idempotent.

    Args:
        files: The scanned files to plan moves for.
        config: Active configuration driving categorization.
        target_root: Directory under which category folders are created.

    Returns:
        A list of :class:`MovePlan` objects, one per file that needs moving.
    """
    target_root = target_root.expanduser().resolve()
    plans: List[MovePlan] = []

    for file_info in files:
        category = categorize(file_info, config)
        category_dir = target_root / category
        destination = category_dir / file_info.name

        # Skip files that are already in the right place. Comparing parents
        # avoids planning a no-op move (and avoids the file colliding with
        # itself during the uniqueness check later).
        if file_info.path.parent == category_dir:
            logger.debug("Already organized, skipping: %s", file_info.path)
            continue

        plans.append(
            MovePlan(
                source=file_info.path,
                destination=destination,
                category=category,
            )
        )

    logger.info("Planned %d move(s) across the discovered files.", len(plans))
    return plans


def summarize_plan(plans: Iterable[MovePlan]) -> dict[str, int]:
    """Return a mapping of category name to the number of files assigned to it.

    Handy for printing a concise preview of what a run will do.
    """
    summary: dict[str, int] = {}
    for plan in plans:
        summary[plan.category] = summary.get(plan.category, 0) + 1
    return summary
