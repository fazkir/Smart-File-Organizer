"""Unit tests for :mod:`organizer.scanner` and :mod:`organizer.categorizer`."""

from __future__ import annotations

from pathlib import Path

import pytest

from organizer.categorizer import build_plan, categorize, summarize_plan
from organizer.config import Config
from organizer.scanner import FileInfo, scan_directory


def _make_tree(root: Path) -> None:
    """Create a small sample directory tree for scanning tests."""
    (root / "photo.png").write_text("img", encoding="utf-8")
    (root / "notes.txt").write_text("text", encoding="utf-8")
    (root / ".DS_Store").write_text("junk", encoding="utf-8")  # should be ignored
    sub = root / "sub"
    sub.mkdir()
    (sub / "song.mp3").write_text("audio", encoding="utf-8")


def test_scan_finds_files_recursively(tmp_path: Path) -> None:
    _make_tree(tmp_path)
    config = Config.default()
    names = {info.name for info in scan_directory(tmp_path, config)}
    assert names == {"photo.png", "notes.txt", "song.mp3"}


def test_scan_respects_ignored_names(tmp_path: Path) -> None:
    _make_tree(tmp_path)
    config = Config.default()
    names = {info.name for info in scan_directory(tmp_path, config)}
    assert ".DS_Store" not in names


def test_scan_non_recursive(tmp_path: Path) -> None:
    _make_tree(tmp_path)
    config = Config.default()
    names = {info.name for info in scan_directory(tmp_path, config, recursive=False)}
    assert "song.mp3" not in names  # lives in a subdirectory


def test_scan_rejects_non_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "afile.txt"
    file_path.write_text("hi", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        list(scan_directory(file_path, Config.default()))


def test_categorize_by_extension() -> None:
    config = Config.default()
    info = FileInfo(path=Path("/x/photo.PNG"), size=1, extension=".png")
    assert categorize(info, config) == "Images"


def test_categorize_no_extension_uses_default() -> None:
    config = Config.default()
    info = FileInfo(path=Path("/x/README"), size=1, extension="")
    assert categorize(info, config) == config.default_category


def test_build_plan_assigns_destinations(tmp_path: Path) -> None:
    config = Config.default()
    files = [
        FileInfo(path=tmp_path / "a.png", size=1, extension=".png"),
        FileInfo(path=tmp_path / "b.txt", size=1, extension=".txt"),
    ]
    plans = build_plan(files, config, tmp_path)
    destinations = {p.destination for p in plans}
    assert (tmp_path / "Images" / "a.png") in destinations
    assert (tmp_path / "Documents" / "b.txt") in destinations


def test_build_plan_skips_already_organized(tmp_path: Path) -> None:
    config = Config.default()
    images_dir = tmp_path / "Images"
    images_dir.mkdir()
    files = [FileInfo(path=images_dir / "a.png", size=1, extension=".png")]
    plans = build_plan(files, config, tmp_path)
    assert plans == []


def test_summarize_plan_counts_categories(tmp_path: Path) -> None:
    config = Config.default()
    files = [
        FileInfo(path=tmp_path / "a.png", size=1, extension=".png"),
        FileInfo(path=tmp_path / "b.png", size=1, extension=".png"),
        FileInfo(path=tmp_path / "c.txt", size=1, extension=".txt"),
    ]
    summary = summarize_plan(build_plan(files, config, tmp_path))
    assert summary == {"Images": 2, "Documents": 1}
