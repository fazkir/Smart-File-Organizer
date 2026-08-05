"""Small, dependency-free helper functions shared across the organizer.

Keeping these utilities in one place avoids duplication and makes them trivial
to unit test in isolation.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

# Units used when rendering a byte count in a human-friendly way.
_SIZE_UNITS = ("B", "KB", "MB", "GB", "TB", "PB")


def human_readable_size(num_bytes: int) -> str:
    """Convert a byte count into a human-readable string.

    Args:
        num_bytes: Size in bytes. Negative values are treated as zero.

    Returns:
        A string such as ``"1.5 MB"`` or ``"512 B"``.
    """
    size = float(max(num_bytes, 0))
    for unit in _SIZE_UNITS:
        if size < 1024 or unit == _SIZE_UNITS[-1]:
            # Whole numbers of bytes read better without a decimal point.
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    # Unreachable, but keeps type checkers and readers happy.
    return f"{size:.1f} {_SIZE_UNITS[-1]}"


def timestamp(fmt: str = "%Y%m%d_%H%M%S") -> str:
    """Return the current local time formatted as a string.

    Args:
        fmt: A ``strftime`` format string.

    Returns:
        The formatted timestamp, useful for naming log and manifest files.
    """
    return datetime.now().strftime(fmt)


def unique_destination(destination: Path) -> Path:
    """Return a non-colliding path based on ``destination``.

    If ``destination`` already exists, a numeric suffix is inserted before the
    file extension (e.g. ``report.pdf`` -> ``report (1).pdf``) until a free name
    is found. This prevents the mover from ever overwriting an existing file.

    Args:
        destination: The desired destination path.

    Returns:
        A path that does not currently exist on disk.
    """
    if not destination.exists():
        return destination

    stem = destination.stem
    suffix = destination.suffix
    parent = destination.parent

    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def ensure_directory(directory: Path) -> None:
    """Create ``directory`` (and parents) if it does not already exist."""
    directory.mkdir(parents=True, exist_ok=True)
