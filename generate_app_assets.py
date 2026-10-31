"""Build a Windows icon and splash PNG from the checked-in brand logo."""
from __future__ import annotations
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
LOGO = ROOT / "Repic-logo.png"


def main():
    if not LOGO.is_file():
        raise FileNotFoundError(f"Required application logo is missing: {LOGO.name}")
    ASSETS.mkdir(exist_ok=True)
    with Image.open(LOGO) as source:
        source.seek(0)
        image = source.convert("RGBA")
        if image.width < 16 or image.height < 16 or image.width > 8192 or image.height > 8192:
            raise ValueError("Logo dimensions are outside supported bounds (16..8192 px).")
        # Create a canonical, correctly named PNG regardless of the source file's
        # reported MIME/encoder. Keep transparency and use it for the splash.
        splash_image = image.copy()
        splash_image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        splash_path = ASSETS / "Repic-logo.png"
        splash_image.save(splash_path, format="PNG", optimize=True)
        # Leave breathing room so the mark remains recognizable in the tiny
        # 16px Explorer/taskbar icon, without distorting the original artwork.
        side = max(image.size)
        pad = max(1, round(side * 0.12))
        canvas_side = side + 2 * pad
        canvas = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
        canvas.alpha_composite(image, ((canvas_side - image.width) // 2,
                                       (canvas_side - image.height) // 2))
        square = canvas.resize((256, 256), Image.Resampling.LANCZOS)
        icon_path = ASSETS / "RepicVision.ico"
        square.save(icon_path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32),
                                                      (48, 48), (64, 64), (128, 128), (256, 256)])
        with Image.open(icon_path) as built_icon:
            sizes = set(built_icon.ico.sizes())
            required = {(16, 16), (32, 32), (48, 48), (256, 256)}
            if not required.issubset(sizes):
                raise RuntimeError(f"Generated ICO is missing sizes: {sorted(required - sizes)}")
    # Do not read, copy, bundle, or require the abandoned GIF.
    (ASSETS / "splash.gif").unlink(missing_ok=True)
    print(f"Prepared {splash_path.relative_to(ROOT)} and {icon_path.relative_to(ROOT)}; GIF unused.")


if __name__ == "__main__":
    main()
