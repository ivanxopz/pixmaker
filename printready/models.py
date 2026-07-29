"""Domain models shared by validation, layout and export."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    severity: str = "error"


@dataclass
class ImageAsset:
    path: Path
    width: int = 0
    height: int = 0
    image_format: str = ""
    effective_dpi: float = 0.0
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


@dataclass(frozen=True)
class Placement:
    asset_index: int
    page: int
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float


@dataclass
class LayoutResult:
    placements: list[Placement]
    page_count: int
    utilization_percent: float
    waste_percent: float

