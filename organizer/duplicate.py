"""Duplicate file detection using SHA-256 content hashing.

Two files are considered duplicates when their contents hash to the same
SHA-256 digest, regardless of name or location. Hashing is done in streamed
chunks so that arbitrarily large files can be processed with a small, constant
memory footprint.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, Iterable, List

from organizer.logger import get_logger
from organizer.scanner import FileInfo

logger = get_logger()

# 64 KiB strikes a good balance between syscall overhead and memory use.
_CHUNK_SIZE = 64 * 1024


def compute_hash(file_path: Path, chunk_size: int = _CHUNK_SIZE) -> str:
    """Compute the SHA-256 hex digest of a file's contents.

    Args:
        file_path: Path to the file to hash.
        chunk_size: Number of bytes to read per iteration.

    Returns:
        The hexadecimal SHA-256 digest.

    Raises:
        OSError: If the file cannot be read.
    """
    hasher = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(files: Iterable[FileInfo]) -> Dict[str, List[Path]]:
    """Group files by content hash and return only the duplicate groups.

    As an optimisation, files are first bucketed by size: a hash is only ever
    computed for files that share their size with at least one other file, since
    files of different sizes cannot possibly be identical. This avoids hashing
    the (usually large) majority of files that are unique.

    Args:
        files: Files to inspect.

    Returns:
        A mapping of SHA-256 digest to the list of paths sharing that digest.
        Only groups containing two or more files are included.
    """
    size_buckets: Dict[int, List[FileInfo]] = {}
    for file_info in files:
        size_buckets.setdefault(file_info.size, []).append(file_info)

    hash_groups: Dict[str, List[Path]] = {}
    for size, bucket in size_buckets.items():
        if len(bucket) < 2:
            # A unique size means a unique file; no need to hash it.
            continue

        for file_info in bucket:
            try:
                digest = compute_hash(file_info.path)
            except OSError as exc:
                logger.warning("Could not hash %s: %s", file_info.path, exc)
                continue
            hash_groups.setdefault(digest, []).append(file_info.path)

    duplicates = {
        digest: paths for digest, paths in hash_groups.items() if len(paths) > 1
    }

    if duplicates:
        total = sum(len(paths) for paths in duplicates.values())
        logger.info(
            "Found %d duplicate group(s) covering %d file(s).",
            len(duplicates),
            total,
        )
    else:
        logger.info("No duplicate files detected.")

    return duplicates
