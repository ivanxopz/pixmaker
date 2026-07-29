"""Generate neutral demo assets; no private production material is included."""

from pathlib import Path

from PIL import Image, ImageDraw


OUTPUT = Path(__file__).resolve().parent / "sample_images"
COLORS = ["#0B3D91", "#167D9A", "#E67E22"]


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for index, color in enumerate(COLORS, start=1):
        image = Image.new("RGB", (1200, 1800), color)
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((70, 70, 1130, 1730), outline="white", width=12)
        drawing.text((120, 140), f"PRODUCTO DEMO {index}", fill="white")
        image.save(OUTPUT / f"producto_demo_{index}.jpg", quality=95)
    for index, color in enumerate(COLORS[:2], start=1):
        image = Image.new("RGB", (3000, 1125), color)
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((70, 70, 2930, 1055), outline="white", width=12)
        drawing.text((140, 140), f"TAZA DEMO {index}", fill="white")
        image.save(OUTPUT / f"taza_demo_{index}.jpg", quality=95)
    print(f"Muestras creadas en: {OUTPUT}")


if __name__ == "__main__":
    main()
