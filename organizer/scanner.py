"""Directory scanning for the Smart File Organizer.

The scanner walks a directory tree and yields lightweight, immutable
:class:`FileInfo` records describing each regular file it finds. It deliberately
does no categorization or moving itself — its single job is discovery.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional

from organizer.config import Config
from organizer.logger import get_logger

logger = get_logger()


@dataclass(frozen=True)
class FileInfo:
    """Immutable metadata about a single discovered file.

    Attributes:
        path: Absolute path to the file.
        size: File size in bytes.
        extension: Lower-cased file extension including the leading dot, or an
            empty string if the file has no extension.
    """

    path: Path
    size: int
    extension: str

    @property
    def name(self) -> str:
        """Return the file's base name (including extension)."""
        return self.path.name


def scan_directory(
    root: Path,
    config: Config,
    recursive: bool = True,
    exclude_dirs: Optional[List[str]] = None,
) -> Iterator[FileInfo]:
    """Yield :class:`FileInfo` records for files beneath ``root``.

    Files whose names appear in the configuration's ignore list are skipped, as
    are any directories named in ``exclude_dirs`` (useful for skipping the
    organizer's own output folders). Permission and OS errors on individual
    entries are logged and skipped rather than aborting the whole scan.

    Args:
        root: Directory to scan.
        config: Active configuration, used to honour ignored file names.
        recursive: When ``False``, only the top level of ``root`` is scanned.
        exclude_dirs: Directory names to prune from the walk entirely.

    Yields:
        A :class:`FileInfo` for each eligible regular file.

    Raises:
        NotADirectoryError: If ``root`` is not an existing directory.
    """
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")

    excluded = set(exclude_dirs or [])
    logger.info("Scanning %s (recursive=%s)", root, recursive)

    file_count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune excluded directories in-place so os.walk does not descend into
        # them. This mutation is the documented way to skip subtrees.
        dirnames[:] = [d for d in dirnames if d not in excluded]

        for filename in filenames:
            if config.is_ignored(filename):
                logger.debug("Ignoring configured file: %s", filename)
                continue

            file_path = Path(dirpath) / filename
            info = _build_file_info(file_path)
            if info is not None:
                file_count += 1
                yield info

        if not recursive:
            # Stop after the first (top) level.
            break

    logger.info("Scan complete. %d file(s) discovered.", file_count)


def _build_file_info(file_path: Path) -> Optional[FileInfo]:
    """Create a :class:`FileInfo` for ``file_path``, or ``None`` on error.

    Symbolic links and unreadable entries are skipped defensively so a single
    problematic file never derails the whole run.
    """
    try:
        if file_path.is_symlink():
            logger.debug("Skipping symlink: %s", file_path)
            return None
        stat_result = file_path.stat()
    except OSError as exc:
        logger.warning("Could not stat %s: %s", file_path, exc)
        return None

    extension = file_path.suffix.lower()
    return FileInfo(path=file_path, size=stat_result.st_size, extension=extension)
