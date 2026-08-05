"""Integration tests for :mod:`organizer.mover` and :mod:`organizer.undo`.

These exercise the full move-then-undo round trip against a real temporary
filesystem, which is the most meaningful way to verify the safety guarantees.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from organizer.categorizer import build_plan
from organizer.config import Config
from organizer.mover import Mover
from organizer.scanner import scan_directory
from organizer.undo import UndoError, undo_last


def _seed_files(root: Path) -> None:
    (root / "photo.png").write_bytes(b"img")
    (root / "notes.txt").write_bytes(b"text")
    (root / "clip.mp4").write_bytes(b"video")


def test_organize_moves_files_into_categories(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    _seed_files(source)
    config = Config.default()

    plans = build_plan(list(scan_directory(source, config)), config, source)
    mover = Mover(manifest_dir=tmp_path / "manifests")
    result = mover.execute(plans)

    assert (source / "Images" / "photo.png").exists()
    assert (source / "Documents" / "notes.txt").exists()
    assert (source / "Video" / "clip.mp4").exists()
    assert result.manifest_path is not None and result.manifest_path.exists()


def test_dry_run_moves_nothing(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    _seed_files(source)
    config = Config.default()

    plans = build_plan(list(scan_directory(source, config)), config, source)
    mover = Mover(manifest_dir=tmp_path / "manifests", dry_run=True)
    result = mover.execute(plans)

    assert (source / "photo.png").exists()  # still in place
    assert not (source / "Images").exists()
    assert result.manifest_path is None


def test_undo_restores_original_layout(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    _seed_files(source)
    config = Config.default()
    manifest_dir = tmp_path / "manifests"

    plans = build_plan(list(scan_directory(source, config)), config, source)
    Mover(manifest_dir=manifest_dir).execute(plans)
    assert not (source / "photo.png").exists()  # it was moved

    undo_result = undo_last(manifest_dir)

    assert undo_result.restored == 3
    assert (source / "photo.png").exists()
    assert (source / "notes.txt").exists()
    assert (source / "clip.mp4").exists()


def test_undo_without_manifest_raises(tmp_path: Path) -> None:
    with pytest.raises(UndoError):
        undo_last(tmp_path / "empty_manifests")


def test_undo_consumes_manifest(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    _seed_files(source)
    config = Config.default()
    manifest_dir = tmp_path / "manifests"

    plans = build_plan(list(scan_directory(source, config)), config, source)
    Mover(manifest_dir=manifest_dir).execute(plans)
    undo_last(manifest_dir)

    # A second undo should now fail because the manifest was consumed.
    with pytest.raises(UndoError):
        undo_last(manifest_dir)
