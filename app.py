"""PIXMAKER: GUI and command-line entry point."""

from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

from printready.exporter import export_job
from printready.layout import build_layout
from printready.profile import DEFAULT_PROFILE_PATH, load_profile
from printready.validator import validate_files


def merge_paths(
    existing: list[Path], incoming: list[Path], limit: int = 30
) -> list[Path]:
    """Accumulate paths without duplicates while preserving selection order."""
    combined = [path.resolve() for path in [*existing, *incoming]]
    return list(dict.fromkeys(combined))[:limit]


def remove_path(paths: list[Path], target: Path) -> list[Path]:
    target_resolved = target.resolve()
    return [path for path in paths if path.resolve() != target_resolved]


def to_millimeters(value: float, unit: str) -> float:
    return float(value) * 10.0 if unit == "cm" else float(value)


def from_millimeters(value: float, unit: str) -> float:
    return float(value) / 10.0 if unit == "cm" else float(value)


def run_cli(files: list[str], output: str, profile_path: str) -> int:
    """Validate files and export a print-ready PDF plus JSON report."""
    profile = load_profile(profile_path)
    expanded: list[Path] = []
    for item in files:
        matches = glob.glob(item)
        expanded.extend(Path(match) for match in matches or [item])
    assets = validate_files(expanded, profile)
    valid_assets = [asset for asset in assets if asset.is_valid]
    if not valid_assets:
        print("No hay imágenes válidas para exportar.", file=sys.stderr)
        for asset in assets:
            for issue in asset.issues:
                print(f"- {asset.path.name}: {issue.message}", file=sys.stderr)
        return 2

    layout = build_layout(valid_assets, profile)
    pdf_path, report_path = export_job(assets, layout, profile, Path(output))
    print(f"PDF: {pdf_path}")
    print(f"Reporte: {report_path}")
    print(
        f"Archivos válidos: {len(valid_assets)}/{len(assets)} | "
        f"Hojas: {layout.page_count} | Aprovechamiento: {layout.utilization_percent:.1f}%"
    )
    return 0


def run_gui(profile_path: str, screenshot_path: str | None = None) -> int:
    """Launch the PySide6 desktop interface."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPixmap
        from PySide6.QtWidgets import (
            QApplication,
            QAbstractItemView,
            QCheckBox,
            QComboBox,
            QDoubleSpinBox,
            QFileDialog,
            QGridLayout,
            QGroupBox,
            QHeaderView,
            QHBoxLayout,
            QLabel,
            QMainWindow,
            QMessageBox,
            QPushButton,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
            QWidget,
        )
    except ImportError:
        print(
            "PySide6 no está instalado. Ejecute: pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 3

    base_profile = load_profile(profile_path)

    class MainWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("PIXMAKER")
            self.resize(1040, 790)
            self.setMinimumSize(820, 560)
            self.setAcceptDrops(True)
            self.paths: list[Path] = []
            self.assets = []
            self.profile = dict(base_profile)
            self.display_unit = "mm"

            root = QWidget()
            root.setObjectName("AppRoot")
            layout = QVBoxLayout(root)
            layout.setContentsMargins(28, 24, 28, 24)
            layout.setSpacing(16)

            header = QLabel(
                "<span style='font-size:26px; font-weight:700;'>PIXMAKER</span><br>"
                "<span style='font-size:14px;'>Convierte tus imágenes en hojas listas "
                "para producir, sin sorpresas ni desperdicios.</span>"
            )
            header.setObjectName("Hero")
            header.setMinimumHeight(105)
            layout.addWidget(header)

            mode_box = QGroupBox("Elige qué quieres crear")
            mode_box.setObjectName("ModeBox")
            mode_layout = QHBoxLayout(mode_box)
            mode_layout.setContentsMargins(18, 20, 18, 16)
            mode_label = QLabel(
                "<b>Tipo de proyecto</b><br>"
                "<span style='color:#64748B;'>Cargaremos las medidas recomendadas.</span>"
            )
            self.mode_combo = QComboBox()
            self.mode_combo.setObjectName("ModeCombo")
            self.mode_combo.addItem("Stickers", "stickers")
            self.mode_combo.addItem("Etiquetas", "labels")
            self.mode_combo.addItem("Tazas 11 oz", "mugs")
            self.mode_combo.addItem("Invitaciones", "invitations")
            self.mode_combo.addItem(
                "Tarjetas de presentación", "business_cards"
            )
            self.mode_combo.addItem("Agradecimientos", "thank_you")
            self.mode_combo.addItem("Cupones", "coupons")
            self.mode_combo.addItem("Tarjetas de fidelización", "loyalty")
            self.mode_combo.addItem("Marcapáginas", "bookmarks")
            self.mode_combo.addItem("Etiquetas QR / precio", "price_qr")
            self.mode_combo.addItem("Tags colgantes", "hang_tags")
            self.mode_combo.addItem("Entradas para eventos", "tickets")
            self.mode_combo.addItem("Gift cards", "gift_cards")
            self.mode_combo.addItem("Configuración libre", "custom")
            self.mode_combo.setMinimumWidth(330)
            unit_label = QLabel("<b>Unidad</b>")
            self.unit_combo = QComboBox()
            self.unit_combo.setObjectName("UnitCombo")
            self.unit_combo.addItem("mm", "mm")
            self.unit_combo.addItem("cm", "cm")
            self.unit_combo.setFixedWidth(78)
            mode_layout.addWidget(mode_label)
            mode_layout.addStretch()
            mode_layout.addWidget(self.mode_combo)
            mode_layout.addWidget(unit_label)
            mode_layout.addWidget(self.unit_combo)
            layout.addWidget(mode_box)

            settings_box = QGroupBox("Configura tu producción")
            settings_box.setObjectName("SettingsBox")
            settings = QGridLayout(settings_box)
            settings.setContentsMargins(18, 20, 18, 16)
            settings.setHorizontalSpacing(12)
            settings.setVerticalSpacing(8)

            settings.addWidget(QLabel("Formato de hoja"), 0, 0)
            self.page_combo = QComboBox()
            self.page_combo.addItem("A5 · 148 × 210 mm", (148.0, 210.0))
            self.page_combo.addItem("A4 · 210 × 297 mm", (210.0, 297.0))
            self.page_combo.addItem("A3 · 297 × 420 mm", (297.0, 420.0))
            self.page_combo.addItem(
                "A4 horizontal · 297 × 210 mm", (297.0, 210.0)
            )
            self.page_combo.addItem("Carta · 216 × 279 mm", (215.9, 279.4))
            self.page_combo.addItem("Oficio · 216 × 330 mm", (216.0, 330.0))
            self.page_names = [
                "A5",
                "A4",
                "A3",
                "A4 horizontal",
                "Carta",
                "Oficio",
            ]
            self.page_combo.setCurrentIndex(1)
            settings.addWidget(self.page_combo, 1, 0)

            settings.addWidget(QLabel("Tamaño de pieza"), 0, 1)
            self.piece_combo = QComboBox()
            self.piece_combo.addItem("Cuadrado mini · 30 × 30 mm", (30.0, 30.0))
            self.piece_combo.addItem("Cuadrado pequeño · 40 × 40 mm", (40.0, 40.0))
            self.piece_combo.addItem("Cuadrado medio · 50 × 50 mm", (50.0, 50.0))
            self.piece_combo.addItem("Cuadrado grande · 60 × 60 mm", (60.0, 60.0))
            self.piece_combo.addItem("Cuadrado XL · 80 × 80 mm", (80.0, 80.0))
            self.piece_combo.addItem("Cuadrado XXL · 100 × 100 mm", (100.0, 100.0))
            self.piece_combo.addItem("Etiqueta · 60 × 40 mm", (60.0, 40.0))
            self.piece_combo.addItem("Rectangular · 60 × 90 mm", (60.0, 90.0))
            self.piece_combo.addItem("Invitación · 100 × 150 mm", (100.0, 150.0))
            self.piece_combo.addItem(
                "Tarjeta de presentación · 90 × 50 mm", (90.0, 50.0)
            )
            self.piece_combo.addItem(
                "Taza 11 oz envolvente · 240 × 90 mm",
                (240.0, 90.0, 10.0, 10.0),
            )
            self.piece_combo.addItem(
                "Agradecimiento · 90 × 50 mm", (90.0, 50.0, "thank_you")
            )
            self.piece_combo.addItem(
                "Cupón · 90 × 50 mm", (90.0, 50.0, "coupon")
            )
            self.piece_combo.addItem(
                "Fidelización · 90 × 50 mm", (90.0, 50.0, "loyalty")
            )
            self.piece_combo.addItem(
                "Marcapáginas · 50 × 180 mm", (50.0, 180.0, "bookmark")
            )
            self.piece_combo.addItem(
                "Etiqueta QR / precio · 50 × 30 mm", (50.0, 30.0, "price_qr")
            )
            self.piece_combo.addItem(
                "Tag colgante · 50 × 90 mm", (50.0, 90.0, "hang_tag")
            )
            self.piece_combo.addItem(
                "Entrada · 150 × 50 mm", (150.0, 50.0, "ticket")
            )
            self.piece_combo.addItem(
                "Gift card · 150 × 100 mm", (150.0, 100.0, "gift_card")
            )
            self.piece_combo.addItem("Personalizado", None)
            self.piece_names = [
                "Cuadrado mini",
                "Cuadrado pequeño",
                "Cuadrado medio",
                "Cuadrado grande",
                "Cuadrado XL",
                "Cuadrado XXL",
                "Etiqueta",
                "Rectangular",
                "Invitación",
                "Tarjeta de presentación",
                "Taza 11 oz envolvente",
                "Agradecimiento",
                "Cupón",
                "Fidelización",
                "Marcapáginas",
                "Etiqueta QR / precio",
                "Tag colgante",
                "Entrada",
                "Gift card",
                "Personalizado",
            ]
            self.piece_combo.setCurrentIndex(3)
            settings.addWidget(self.piece_combo, 1, 1)

            settings.addWidget(QLabel("Ancho personalizado"), 0, 2)
            self.custom_width = QDoubleSpinBox()
            self.custom_width.setRange(10.0, 280.0)
            self.custom_width.setValue(60.0)
            self.custom_width.setDecimals(1)
            self.custom_width.setSuffix(" mm")
            settings.addWidget(self.custom_width, 1, 2)

            settings.addWidget(QLabel("Alto personalizado"), 0, 3)
            self.custom_height = QDoubleSpinBox()
            self.custom_height.setRange(10.0, 400.0)
            self.custom_height.setValue(60.0)
            self.custom_height.setDecimals(1)
            self.custom_height.setSuffix(" mm")
            settings.addWidget(self.custom_height, 1, 3)

            self.report_checkbox = QCheckBox("Incluir reporte técnico JSON")
            self.report_checkbox.setChecked(False)
            self.report_checkbox.setToolTip(
                "Opcional: guarda métricas de calidad, hojas y merma."
            )
            settings.addWidget(self.report_checkbox, 2, 0, 1, 4)
            layout.addWidget(settings_box)

            buttons = QHBoxLayout()
            buttons.setSpacing(12)
            self.select_button = QPushButton("Elegir imágenes")
            self.select_button.setObjectName("PrimaryButton")
            self.validate_button = QPushButton("Revisar nuevamente")
            self.validate_button.setObjectName("SecondaryButton")
            self.export_button = QPushButton("Crear PDF listo")
            self.export_button.setObjectName("SuccessButton")
            self.clear_button = QPushButton("Limpiar pedido")
            self.clear_button.setObjectName("SecondaryButton")
            self.validate_button.setEnabled(False)
            self.export_button.setEnabled(False)
            self.clear_button.setEnabled(False)
            buttons.addWidget(self.select_button)
            buttons.addWidget(self.validate_button)
            buttons.addWidget(self.export_button)
            buttons.addWidget(self.clear_button)
            buttons.addStretch()
            layout.addLayout(buttons)

            self.drop_zone = QLabel(
                "Arrastra tus fotos aquí  ·  o usa «Elegir imágenes»"
            )
            self.drop_zone.setObjectName("DropZone")
            self.drop_zone.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.drop_zone.setMinimumHeight(72)
            layout.addWidget(self.drop_zone)

            self.summary = QLabel("Todo listo para comenzar.")
            self.summary.setObjectName("Summary")
            layout.addWidget(self.summary)

            self.table = QTableWidget(0, 6)
            self.table.setHorizontalHeaderLabels(
                ["VISTA", "ARCHIVO", "PÍXELES", "DPI", "RESULTADO", "ACCIÓN"]
            )
            self.table.setObjectName("AssetsTable")
            self.table.setAlternatingRowColors(True)
            self.table.setShowGrid(False)
            self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
            self.table.verticalHeader().setVisible(False)
            self.table.verticalHeader().setDefaultSectionSize(84)
            self.table.horizontalHeader().setStretchLastSection(False)
            self.table.horizontalHeader().setSectionResizeMode(
                4, QHeaderView.ResizeMode.Stretch
            )
            self.table.setColumnWidth(0, 110)
            self.table.setColumnWidth(1, 280)
            self.table.setColumnWidth(2, 130)
            self.table.setColumnWidth(3, 90)
            self.table.setColumnWidth(5, 110)
            layout.addWidget(self.table)

            self.setCentralWidget(root)
            self.setStyleSheet(
                """
                QMainWindow, QWidget#AppRoot {
                    background: #F3F5FB;
                    color: #172033;
                    font-family: "Segoe UI";
                }
                QLabel#Hero {
                    color: white;
                    padding: 20px 26px;
                    border-radius: 18px;
                    background: qlineargradient(
                        x1:0, y1:0, x2:1, y2:1,
                        stop:0 #635BFF, stop:0.55 #7C3AED, stop:1 #EC4899
                    );
                }
                QLabel#DropZone {
                    color: #5B3FD6;
                    font-size: 14px;
                    font-weight: 600;
                    background: #FBF9FF;
                    border: 2px dashed #A78BFA;
                    border-radius: 14px;
                    padding: 12px;
                }
                QLabel#Summary {
                    color: #334155;
                    font-size: 14px;
                    font-weight: 600;
                    background: white;
                    border-left: 5px solid #06B6D4;
                    border-radius: 9px;
                    padding: 12px 16px;
                }
                QGroupBox#SettingsBox {
                    color: #334155;
                    background: white;
                    border: 1px solid #E6E8F0;
                    border-radius: 14px;
                    margin-top: 8px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QGroupBox#ModeBox {
                    color: #334155;
                    background: #FDFBFF;
                    border: 2px solid #C4B5FD;
                    border-radius: 14px;
                    margin-top: 8px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QGroupBox#ModeBox::title {
                    color: #7C3AED;
                    subcontrol-origin: margin;
                    left: 16px;
                    padding: 0 6px;
                }
                QComboBox#ModeCombo {
                    min-height: 44px;
                    color: white;
                    background: #635BFF;
                    border: none;
                    border-radius: 10px;
                    padding: 0 16px;
                    font-size: 14px;
                    font-weight: 700;
                }
                QComboBox#ModeCombo:hover { background: #4F46E5; }
                QComboBox#UnitCombo {
                    min-height: 32px;
                    max-height: 32px;
                    color: #475569;
                    background: #F8FAFC;
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                    padding: 0 8px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QGroupBox#SettingsBox::title {
                    color: #5B3FD6;
                    subcontrol-origin: margin;
                    left: 16px;
                    padding: 0 6px;
                }
                QComboBox, QDoubleSpinBox {
                    min-height: 36px;
                    color: #172033;
                    background: #F8FAFC;
                    border: 1px solid #D8DEE9;
                    border-radius: 8px;
                    padding: 0 10px;
                    font-weight: 600;
                }
                QComboBox:focus, QDoubleSpinBox:focus {
                    border: 2px solid #8B5CF6;
                }
                QCheckBox {
                    color: #64748B;
                    padding-top: 6px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QPushButton {
                    min-height: 38px;
                    padding: 0 18px;
                    border-radius: 10px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton#PrimaryButton {
                    color: white;
                    background: #635BFF;
                    border: none;
                }
                QPushButton#PrimaryButton:hover { background: #4F46E5; }
                QPushButton#SecondaryButton {
                    color: #5B3FD6;
                    background: white;
                    border: 1px solid #C4B5FD;
                }
                QPushButton#SecondaryButton:hover { background: #F5F3FF; }
                QPushButton#SuccessButton {
                    color: white;
                    background: #0FBA81;
                    border: none;
                }
                QPushButton#SuccessButton:hover { background: #059669; }
                QPushButton#DeleteButton {
                    min-height: 30px;
                    color: #B91C1C;
                    background: #FEF2F2;
                    border: 1px solid #FECACA;
                    border-radius: 8px;
                    padding: 0 10px;
                    font-size: 12px;
                    font-weight: 700;
                }
                QPushButton#DeleteButton:hover {
                    color: white;
                    background: #DC2626;
                    border-color: #DC2626;
                }
                QPushButton:disabled {
                    color: #94A3B8;
                    background: #E2E8F0;
                    border: none;
                }
                QTableWidget#AssetsTable {
                    background: white;
                    alternate-background-color: #FAFAFF;
                    border: 1px solid #E6E8F0;
                    border-radius: 14px;
                    padding: 6px;
                }
                QHeaderView::section {
                    color: #64748B;
                    background: #F8FAFC;
                    border: none;
                    border-bottom: 1px solid #E6E8F0;
                    padding: 10px;
                    font-size: 11px;
                    font-weight: 700;
                }
                """
            )
            self.select_button.clicked.connect(self.select_files)
            self.validate_button.clicked.connect(self.validate)
            self.export_button.clicked.connect(self.export)
            self.clear_button.clicked.connect(self.clear_files)
            self.page_combo.currentIndexChanged.connect(self.settings_changed)
            self.piece_combo.currentIndexChanged.connect(self.piece_changed)
            self.custom_width.valueChanged.connect(self.settings_changed)
            self.custom_height.valueChanged.connect(self.settings_changed)
            self.mode_combo.currentIndexChanged.connect(self.mode_changed)
            self.unit_combo.currentIndexChanged.connect(self.unit_changed)
            self.sync_piece_controls()
            self.refresh_unit_labels()
            self.apply_settings()
            self.mode_changed()

        def refresh_unit_labels(self) -> None:
            factor = 0.1 if self.display_unit == "cm" else 1.0
            unit = self.display_unit
            for index, name in enumerate(self.page_names):
                width, height = self.page_combo.itemData(index)
                self.page_combo.setItemText(
                    index,
                    f"{name} · {width * factor:g} × {height * factor:g} {unit}",
                )
            for index, name in enumerate(self.piece_names):
                dimensions = self.piece_combo.itemData(index)
                if dimensions is None:
                    self.piece_combo.setItemText(index, name)
                    continue
                width, height = dimensions[:2]
                self.piece_combo.setItemText(
                    index,
                    f"{name} · {width * factor:g} × {height * factor:g} {unit}",
                )

        def unit_changed(self, *_args) -> None:
            new_unit = self.unit_combo.currentData()
            if new_unit == self.display_unit:
                return
            width_mm = to_millimeters(
                self.custom_width.value(), self.display_unit
            )
            height_mm = to_millimeters(
                self.custom_height.value(), self.display_unit
            )
            self.display_unit = new_unit
            for spinbox, value_mm, maximum_mm in (
                (self.custom_width, width_mm, 280.0),
                (self.custom_height, height_mm, 400.0),
            ):
                spinbox.blockSignals(True)
                spinbox.setDecimals(2 if new_unit == "cm" else 1)
                spinbox.setRange(
                    from_millimeters(10.0, new_unit),
                    from_millimeters(maximum_mm, new_unit),
                )
                spinbox.setValue(from_millimeters(value_mm, new_unit))
                spinbox.setSuffix(f" {new_unit}")
                spinbox.blockSignals(False)
            self.refresh_unit_labels()
            self.settings_changed()

        def mode_changed(self, *_args) -> None:
            mode = self.mode_combo.currentData()
            if mode == "stickers":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((50.0, 50.0))
                )
            elif mode == "labels":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((60.0, 40.0))
                )
            elif mode == "mugs":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((297.0, 210.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((240.0, 90.0, 10.0, 10.0))
                )
            elif mode == "invitations":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((297.0, 210.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((100.0, 150.0))
                )
            elif mode == "business_cards":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((90.0, 50.0))
                )
            elif mode == "thank_you":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((90.0, 50.0, "thank_you"))
                )
            elif mode == "coupons":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((90.0, 50.0, "coupon"))
                )
            elif mode == "loyalty":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((90.0, 50.0, "loyalty"))
                )
            elif mode == "bookmarks":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((50.0, 180.0, "bookmark"))
                )
            elif mode == "price_qr":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((50.0, 30.0, "price_qr"))
                )
            elif mode == "hang_tags":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((50.0, 90.0, "hang_tag"))
                )
            elif mode == "tickets":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((150.0, 50.0, "ticket"))
                )
            elif mode == "gift_cards":
                self.page_combo.setCurrentIndex(
                    self.page_combo.findData((210.0, 297.0))
                )
                self.piece_combo.setCurrentIndex(
                    self.piece_combo.findData((150.0, 100.0, "gift_card"))
                )
            self.settings_changed()

        def sync_piece_controls(self) -> None:
            custom = self.piece_combo.currentData() is None
            self.custom_width.setEnabled(custom)
            self.custom_height.setEnabled(custom)

        def piece_changed(self, *_args) -> None:
            piece_size = self.piece_combo.currentData()
            if piece_size is not None and len(piece_size) == 4:
                horizontal_a4 = self.page_combo.findData((297.0, 210.0))
                if horizontal_a4 >= 0:
                    self.page_combo.setCurrentIndex(horizontal_a4)
            self.settings_changed()

        def apply_settings(self) -> None:
            page_width, page_height = self.page_combo.currentData()
            piece_size = self.piece_combo.currentData()
            margin = float(base_profile["margin_mm"])
            gap = float(base_profile["gap_mm"])
            if piece_size is None:
                item_width = to_millimeters(
                    self.custom_width.value(), self.display_unit
                )
                item_height = to_millimeters(
                    self.custom_height.value(), self.display_unit
                )
            else:
                item_width, item_height = piece_size[:2]
                if len(piece_size) == 4:
                    margin, gap = piece_size[2:]
            self.profile["page_width_mm"] = page_width
            self.profile["page_height_mm"] = page_height
            self.profile["item_width_mm"] = item_width
            self.profile["item_height_mm"] = item_height
            self.profile["margin_mm"] = margin
            self.profile["gap_mm"] = gap
            self.profile["page_label"] = self.page_combo.currentText().split(" · ")[0]
            display_width = from_millimeters(item_width, self.display_unit)
            display_height = from_millimeters(item_height, self.display_unit)
            self.profile["name"] = (
                f"{self.profile['page_label']} · "
                f"{display_width:g} × {display_height:g} {self.display_unit}"
            )

        def settings_changed(self, *_args) -> None:
            self.sync_piece_controls()
            self.apply_settings()
            if self.paths:
                self.validate()
            else:
                self.summary.setText(
                    f"{self.mode_combo.currentText()} · "
                    f"Configuración activa: {self.profile['name']}"
                )

        def select_files(self) -> None:
            selected, _ = QFileDialog.getOpenFileNames(
                self,
                "Seleccionar imágenes",
                "",
                "Imágenes (*.jpg *.jpeg *.png *.webp *.tif *.tiff *.heic);;"
                "Todos los archivos (*)",
            )
            if not selected:
                return
            self.load_paths([Path(item) for item in selected])

        def load_paths(self, paths: list[Path]) -> None:
            requested_count = len(
                {path.resolve() for path in [*self.paths, *paths]}
            )
            unique_paths = merge_paths(self.paths, paths)
            if requested_count > 30:
                QMessageBox.warning(
                    self,
                    "Límite del MVP",
                    "El pedido conserva las primeras 30 imágenes.",
                )
            self.paths = unique_paths
            self.assets = []
            self.validate_button.setEnabled(True)
            self.export_button.setEnabled(False)
            self.clear_button.setEnabled(True)
            self.drop_zone.setText(
                f"{len(self.paths)} imagen(es) recibida(s) · Puedes arrastrar otra selección"
            )
            self.summary.setText("Analizando calidad y preparación de impresión…")
            self.table.setRowCount(0)
            QApplication.processEvents()
            self.validate()

        def clear_files(self) -> None:
            self.paths = []
            self.assets = []
            self.table.setRowCount(0)
            self.validate_button.setEnabled(False)
            self.export_button.setEnabled(False)
            self.clear_button.setEnabled(False)
            self.drop_zone.setText(
                "Arrastra tus fotos aquí  ·  o usa «Elegir imágenes»"
            )
            self.summary.setText(
                f"Pedido vacío · Configuración activa: {self.profile['name']}"
            )

        def validate(self) -> None:
            self.apply_settings()
            self.assets = validate_files(self.paths, self.profile)
            self.table.setRowCount(len(self.assets))
            for row, asset in enumerate(self.assets):
                preview = QLabel()
                preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
                pixmap = QPixmap(str(asset.path))
                if not pixmap.isNull():
                    preview.setPixmap(
                        pixmap.scaled(
                            96,
                            72,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                self.table.setCellWidget(row, 0, preview)
                self.table.setItem(row, 1, QTableWidgetItem(asset.path.name))
                self.table.setItem(
                    row, 2, QTableWidgetItem(f"{asset.width} × {asset.height}")
                )
                self.table.setItem(
                    row, 3, QTableWidgetItem(f"{asset.effective_dpi:.0f}")
                )
                warnings = [
                    issue for issue in asset.issues if issue.severity == "warning"
                ]
                if not asset.is_valid:
                    status = "; ".join(
                        issue.message
                        for issue in asset.issues
                        if issue.severity == "error"
                    )
                    status_color = QColor("#DC2626")
                elif warnings:
                    status = "ACEPTABLE · " + "; ".join(
                        issue.message for issue in warnings
                    )
                    status_color = QColor("#D97706")
                else:
                    status = "LISTA PARA PRODUCIR"
                    status_color = QColor("#059669")
                status_item = QTableWidgetItem(status)
                status_item.setForeground(status_color)
                self.table.setItem(row, 4, status_item)
                delete_button = QPushButton("Eliminar")
                delete_button.setObjectName("DeleteButton")
                delete_button.setToolTip(
                    "Quita la imagen del pedido; no borra el archivo original."
                )
                delete_button.clicked.connect(
                    lambda _checked=False, path=asset.path: self.remove_file(path)
                )
                self.table.setCellWidget(row, 5, delete_button)

            valid_count = sum(asset.is_valid for asset in self.assets)
            invalid_count = len(self.assets) - valid_count
            self.summary.setText(
                f"{valid_count} lista(s) para producir  ·  "
                f"{invalid_count} requiere(n) atención  ·  "
                f"{self.mode_combo.currentText()}  ·  "
                f"Perfil: {self.profile['name']}  ·  "
                f"Margen: "
                f"{from_millimeters(self.profile['margin_mm'], self.display_unit):g} "
                f"{self.display_unit}"
            )
            self.export_button.setEnabled(valid_count > 0)

        def remove_file(self, path: Path) -> None:
            self.paths = remove_path(self.paths, path)
            if self.paths:
                self.validate()
            else:
                self.clear_files()

        def dragEnterEvent(self, event) -> None:
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                self.drop_zone.setText("Suelta las imágenes para analizarlas")

        def dragLeaveEvent(self, event) -> None:
            self.drop_zone.setText(
                "Arrastra tus fotos aquí  ·  o usa «Elegir imágenes»"
            )
            event.accept()

        def dropEvent(self, event) -> None:
            paths = [
                Path(url.toLocalFile())
                for url in event.mimeData().urls()
                if url.isLocalFile()
            ]
            if paths:
                self.load_paths(paths)
                event.acceptProposedAction()

        def export(self) -> None:
            output = QFileDialog.getExistingDirectory(self, "Carpeta de exportación")
            if not output:
                return
            valid_assets = [asset for asset in self.assets if asset.is_valid]
            try:
                result = build_layout(valid_assets, self.profile)
                pdf_path, report_path = export_job(
                    self.assets,
                    result,
                    self.profile,
                    Path(output),
                    include_report=self.report_checkbox.isChecked(),
                )
            except ValueError as error:
                QMessageBox.warning(self, "Configuración inválida", str(error))
                return
            message = f"PDF: {pdf_path}\n"
            if report_path:
                message += f"Reporte: {report_path}\n"
            message += (
                f"Hojas: {result.page_count}\n"
                f"Aprovechamiento: {result.utilization_percent:.1f}%"
            )
            QMessageBox.information(self, "Exportación completa", message)

    application = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    if screenshot_path:
        window.resize(1040, 1000)
        samples = (
            Path(__file__).resolve().parent / "examples" / "sample_images"
        )
        window.load_paths(
            [
                samples / "producto_demo_1.jpg",
                samples / "producto_demo_2.jpg",
                samples / "producto_demo_3.jpg",
            ]
        )
        application.processEvents()
        destination = Path(screenshot_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not window.grab().save(str(destination)):
            print(f"No se pudo guardar la captura: {destination}", file=sys.stderr)
            return 4
        window.close()
        return 0
    return application.exec()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Valida imágenes y genera hojas A4 listas para imprimir."
    )
    parser.add_argument("files", nargs="*", help="Imágenes JPG o PNG")
    parser.add_argument(
        "--output", "-o", default="exports", help="Carpeta de exportación"
    )
    parser.add_argument(
        "--profile",
        default=str(DEFAULT_PROFILE_PATH),
        help="Ruta al perfil JSON",
    )
    parser.add_argument(
        "--gui", action="store_true", help="Abrir la interfaz de escritorio"
    )
    parser.add_argument(
        "--screenshot",
        help="Guardar una captura neutral de la interfaz y cerrar",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.gui or args.screenshot or not args.files:
        return run_gui(args.profile, args.screenshot)
    return run_cli(args.files, args.output, args.profile)


if __name__ == "__main__":
    raise SystemExit(main())
