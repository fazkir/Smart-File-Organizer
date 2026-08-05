"""Configuration loading and validation for the Smart File Organizer.

The organizer is driven entirely by a JSON rules file so that end users can
customise how files are grouped without editing any Python code. This module is
responsible for reading that file, validating its shape, and exposing a small,
convenient API for the rest of the application.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Mapping


class ConfigError(Exception):
    """Raised when the configuration file is missing, unreadable, or invalid."""


# A sensible built-in configuration. It is used to generate a starter
# ``rules.json`` and as a fallback so the tool remains usable out of the box.
DEFAULT_RULES: Dict[str, object] = {
    "categories": {
        "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".tiff"],
        "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md"],
        "Spreadsheets": [".xls", ".xlsx", ".csv", ".ods"],
        "Presentations": [".ppt", ".pptx", ".odp"],
        "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
        "Video": [".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm"],
        "Archives": [".zip", ".tar", ".gz", ".rar", ".7z", ".bz2"],
        "Code": [".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs", ".rb"],
        "Executables": [".exe", ".msi", ".dmg", ".deb", ".rpm", ".app"],
    },
    "default_category": "Others",
    "ignored_names": [".DS_Store", "Thumbs.db", "desktop.ini"],
}


class Config:
    """In-memory representation of the organizer's rules.

    Attributes:
        categories: Mapping of category name to the list of file extensions
            (lower-cased, dot-prefixed) that belong to it.
        default_category: Folder name used for files whose extension matches no
            category.
        ignored_names: File names that should never be organized (e.g. OS
            metadata files).
    """

    def __init__(
        self,
        categories: Mapping[str, List[str]],
        default_category: str,
        ignored_names: List[str],
    ) -> None:
        self.categories: Dict[str, List[str]] = {
            name: [ext.lower() for ext in extensions]
            for name, extensions in categories.items()
        }
        self.default_category = default_category
        self.ignored_names = list(ignored_names)

        # Build a flat extension -> category lookup once, at construction time,
        # so categorization is an O(1) dictionary access rather than a scan.
        self._extension_map: Dict[str, str] = {}
        for category_name, extensions in self.categories.items():
            for extension in extensions:
                self._extension_map[extension.lower()] = category_name

    def category_for_extension(self, extension: str) -> str:
        """Return the category folder name for a given file extension.

        Args:
            extension: A file extension such as ``".png"``. Case-insensitive.

        Returns:
            The matching category name, or ``default_category`` if the
            extension is not recognised.
        """
        return self._extension_map.get(extension.lower(), self.default_category)

    def is_ignored(self, file_name: str) -> bool:
        """Return ``True`` if ``file_name`` should be skipped entirely."""
        return file_name in self.ignored_names

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "Config":
        """Build and validate a :class:`Config` from a raw dictionary.

        Raises:
            ConfigError: If required keys are missing or have the wrong type.
        """
        categories = data.get("categories")
        if not isinstance(categories, dict) or not categories:
            raise ConfigError(
                "Configuration must contain a non-empty 'categories' object."
            )

        for name, extensions in categories.items():
            if not isinstance(extensions, list) or not all(
                isinstance(ext, str) for ext in extensions
            ):
                raise ConfigError(
                    f"Category '{name}' must map to a list of extension strings."
                )

        default_category = data.get("default_category", "Others")
        if not isinstance(default_category, str) or not default_category:
            raise ConfigError("'default_category' must be a non-empty string.")

        ignored_names = data.get("ignored_names", [])
        if not isinstance(ignored_names, list) or not all(
            isinstance(name, str) for name in ignored_names
        ):
            raise ConfigError("'ignored_names' must be a list of strings.")

        return cls(
            categories=categories,
            default_category=default_category,
            ignored_names=ignored_names,
        )

    @classmethod
    def load(cls, config_path: Path) -> "Config":
        """Load configuration from a JSON file on disk.

        Args:
            config_path: Path to the ``rules.json`` file.

        Raises:
            ConfigError: If the file is missing, is not valid JSON, or fails
                validation.
        """
        try:
            raw_text = config_path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise ConfigError(f"Configuration file not found: {config_path}") from exc
        except OSError as exc:
            raise ConfigError(f"Could not read configuration file: {exc}") from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Invalid JSON in {config_path}: {exc}") from exc

        return cls.from_dict(data)

    @classmethod
    def default(cls) -> "Config":
        """Return a :class:`Config` built from :data:`DEFAULT_RULES`."""
        return cls.from_dict(DEFAULT_RULES)

    @staticmethod
    def write_default(config_path: Path) -> None:
        """Write the built-in default rules to ``config_path`` as JSON."""
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            json.dumps(DEFAULT_RULES, indent=2) + "\n", encoding="utf-8"
        )
