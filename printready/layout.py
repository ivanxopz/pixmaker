"""Deterministic row-based A4 imposition."""

from __future__ import annotations

from math import floor
from typing import Any, Sequence

from .models import ImageAsset, LayoutResult, Placement


def build_layout(
    assets: Sequence[ImageAsset], profile: dict[str, Any]
) -> LayoutResult:
    if not assets:
        return LayoutResult([], 0, 0.0, 0.0)

    page_width = float(profile["page_width_mm"])
    page_height = float(profile["page_height_mm"])
    margin = float(profile["margin_mm"])
    gap = float(profile["gap_mm"])
    item_width = float(profile["item_width_mm"])
    item_height = float(profile["item_height_mm"])
    usable_width = page_width - (2 * margin)
    usable_height = page_height - (2 * margin)

    columns = floor((usable_width + gap) / (item_width + gap))
    rows = floor((usable_height + gap) / (item_height + gap))
    if columns < 1 or rows < 1:
        raise ValueError("El tamaño de pieza no cabe en la página configurada.")

    capacity = columns * rows
    placements: list[Placement] = []
    for index, _asset in enumerate(assets):
        page = index // capacity
        slot = index % capacity
        row, column = divmod(slot, columns)
        placements.append(
            Placement(
                asset_index=index,
                page=page,
                x_mm=margin + column * (item_width + gap),
                y_mm=margin + row * (item_height + gap),
                width_mm=item_width,
                height_mm=item_height,
            )
        )

    page_count = placements[-1].page + 1
    printable_area = usable_width * usable_height * page_count
    occupied_area = item_width * item_height * len(placements)
    utilization = min(100.0, occupied_area / printable_area * 100.0)
    return LayoutResult(
        placements=placements,
        page_count=page_count,
        utilization_percent=utilization,
        waste_percent=100.0 - utilization,
    )

