"""Unit tests for :mod:`organizer.config`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from organizer.config import Config, ConfigError


def test_default_config_loads() -> None:
    config = Config.default()
    assert config.category_for_extension(".png") == "Images"
    assert config.category_for_extension(".PDF") == "Documents"  # case-insensitive


def test_unknown_extension_uses_default_category() -> None:
    config = Config.default()
    assert config.category_for_extension(".xyz") == config.default_category


def test_is_ignored() -> None:
    config = Config.default()
    assert config.is_ignored(".DS_Store") is True
    assert config.is_ignored("photo.png") is False


def test_from_dict_rejects_missing_categories() -> None:
    with pytest.raises(ConfigError):
        Config.from_dict({"default_category": "Others"})


def test_from_dict_rejects_bad_extension_list() -> None:
    with pytest.raises(ConfigError):
        Config.from_dict({"categories": {"Images": "not-a-list"}})


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        Config.load(tmp_path / "does_not_exist.json")


def test_load_invalid_json_raises(tmp_path: Path) -> None:
    bad = tmp_path / "rules.json"
    bad.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ConfigError):
        Config.load(bad)


def test_roundtrip_write_and_load(tmp_path: Path) -> None:
    path = tmp_path / "rules.json"
    Config.write_default(path)
    loaded = Config.load(path)
    original = json.loads(path.read_text(encoding="utf-8"))
    assert set(loaded.categories) == set(original["categories"])
