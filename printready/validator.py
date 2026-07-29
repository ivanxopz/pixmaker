"""Non-destructive image preflight checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from PIL import Image, UnidentifiedImageError

from .models import ImageAsset, ValidationIssue


def effective_dpi(width: int, height: int, profile: dict[str, Any]) -> float:
    """Return the limiting DPI when printed inside the configured item box."""
    horizontal = width / (float(profile["item_width_mm"]) / 25.4)
    vertical = height / (float(profile["item_height_mm"]) / 25.4)
    return min(horizontal, vertical)


def validate_file(path: Path, profile: dict[str, Any]) -> ImageAsset:
    asset = ImageAsset(path=path)
    if not path.is_file():
        asset.issues.append(ValidationIssue("missing", "El archivo no existe"))
        return asset
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            asset.width, asset.height = image.size
            asset.image_format = (image.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError):
        asset.issues.append(
            ValidationIssue("unreadable", "Archivo dañado o imagen no compatible")
        )
        return asset

    if asset.image_format not in profile["allowed_formats"]:
        asset.issues.append(
            ValidationIssue(
                "format",
                f"Formato {asset.image_format or 'desconocido'} no permitido",
            )
        )
    asset.effective_dpi = effective_dpi(asset.width, asset.height, profile)
    minimum_dpi = float(profile["minimum_dpi"])
    recommended_dpi = float(profile.get("recommended_dpi", 200))
    if asset.effective_dpi < minimum_dpi:
        asset.issues.append(
            ValidationIssue(
                "low_resolution",
                f"Resolución insuficiente: {asset.effective_dpi:.0f} DPI efectivos",
            )
        )
    elif asset.effective_dpi < recommended_dpi:
        asset.issues.append(
            ValidationIssue(
                "moderate_resolution",
                f"Resolución aceptable: {asset.effective_dpi:.0f} DPI efectivos",
                severity="warning",
            )
        )
    return asset


def validate_files(
    paths: Iterable[Path], profile: dict[str, Any]
) -> list[ImageAsset]:
    return [validate_file(Path(path), profile) for path in paths]
