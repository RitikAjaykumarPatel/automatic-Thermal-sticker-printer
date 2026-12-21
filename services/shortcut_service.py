"""Windows desktop shortcut creation and management for SmartLabel."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional

from config.constants import APP_NAME, APP_SUBTITLE, get_app_icon_path, get_project_root

logger = logging.getLogger("smartlabel.shortcut")

_CSIDL_DESKTOPDIRECTORY = 0x0010


@dataclass(frozen=True)
class ShortcutTarget:
    """Resolved target executable, arguments, working directory, and icon for a .lnk."""

    target_path: Path
    arguments: str
    working_dir: Path
    icon_path: Optional[Path]


def get_desktop_dir() -> Path:
    """Return the active user Desktop directory (respecting OneDrive folder redirection)."""
    if os.name == "nt":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(260)
            result = ctypes.windll.shell32.SHGetFolderPathW(
                0, _CSIDL_DESKTOPDIRECTORY, None, 0, buf
            )
            if result == 0 and buf.value:
                path = Path(buf.value)
                if path.exists():
                    return path
        except Exception:
            logger.debug("SHGetFolderPathW failed; falling back to home/Desktop.")
    return Path.home() / "Desktop"


def get_desktop_shortcut_path(
    shortcut_name: str = APP_NAME,
    desktop_dir: Optional[Path] = None,
) -> Path:
    """Return the full path to the Desktop .lnk shortcut file."""
    base = desktop_dir if desktop_dir is not None else get_desktop_dir()
    return base / f"{shortcut_name}.lnk"


def desktop_shortcut_exists(
    shortcut_name: str = APP_NAME,
    desktop_dir: Optional[Path] = None,
) -> bool:
    """Return True if the Desktop shortcut currently exists."""
    return get_desktop_shortcut_path(shortcut_name=shortcut_name, desktop_dir=desktop_dir).is_file()


def resolve_launch_target(
    explicit_exe: Optional[Path] = None,
    prefer_dist_exe: bool = True,
    explicit_icon: Optional[Path] = None,
) -> ShortcutTarget:
    """Determine the target command and icon for launching SmartLabel."""
    if explicit_exe is not None:
        exe = Path(explicit_exe).resolve()
        if exe.suffix.lower() != ".exe":
            raise ValueError(f"Expected a Windows .exe file: {exe}")
        if not exe.is_file():
            raise FileNotFoundError(f"Executable not found: {exe}")
        target = ShortcutTarget(
            target_path=exe,
            arguments="",
            working_dir=exe.parent,
            icon_path=exe,
        )
    elif getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        target = ShortcutTarget(
            target_path=exe,
            arguments="",
            working_dir=exe.parent,
            icon_path=exe,
        )
    else:
        repo_root = Path(__file__).resolve().parent.parent
        dist_exe = repo_root / "dist" / APP_NAME / f"{APP_NAME}.exe"
        if prefer_dist_exe and dist_exe.is_file():
            target = ShortcutTarget(
                target_path=dist_exe,
                arguments="",
                working_dir=dist_exe.parent,
                icon_path=dist_exe,
            )
        else:
            python_exe = Path(sys.executable)
            pythonw = python_exe.with_name("pythonw.exe")
            launcher = pythonw if pythonw.is_file() else python_exe
            main_script = get_project_root() / "main.py"
            target = ShortcutTarget(
                target_path=launcher,
                arguments=f'"{main_script}"',
                working_dir=main_script.parent,
                icon_path=_fallback_icon_path(),
            )

    if explicit_icon is not None:
        icon = Path(explicit_icon).resolve()
        if icon.suffix.lower() != ".ico":
            raise ValueError(f"Expected a .ico icon file: {icon}")
        if not icon.is_file():
            raise FileNotFoundError(f"Icon file not found: {icon}")
        target = replace(target, icon_path=icon)
    return target


def _fallback_icon_path() -> Optional[Path]:
    icon = get_app_icon_path()
    return icon if icon.is_file() else None


def _create_lnk_via_com(shortcut_path: Path, target: ShortcutTarget, description: str) -> None:
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortcut(str(shortcut_path))
        shortcut.TargetPath = str(target.target_path)
        shortcut.Arguments = target.arguments
        shortcut.WorkingDirectory = str(target.working_dir)
        shortcut.Description = description
        if target.icon_path is not None and target.icon_path.exists():
            shortcut.IconLocation = f"{target.icon_path},0"
        shortcut.Save()
    finally:
        pythoncom.CoUninitialize()


def _ps_quote(value: str) -> str:
    return value.replace("'", "''")


def _create_lnk_via_powershell(shortcut_path: Path, target: ShortcutTarget, description: str) -> None:
    lines = [
        "$shell = New-Object -ComObject WScript.Shell",
        f"$sc = $shell.CreateShortcut('{_ps_quote(str(shortcut_path))}')",
        f"$sc.TargetPath = '{_ps_quote(str(target.target_path))}'",
        f"$sc.Arguments = '{_ps_quote(target.arguments)}'",
        f"$sc.WorkingDirectory = '{_ps_quote(str(target.working_dir))}'",
        f"$sc.Description = '{_ps_quote(description)}'",
    ]
    if target.icon_path is not None and target.icon_path.exists():
        lines.append(f"$sc.IconLocation = '{_ps_quote(str(target.icon_path))},0'")
    lines.append("$sc.Save()")

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", "; ".join(lines)],
        check=True,
        capture_output=True,
        text=True,
        creationflags=creation_flags,
    )


def create_desktop_shortcut(
    shortcut_name: str = APP_NAME,
    desktop_dir: Optional[Path] = None,
    explicit_exe: Optional[Path] = None,
    prefer_dist_exe: bool = True,
    explicit_icon: Optional[Path] = None,
) -> Path:
    """Create or update a Windows Desktop shortcut (.lnk) for SmartLabel."""
    if os.name != "nt":
        raise RuntimeError("Windows Desktop shortcuts are only supported on Windows.")

    target_dir = desktop_dir if desktop_dir is not None else get_desktop_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    shortcut_path = get_desktop_shortcut_path(shortcut_name=shortcut_name, desktop_dir=target_dir)
    target = resolve_launch_target(
        explicit_exe=explicit_exe,
        prefer_dist_exe=prefer_dist_exe,
        explicit_icon=explicit_icon,
    )
    description = f"{APP_NAME} — {APP_SUBTITLE}"

    try:
        _create_lnk_via_com(shortcut_path, target, description)
    except ImportError:
        logger.info("win32com unavailable; creating shortcut via PowerShell WScript.Shell.")
        _create_lnk_via_powershell(shortcut_path, target, description)

    logger.info("Created desktop shortcut at %s -> %s", shortcut_path, target.target_path)
    return shortcut_path


def remove_desktop_shortcut(
    shortcut_name: str = APP_NAME,
    desktop_dir: Optional[Path] = None,
) -> bool:
    """Remove the Desktop shortcut if present. Returns True if removed."""
    shortcut_path = get_desktop_shortcut_path(shortcut_name=shortcut_name, desktop_dir=desktop_dir)
    if shortcut_path.is_file():
        shortcut_path.unlink()
        logger.info("Removed desktop shortcut at %s", shortcut_path)
        return True
    return False


def open_desktop_folder(desktop_dir: Optional[Path] = None) -> Path:
    """Open the active Desktop folder in Windows Explorer."""
    target_dir = desktop_dir if desktop_dir is not None else get_desktop_dir()
    if os.name == "nt":
        os.startfile(str(target_dir))  # type: ignore[attr-defined]
    return target_dir
