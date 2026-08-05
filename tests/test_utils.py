"""Unit tests for :mod:`organizer.utils`."""

from __future__ import annotations

from pathlib import Path

import pytest

from organizer.utils import human_readable_size, unique_destination


@pytest.mark.parametrize(
    "num_bytes, expected",
    [
        (0, "0 B"),
        (512, "512 B"),
        (1024, "1.0 KB"),
        (1536, "1.5 KB"),
        (1048576, "1.0 MB"),
        (-5, "0 B"),  # negatives clamp to zero
    ],
)
def test_human_readable_size(num_bytes: int, expected: str) -> None:
    assert human_readable_size(num_bytes) == expected


def test_unique_destination_no_collision(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    assert unique_destination(target) == target


def test_unique_destination_with_collisions(tmp_path: Path) -> None:
    (tmp_path / "file.txt").write_text("a", encoding="utf-8")
    (tmp_path / "file (1).txt").write_text("b", encoding="utf-8")

    result = unique_destination(tmp_path / "file.txt")
    assert result == tmp_path / "file (2).txt"
    assert not result.exists()
