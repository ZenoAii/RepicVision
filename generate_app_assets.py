"""Prepare the checked-in logo and animation for PyInstaller and Inno Setup."""
from __future__ import annotations
import shutil
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
LOGO = ROOT / "Repic-logo.png"
GIF = ROOT / "Repic-vision .gif"


def main():
    if not LOGO.is_file():
        raise FileNotFoundError(f"Required application logo is missing: {LOGO.name}")
    if not GIF.is_file():
        raise FileNotFoundError(f"Required startup animation is missing: {GIF.name}")
    if GIF.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Startup GIF exceeds 20 MiB.")
    ASSETS.mkdir(exist_ok=True)
    with Image.open(LOGO) as source:
        source.seek(0)
        image = source.convert("RGBA")
        if image.width < 16 or image.height < 16 or image.width > 8192 or image.height > 8192:
            raise ValueError("Logo dimensions are outside supported bounds (16..8192 px).")
        # Center the original artwork on a transparent square; do not stretch it.
        side = max(image.size)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        canvas.alpha_composite(image, ((side - image.width) // 2, (side - image.height) // 2))
        square = canvas.resize((256, 256), Image.Resampling.LANCZOS)
        icon_path = ASSETS / "RepicVision.ico"
        square.save(icon_path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32),
                                                      (48, 48), (64, 64), (128, 128), (256, 256)])
    # Validate animation but preserve all original frames and timing.
    with Image.open(GIF) as animation:
        if animation.format != "GIF" or animation.width < 1 or animation.height < 1:
            raise ValueError("Startup animation is not a valid GIF.")
        if getattr(animation, "n_frames", 1) < 2:
            raise ValueError("Startup GIF must contain at least two frames.")
        if animation.width > 4096 or animation.height > 4096:
            raise ValueError("Startup GIF dimensions are too large.")
        animation.verify()
    shutil.copyfile(GIF, ASSETS / "splash.gif")
    print(f"Prepared {icon_path.relative_to(ROOT)} and assets/splash.gif")


if __name__ == "__main__":
    main()
