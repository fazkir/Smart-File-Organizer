"""Ensure the project root is importable when running the test suite.

Placing this file at the repository root lets ``pytest`` discover the
``organizer`` package regardless of the directory it is invoked from.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
