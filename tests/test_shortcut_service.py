"""Tests for configurable desktop shortcut targets and icons."""

from __future__ import annotations

from pathlib import Path

import pytest

from config.settings import SettingsManager
from database.sqlite_db import SQLiteDatabase
from services.shortcut_service import (
    create_desktop_shortcut,
    desktop_shortcut_exists,
    remove_desktop_shortcut,
    resolve_launch_target,
)


def test_resolve_launch_target_accepts_custom_executable_and_icon(tmp_path: Path) -> None:
    executable = tmp_path / "SmartLabel.exe"
    icon = tmp_path / "custom.ico"
    executable.write_bytes(b"executable")
    icon.write_bytes(b"icon")

    target = resolve_launch_target(explicit_exe=executable, explicit_icon=icon)

    assert target.target_path == executable.resolve()
    assert target.working_dir == tmp_path.resolve()
    assert target.icon_path == icon.resolve()
    assert target.arguments == ""


def test_resolve_launch_target_rejects_missing_custom_files(tmp_path: Path) -> None:
    executable = tmp_path / "missing.exe"
    icon = tmp_path / "missing.ico"

    with pytest.raises(FileNotFoundError, match="Executable not found"):
        resolve_launch_target(explicit_exe=executable)

    executable.write_bytes(b"executable")
    with pytest.raises(FileNotFoundError, match="Icon file not found"):
        resolve_launch_target(explicit_exe=executable, explicit_icon=icon)


def test_shortcut_preferences_persist(temp_db: SQLiteDatabase) -> None:
    manager = SettingsManager(temp_db)
    settings = manager.load()
    settings.shortcut_executable_path = r"C:\SmartLabel\SmartLabel.exe"
    settings.shortcut_icon_path = r"C:\SmartLabel\brand.ico"

    manager.save(settings)
    loaded = manager.load()

    assert loaded.shortcut_executable_path == settings.shortcut_executable_path
    assert loaded.shortcut_icon_path == settings.shortcut_icon_path


def test_resolve_launch_target_requires_windows_file_extensions(tmp_path: Path) -> None:
    executable = tmp_path / "SmartLabel.bin"
    icon = tmp_path / "brand.png"
    executable.write_bytes(b"executable")
    icon.write_bytes(b"icon")

    with pytest.raises(ValueError, match="Windows .exe"):
        resolve_launch_target(explicit_exe=executable)
    executable = tmp_path / "SmartLabel.exe"
    executable.write_bytes(b"executable")
    with pytest.raises(ValueError, match=r"\.ico"):
        resolve_launch_target(explicit_exe=executable, explicit_icon=icon)


def test_create_and_remove_desktop_shortcut_in_temp_dir(tmp_path: Path) -> None:
    executable = tmp_path / "SmartLabel.exe"
    icon = tmp_path / "custom.ico"
    executable.write_bytes(b"executable")
    icon.write_bytes(b"icon")
    desktop_dir = tmp_path / "Desktop"

    shortcut = create_desktop_shortcut(
        shortcut_name="SmartLabelTest",
        desktop_dir=desktop_dir,
        explicit_exe=executable,
        explicit_icon=icon,
    )
    assert shortcut.is_file()
    assert desktop_shortcut_exists(shortcut_name="SmartLabelTest", desktop_dir=desktop_dir)
    assert remove_desktop_shortcut(shortcut_name="SmartLabelTest", desktop_dir=desktop_dir)
    assert not desktop_shortcut_exists(shortcut_name="SmartLabelTest", desktop_dir=desktop_dir)
