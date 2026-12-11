"""Abstract base printer interface for modular print backends."""

from __future__ import annotations

from abc import ABC, abstractmethod

from models.layout import StickerLayoutPlan
from models.printer import PrintExecutionResult, PrinterConfig


class BasePrinter(ABC):
    """Contract implemented by TSPL and Windows driver print backends."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Human-readable identifier for this print backend."""

    @abstractmethod
    def print_sticker(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> PrintExecutionResult:
        """Send a print job for the validated StickerLayoutPlan and quantity."""

    @abstractmethod
    def test_print(self, config: PrinterConfig) -> PrintExecutionResult:
        """Send a 100x60 mm diagnostic alignment & sensor test label."""
