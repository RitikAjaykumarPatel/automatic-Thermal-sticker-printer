"""CLI helper to create or remove the SmartLabel Desktop shortcut."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.shortcut_service import create_desktop_shortcut, remove_desktop_shortcut


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or remove SmartLabel Desktop shortcut.")
    parser.add_argument(
        "--exe",
        type=Path,
        default=None,
        help="Optional explicit path to SmartLabel.exe.",
    )
    parser.add_argument(
        "--icon",
        type=Path,
        default=None,
        help="Optional .ico file to use for the Desktop shortcut.",
    )
    parser.add_argument(
        "--remove",
        action="store_true",
        help="Remove the SmartLabel Desktop shortcut instead of creating it.",
    )
    args = parser.parse_args()

    if args.remove:
        removed = remove_desktop_shortcut()
        print("Desktop shortcut removed." if removed else "No Desktop shortcut found.")
        return 0

    shortcut = create_desktop_shortcut(explicit_exe=args.exe, explicit_icon=args.icon)
    print(f"Desktop shortcut created: {shortcut}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
