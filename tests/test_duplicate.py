"""Unit tests for :mod:`organizer.duplicate`."""

from __future__ import annotations

from pathlib import Path

from organizer.duplicate import compute_hash, find_duplicates
from organizer.scanner import FileInfo


def _file_info(path: Path) -> FileInfo:
    return FileInfo(path=path, size=path.stat().st_size, extension=path.suffix.lower())


def test_compute_hash_is_stable(tmp_path: Path) -> None:
    path = tmp_path / "a.txt"
    path.write_bytes(b"hello world")
    first = compute_hash(path)
    second = compute_hash(path)
    assert first == second
    assert len(first) == 64  # SHA-256 hex digest length


def test_identical_content_hashes_match(tmp_path: Path) -> None:
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    a.write_bytes(b"same content")
    b.write_bytes(b"same content")
    assert compute_hash(a) == compute_hash(b)


def test_find_duplicates_groups_identical_files(tmp_path: Path) -> None:
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    c = tmp_path / "c.txt"
    a.write_bytes(b"duplicate")
    b.write_bytes(b"duplicate")
    c.write_bytes(b"unique")

    groups = find_duplicates([_file_info(a), _file_info(b), _file_info(c)])

    assert len(groups) == 1
    (paths,) = groups.values()
    assert set(paths) == {a, b}


def test_find_duplicates_returns_empty_when_all_unique(tmp_path: Path) -> None:
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    assert find_duplicates([_file_info(a), _file_info(b)]) == {}
