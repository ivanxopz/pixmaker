"""Profile loading and configuration validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_PROFILE_PATH = Path(__file__).resolve().parent.parent / "profiles" / "a4.json"

REQUIRED_KEYS = {
    "name",
    "page_width_mm",
    "page_height_mm",
    "margin_mm",
    "gap_mm",
    "item_width_mm",
    "item_height_mm",
    "minimum_dpi",
    "allowed_formats",
}


def load_profile(path: str | Path = DEFAULT_PROFILE_PATH) -> dict[str, Any]:
    profile_path = Path(path)
    with profile_path.open("r", encoding="utf-8") as source:
        profile = json.load(source)
    missing = REQUIRED_KEYS.difference(profile)
    if missing:
        raise ValueError(f"Perfil incompleto; faltan: {', '.join(sorted(missing))}")
    numeric_keys = REQUIRED_KEYS.difference({"name", "allowed_formats"})
    if any(float(profile[key]) <= 0 for key in numeric_keys):
        raise ValueError("Las dimensiones y el DPI del perfil deben ser positivos.")
    profile["allowed_formats"] = [
        str(item).upper() for item in profile["allowed_formats"]
    ]
    return profile

