"""PDF and auditable JSON report export."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from .models import ImageAsset, LayoutResult

MM_TO_PT = 72.0 / 25.4


def _renderable_image(path: Path) -> tuple[ImageReader, int, int, io.BytesIO]:
    """Prepare a safe RGB copy in memory; the source file is never modified."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        width, height = image.size
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=95)
    buffer.seek(0)
    return ImageReader(buffer), width, height, buffer


def _draw_contained(
    canvas: Canvas,
    path: Path,
    x_mm: float,
    y_top_mm: float,
    box_width_mm: float,
    box_height_mm: float,
    page_height_mm: float,
) -> None:
    image, pixel_width, pixel_height, _buffer = _renderable_image(path)
    scale = min(box_width_mm / pixel_width, box_height_mm / pixel_height)
    draw_width = pixel_width * scale
    draw_height = pixel_height * scale
    x = x_mm + (box_width_mm - draw_width) / 2
    y_from_bottom = page_height_mm - y_top_mm - box_height_mm
    y = y_from_bottom + (box_height_mm - draw_height) / 2
    canvas.drawImage(
        image,
        x * MM_TO_PT,
        y * MM_TO_PT,
        draw_width * MM_TO_PT,
        draw_height * MM_TO_PT,
        preserveAspectRatio=True,
        mask="auto",
    )
    canvas.rect(
        x_mm * MM_TO_PT,
        y_from_bottom * MM_TO_PT,
        box_width_mm * MM_TO_PT,
        box_height_mm * MM_TO_PT,
        stroke=1,
        fill=0,
    )


def export_pdf(
    valid_assets: Sequence[ImageAsset],
    layout: LayoutResult,
    profile: dict[str, Any],
    path: Path,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    width_pt = float(profile["page_width_mm"]) * MM_TO_PT
    height_pt = float(profile["page_height_mm"]) * MM_TO_PT
    canvas = Canvas(str(path), pagesize=(width_pt, height_pt))

    current_page = 0
    for placement in layout.placements:
        while current_page < placement.page:
            canvas.showPage()
            current_page += 1
        asset = valid_assets[placement.asset_index]
        _draw_contained(
            canvas,
            asset.path,
            placement.x_mm,
            placement.y_mm,
            placement.width_mm,
            placement.height_mm,
            float(profile["page_height_mm"]),
        )
    canvas.save()
    return path


def export_report(
    assets: Sequence[ImageAsset],
    layout: LayoutResult,
    profile: dict[str, Any],
    path: Path,
) -> Path:
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profile": profile["name"],
        "summary": {
            "input_files": len(assets),
            "valid_files": sum(asset.is_valid for asset in assets),
            "invalid_files": sum(not asset.is_valid for asset in assets),
            "pages": layout.page_count,
            "utilization_percent": round(layout.utilization_percent, 2),
            "waste_percent": round(layout.waste_percent, 2),
        },
        "files": [
            {
                "name": asset.path.name,
                "format": asset.image_format,
                "width_px": asset.width,
                "height_px": asset.height,
                "effective_dpi": round(asset.effective_dpi, 2),
                "valid": asset.is_valid,
                "issues": [
                    {
                        "code": issue.code,
                        "severity": issue.severity,
                        "message": issue.message,
                    }
                    for issue in asset.issues
                ],
            }
            for asset in assets
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def export_job(
    assets: Sequence[ImageAsset],
    layout: LayoutResult,
    profile: dict[str, Any],
    output_dir: Path,
    include_report: bool = True,
) -> tuple[Path, Path | None]:
    output_dir.mkdir(parents=True, exist_ok=True)
    valid_assets = [asset for asset in assets if asset.is_valid]

    def dimension_token(value: float) -> str:
        number = float(value)
        return str(int(number)) if number.is_integer() else f"{number:g}".replace(".", "-")

    known_pages = {
        (148.0, 210.0): "A5",
        (210.0, 297.0): "A4",
        (297.0, 420.0): "A3",
        (297.0, 210.0): "A4H",
        (215.9, 279.4): "CARTA",
        (216.0, 330.0): "OFICIO",
    }
    page_key = (
        round(float(profile["page_width_mm"]), 1),
        round(float(profile["page_height_mm"]), 1),
    )
    raw_page_label = str(
        profile.get("page_label") or known_pages.get(page_key) or "HOJA"
    )
    page_label = "".join(
        character for character in raw_page_label.upper() if character.isalnum()
    ) or "HOJA"
    piece = (
        f"{dimension_token(profile['item_width_mm'])}x"
        f"{dimension_token(profile['item_height_mm'])}mm"
    )
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"PIXMAKER_{page_label}_{piece}_{timestamp}"
    pdf_path = output_dir / f"{base_name}.pdf"
    report_path = output_dir / f"{base_name}.json"
    counter = 2
    while pdf_path.exists() or report_path.exists():
        pdf_path = output_dir / f"{base_name}_{counter}.pdf"
        report_path = output_dir / f"{base_name}_{counter}.json"
        counter += 1

    pdf_path = export_pdf(valid_assets, layout, profile, pdf_path)
    if include_report:
        report_path = export_report(assets, layout, profile, report_path)
    else:
        report_path = None
    return pdf_path, report_path
