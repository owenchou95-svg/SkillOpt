"""CEO prompt-builder task dataloader."""
from __future__ import annotations

from skillopt.datasets.base import SplitDataLoader


class CEODataLoader(SplitDataLoader):
    """Load rough-request prompt-building tasks from JSON split files."""
