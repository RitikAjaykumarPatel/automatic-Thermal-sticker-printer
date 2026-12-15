"""Application services package."""

from services.colour_service import ColourService
from services.layout_service import LayoutService
from services.preview_service import PreviewService
from services.print_history_service import PrintHistoryService
from services.product_service import ProductLookupBundle, ProductService
from services.shortcut_service import (
    create_desktop_shortcut,
    desktop_shortcut_exists,
    get_desktop_dir,
    get_desktop_shortcut_path,
    open_desktop_folder,
    remove_desktop_shortcut,
)

__all__ = [
    "ColourService",
    "LayoutService",
    "PreviewService",
    "PrintHistoryService",
    "ProductLookupBundle",
    "ProductService",
    "create_desktop_shortcut",
    "desktop_shortcut_exists",
    "get_desktop_dir",
    "get_desktop_shortcut_path",
    "open_desktop_folder",
    "remove_desktop_shortcut",
]
