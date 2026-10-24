"""Reproducible synthetic regression, NOT a real-photo or trained-model benchmark."""
from pathlib import Path
import json
import math
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from engine import Settings, restore_array, psf_kernel
from tests.test_core import scene, mse


def main():
    output = Path("validation")
    output.mkdir(exist_ok=True)
    clean = scene(192)
    noisy = np.clip(clean.astype(float) + np.random.default_rng(19).normal(
        0, 18, clean.shape), 0, 255).astype(np.uint8)
    blur_settings = Settings(algorithm="wiener", radius=1.5, balance=0.003, strength=1)
    blur = cv2.filter2D(clean, -1, psf_kernel(blur_settings), borderType=cv2.BORDER_REFLECT)
    rows = []
    pairs = [
        ("nlm", noisy, Settings(strength=9)),
        ("wiener", blur, blur_settings),
        ("richardson_lucy", blur, Settings(algorithm="rl", radius=1.5, iterations=12, strength=1)),
    ]
    Image.fromarray(clean).save(output / "reference.png")
    for name, source, settings in pairs:
        start = time.monotonic()
        out = restore_array(source, settings)
        elapsed = time.monotonic() - start
        # Consistent interior crop excludes deconvolution boundary effects.
        ref = clean[20:-20, 20:-20]
        before = mse(source[20:-20, 20:-20], ref)
        after = mse(out[20:-20, 20:-20], ref)
        rows.append(dict(method=name, mse_input=before, mse_output=after,
                         psnr_input_db=10 * math.log10(255 ** 2 / before),
                         psnr_output_db=10 * math.log10(255 ** 2 / after),
                         seconds=elapsed, improved=after < before))
        Image.fromarray(source).save(output / f"{name}_input.png")
        Image.fromarray(out).save(output / f"{name}_output.png")
    result = {"scope": "192x192 synthetic, fixed seed19, 20px border excluded",
              "not_tested": "real photographs, pretrained NAFNet, Windows UI, Windows installer",
              "results": rows}
    (output / "benchmark.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    sheet = Image.new("RGB", (1032, 860), "#f4f0f6")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 18)
        small = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = small = ImageFont.load_default()
    draw.text((24, 15), "Repic Vision: synthetic regression, NOT real-photo validation", fill="#574571", font=font)
    draw.text((24, 44), "Same reference, fixed seed; Gaussian PSF known. No AI weights used.", fill="#675772", font=small)
    for j, (name, _, _) in enumerate(pairs):
        row = rows[j]
        top = 82 + j * 250
        draw.text((24, top), f"{name}: PSNR {row['psnr_input_db']:.2f} -> {row['psnr_output_db']:.2f} dB",
                  fill="#302438", font=font)
        for col, (file, title) in enumerate([
                ("reference.png", "Reference"),
                (f"{name}_input.png", "Degraded input"),
                (f"{name}_output.png", "Restored output")]):
            x = 24 + col * 338
            draw.text((x, top + 30), title, fill="#675772", font=small)
            with Image.open(output / file) as im:
                # Center 150x90 crop, enlarged 2x without changing aspect ratio.
                crop = im.crop((21, 51, 171, 141)).resize((300, 180), Image.Resampling.NEAREST)
                sheet.paste(crop, (x, top + 55))
    sheet.save(output / "comparison.png")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
