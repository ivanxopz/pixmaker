"""MVP acceptance tests using only Python's standard unittest runner."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import from_millimeters, merge_paths, remove_path, to_millimeters
from printready.exporter import export_job
from printready.layout import build_layout
from printready.models import ImageAsset
from printready.profile import load_profile
from printready.validator import validate_file, validate_files


ROOT = Path(__file__).resolve().parent.parent


class PrintReadyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.profile = load_profile(ROOT / "profiles" / "a4.json")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def create_image(
        self, name: str, size: tuple[int, int] = (1200, 1800)
    ) -> Path:
        path = self.directory / name
        Image.new("RGB", size, "#2878b5").save(path)
        return path

    def test_valid_image_passes_preflight(self) -> None:
        asset = validate_file(self.create_image("valid.jpg"), self.profile)
        self.assertTrue(asset.is_valid)
        self.assertGreaterEqual(asset.effective_dpi, 300)

    def test_successive_selections_accumulate_without_duplicates(self) -> None:
        first = self.directory / "first.jpg"
        second = self.directory / "second.jpg"
        result = merge_paths([first], [second, first])
        self.assertEqual(result, [first.resolve(), second.resolve()])

    def test_remove_path_only_updates_order_without_deleting_source(self) -> None:
        first = self.create_image("keep.jpg")
        second = self.create_image("remove.jpg")
        result = remove_path([first, second], second)
        self.assertEqual(result, [first])
        self.assertTrue(second.is_file())

    def test_unit_conversion_preserves_physical_size(self) -> None:
        self.assertEqual(from_millimeters(240, "cm"), 24)
        self.assertEqual(to_millimeters(24, "cm"), 240)
        self.assertEqual(to_millimeters(90, "mm"), 90)

    def test_low_resolution_is_rejected(self) -> None:
        asset = validate_file(
            self.create_image("small.png", (200, 300)), self.profile
        )
        self.assertFalse(asset.is_valid)
        self.assertIn("low_resolution", [issue.code for issue in asset.issues])

    def test_moderate_resolution_is_accepted_with_warning(self) -> None:
        asset = validate_file(
            self.create_image("acceptable.png", (300, 450)), self.profile
        )
        self.assertTrue(asset.is_valid)
        self.assertIn(
            "moderate_resolution", [issue.code for issue in asset.issues]
        )

    def test_corrupt_file_is_rejected(self) -> None:
        path = self.directory / "broken.jpg"
        path.write_text("not an image", encoding="utf-8")
        asset = validate_file(path, self.profile)
        self.assertFalse(asset.is_valid)
        self.assertEqual(asset.issues[0].code, "unreadable")

    def test_layout_paginates_without_overlap(self) -> None:
        paths = [self.create_image(f"{index}.jpg") for index in range(10)]
        assets = validate_files(paths, self.profile)
        layout = build_layout(assets, self.profile)
        self.assertEqual(layout.page_count, 2)
        boxes = [
            (item.page, item.x_mm, item.y_mm, item.width_mm, item.height_mm)
            for item in layout.placements
        ]
        self.assertEqual(len(boxes), len(set(boxes)))

    def test_custom_square_size_recalculates_capacity(self) -> None:
        custom_profile = dict(self.profile)
        custom_profile["item_width_mm"] = 40
        custom_profile["item_height_mm"] = 40
        paths = [self.create_image(f"square-{index}.jpg") for index in range(25)]
        assets = validate_files(paths, custom_profile)
        layout = build_layout(assets, custom_profile)
        self.assertEqual(layout.page_count, 2)

    def test_a3_format_increases_available_capacity(self) -> None:
        paths = [self.create_image(f"format-{index}.jpg") for index in range(20)]
        assets = validate_files(paths, self.profile)
        a4_layout = build_layout(assets, self.profile)
        a3_profile = dict(self.profile)
        a3_profile["page_width_mm"] = 297
        a3_profile["page_height_mm"] = 420
        a3_layout = build_layout(assets, a3_profile)
        self.assertLess(a3_layout.page_count, a4_layout.page_count)

    def test_two_mug_wraps_fit_a4_landscape_with_ten_mm_margins(self) -> None:
        mug_profile = dict(self.profile)
        mug_profile.update(
            {
                "page_width_mm": 297,
                "page_height_mm": 210,
                "item_width_mm": 240,
                "item_height_mm": 90,
                "margin_mm": 10,
                "gap_mm": 10,
            }
        )
        paths = [self.create_image(f"mug-{index}.jpg") for index in range(2)]
        assets = validate_files(paths, mug_profile)
        layout = build_layout(assets, mug_profile)
        self.assertEqual(layout.page_count, 1)
        self.assertEqual(len(layout.placements), 2)
        self.assertEqual(layout.placements[0].y_mm, 10)
        self.assertEqual(layout.placements[1].y_mm, 110)

    def test_two_invitations_fit_a4_landscape(self) -> None:
        invitation_profile = dict(self.profile)
        invitation_profile.update(
            {
                "page_width_mm": 297,
                "page_height_mm": 210,
                "item_width_mm": 100,
                "item_height_mm": 150,
            }
        )
        paths = [self.create_image(f"invite-{index}.jpg") for index in range(2)]
        layout = build_layout(
            validate_files(paths, invitation_profile), invitation_profile
        )
        self.assertEqual(layout.page_count, 1)

    def test_ten_business_cards_fit_a4(self) -> None:
        card_profile = dict(self.profile)
        card_profile.update({"item_width_mm": 90, "item_height_mm": 50})
        paths = [self.create_image(f"card-{index}.jpg") for index in range(10)]
        layout = build_layout(validate_files(paths, card_profile), card_profile)
        self.assertEqual(layout.page_count, 1)

    def test_new_presets_fit_multiple_items_on_portrait_a4(self) -> None:
        presets = {
            "thank_you": (90, 50, 10),
            "coupon": (90, 50, 10),
            "loyalty": (90, 50, 10),
            "bookmark": (50, 180, 3),
            "price_qr": (50, 30, 24),
            "hang_tag": (50, 90, 9),
            "ticket": (150, 50, 5),
            "gift_card": (150, 100, 2),
        }
        for name, (width, height, capacity) in presets.items():
            with self.subTest(preset=name):
                profile = dict(self.profile)
                profile.update(
                    {
                        "page_width_mm": 210,
                        "page_height_mm": 297,
                        "item_width_mm": width,
                        "item_height_mm": height,
                    }
                )
                assets = [
                    ImageAsset(path=Path(f"{name}-{index}.jpg"))
                    for index in range(capacity)
                ]
                self.assertEqual(build_layout(assets, profile).page_count, 1)
                self.assertEqual(
                    build_layout(
                        [*assets, ImageAsset(path=Path("overflow.jpg"))],
                        profile,
                    ).page_count,
                    2,
                )

    def test_export_creates_pdf_and_auditable_report(self) -> None:
        assets = validate_files(
            [self.create_image("one.jpg"), self.create_image("two.png")],
            self.profile,
        )
        layout = build_layout(assets, self.profile)
        pdf, report = export_job(assets, layout, self.profile, self.directory / "out")
        self.assertTrue(pdf.is_file())
        self.assertGreater(pdf.stat().st_size, 1000)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["valid_files"], 2)
        self.assertEqual(data["summary"]["pages"], 1)
        second_pdf, second_report = export_job(
            assets, layout, self.profile, self.directory / "out"
        )
        self.assertNotEqual(pdf, second_pdf)
        self.assertNotEqual(report, second_report)
        self.assertTrue(second_pdf.is_file())
        self.assertTrue(second_report.is_file())

    def test_export_can_create_only_pdf(self) -> None:
        assets = validate_files([self.create_image("only-pdf.jpg")], self.profile)
        layout = build_layout(assets, self.profile)
        pdf, report = export_job(
            assets,
            layout,
            self.profile,
            self.directory / "pdf-only",
            include_report=False,
        )
        self.assertTrue(pdf.is_file())
        self.assertIsNone(report)
        self.assertEqual(list((self.directory / "pdf-only").glob("*.json")), [])


if __name__ == "__main__":
    unittest.main()
