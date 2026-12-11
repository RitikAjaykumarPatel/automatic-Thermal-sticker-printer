"""Pytest fixtures for SmartLabel test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from database.sqlite_db import SQLiteDatabase
from scripts.generate_sample_workbook import create_sample_workbook


@pytest.fixture()
def temp_db(tmp_path: Path) -> SQLiteDatabase:
    return SQLiteDatabase(db_path=tmp_path / "test_smartlabel.db")


@pytest.fixture()
def sample_workbook_path(tmp_path: Path) -> Path:
    return create_sample_workbook(tmp_path / "sample_products.xlsx")
