"""Offline restoration core. No downloads, HTTP clients or dynamic plugins."""
from __future__ import annotations
import json
import math
import os
import tempfile
import time
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps
from scipy.signal import fftconvolve

VERSION = "0.9.1-preview"
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_INPUT_PIXELS = 12_000_000
MAX_OUTPUT_PIXELS = 24_000_000
MAX_SIDE = 12_000
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
Image.MAX_IMAGE_PIXELS = MAX_INPUT_PIXELS


@dataclass(frozen=True)
class Settings:
    algorithm: str = "nlm"
    scale: int = 1
    strength: int = 8
    psf: str = "gaussian"
    radius: float = 1.2
    motion_length: int = 9
    balance: float = 0.01
    iterations: int = 12
    tile: int = 256
    device: str = "cpu"

    def validate(self):
        if self.algorithm not in {"nlm", "wiener", "rl", "nafnet-sidd", "nafnet-gopro"}:
            raise ValueError("الگوریتم پشتیبانی نمی‌شود.")
        if type(self.scale) is not int or self.scale not in (1, 2, 3, 4):
            raise ValueError("مقیاس باید از ۱ تا ۴ باشد.")
        if type(self.strength) is not int or not 1 <= self.strength <= 30:
            raise ValueError("قدرت کاهش نویز خارج از محدوده است.")
        if self.psf not in ("gaussian", "motion"):
            raise ValueError("نوع تاری معتبر نیست.")
        if not math.isfinite(self.radius) or not 0.3 <= self.radius <= 5:
            raise ValueError("شعاع تاری باید بین ۰٫۳ و ۵ باشد.")
        if type(self.motion_length) is not int or not 3 <= self.motion_length <= 31:
            raise ValueError("طول تاری حرکتی باید بین ۳ و ۳۱ باشد.")
        if not math.isfinite(self.balance) or not 0.0001 <= self.balance <= 0.5:
            raise ValueError("پارامتر Wiener معتبر نیست.")
        if type(self.iterations) is not int or not 1 <= self.iterations <= 40:
            raise ValueError("تعداد تکرار باید بین ۱ و ۴۰ باشد.")
        if type(self.tile) is not int or self.tile not in (128, 256, 384) or self.device not in ("cpu", "cuda"):
            raise ValueError("تنظیم حافظه یا دستگاه معتبر نیست.")


def data_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return base / "RepicVision"


def image_files(folder: Path):
    return sorted(p for p in Path(folder).iterdir()
                  if p.is_file() and not p.is_symlink() and p.suffix.lower() in EXTENSIONS)


def load_image(path: Path, scale: int = 1):
    path = Path(path)
    if type(scale) is not int or scale not in (1, 2, 3, 4):
        raise ValueError("مقیاس نامعتبر است.")
    if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("فایل تصویری پشتیبانی نمی‌شود.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("حجم فایل بیش از ۶۴ مگابایت است.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as opened:
            w, h = opened.size
            if (w < 1 or h < 1 or max(w, h) > MAX_SIDE
                    or w * h > MAX_INPUT_PIXELS
                    or w * h * scale * scale > MAX_OUTPUT_PIXELS):
                raise ValueError("ابعاد تصویر یا خروجی از سقف حافظه عبور می‌کند؛ مقیاس را کم کنید.")
            if getattr(opened, "n_frames", 1) != 1:
                raise ValueError("تصاویر چندفریمی پشتیبانی نمی‌شوند.")
            opened.load()
            fixed = ImageOps.exif_transpose(opened)
            alpha = (fixed.convert("RGBA").getchannel("A").copy()
                     if "A" in fixed.getbands() or "transparency" in fixed.info else None)
            return fixed.convert("RGB").copy(), alpha


def psf_kernel(settings: Settings):
    if settings.psf == "motion":
        n = settings.motion_length | 1
        k = np.zeros((n, n), dtype=np.float32)
        k[n // 2, :] = 1.0 / n
    else:
        n = int(math.ceil(settings.radius * 3)) * 2 + 1
        v = np.arange(n, dtype=np.float32) - n // 2
        g = np.exp(-(v * v) / (2 * settings.radius ** 2))
        k = np.outer(g, g)
        k /= k.sum()
    return k.astype(np.float32)


def denoise(rgb, strength):
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    out = cv2.fastNlMeansDenoisingColored(bgr, None, float(strength), float(strength), 7, 21)
    return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)


def wiener(rgb, kernel, balance):
    """Regularized FFT deconvolution with reflection padding."""
    from scipy.fft import irfft2, rfft2
    x = rgb.astype(np.float32) / 255
    pad = max(kernel.shape) * 2
    x = np.pad(x, ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    h, w = x.shape[:2]
    padded_psf = np.zeros((h, w), dtype=np.float32)
    kh, kw = kernel.shape
    padded_psf[:kh, :kw] = kernel
    padded_psf = np.roll(padded_psf, (-(kh // 2), -(kw // 2)), axis=(0, 1))
    otf = rfft2(padded_psf)
    inverse = np.conj(otf) / (np.abs(otf) ** 2 + balance)
    result = np.empty_like(x)
    for c in range(3):
        result[:, :, c] = irfft2(rfft2(x[:, :, c]) * inverse, s=(h, w))
    return np.clip(result[pad:-pad, pad:-pad] * 255, 0, 255).round().astype(np.uint8)


def richardson_lucy(rgb, kernel, iterations, progress):
    pad = max(kernel.shape) * 2
    source = np.pad(rgb.astype(np.float32) / 255,
                    ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    estimate = np.maximum(source.copy(), 1e-4)
    reverse = kernel[::-1, ::-1]
    for i in range(iterations):
        for c in range(3):
            blurred = fftconvolve(estimate[:, :, c], kernel, mode="same")
            ratio = source[:, :, c] / np.maximum(blurred, 1e-5)
            estimate[:, :, c] *= fftconvolve(ratio, reverse, mode="same")
        np.clip(estimate, 0, 2, out=estimate)
        progress(15 + int(65 * (i + 1) / iterations), f"Richardson-Lucy: {i + 1}/{iterations}")
    return np.clip(estimate[pad:-pad, pad:-pad] * 255, 0, 255).round().astype(np.uint8)


def restore_array(rgb, settings, progress=lambda *_: None):
    settings.validate()
    if settings.algorithm == "nlm":
        progress(20, "کاهش نویز با Non-local Means")
        return denoise(rgb, settings.strength)
    if settings.algorithm in {"wiener", "rl"}:
        progress(10, "کاهش نویز پیش از رفع تاری")
        base = denoise(rgb, max(1, settings.strength // 2))
        k = psf_kernel(settings)
        if settings.algorithm == "wiener":
            progress(35, "رفع تاری با Wiener")
            return wiener(base, k, settings.balance)
        return richardson_lucy(base, k, settings.iterations, progress)
    from neural import restore_nafnet
    return restore_nafnet(rgb, settings, progress)


def atomic_json(path, value):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".repic-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def restore_file(source, target, settings, progress=lambda *_: None):
    """New lossless PNG only; never overwrite input or an existing result."""
    settings.validate()
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve() or target.exists() or target.with_suffix(".json").exists():
        raise ValueError("برای جلوگیری از بازنویسی، مسیر خروجی باید جدید باشد.")
    if target.suffix.lower() != ".png":
        raise ValueError("خروجی باید PNG باشد.")
    started = time.monotonic()
    progress(3, "بررسی ایمن تصویر")
    image, alpha = load_image(source, settings.scale)
    if settings.algorithm.startswith("nafnet") and image.width * image.height > 6_000_000:
        raise ValueError("سقف فعلی مدل عصبی ۶ مگاپیکسل است؛ تصویر را کوچک‌تر کنید.")
    original = np.asarray(image)
    restored = restore_array(original, settings, progress)
    if restored.shape != original.shape or restored.dtype != np.uint8:
        raise RuntimeError("ابعاد یا نوع خروجی موتور معتبر نیست.")
    mad = float(np.abs(restored.astype(np.float32) - original.astype(np.float32)).mean())
    unchanged = np.array_equal(original, restored)
    result = Image.fromarray(restored)
    if settings.scale != 1:
        progress(85, "بزرگ‌نمایی Lanczos؛ این مرحله بازسازی عصبی جزئیات نیست")
        result = result.resize((image.width * settings.scale, image.height * settings.scale),
                               Image.Resampling.LANCZOS)
    if alpha is not None:
        if settings.scale != 1:
            alpha = alpha.resize(result.size, Image.Resampling.LANCZOS)
        result.putalpha(alpha)
    progress(93, "ذخیره خروجی بدون افت کیفیت")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".repic-", suffix=".png", dir=target.parent)
    os.close(fd)
    try:
        result.save(tmp, format="PNG", compress_level=4)
        reserve = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(reserve)
        try:
            os.replace(tmp, target)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    finally:
        Path(tmp).unlink(missing_ok=True)
    report = {
        "version": VERSION, "settings": asdict(settings),
        "input_size": list(image.size), "output_size": list(result.size),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "mean_absolute_pixel_change": round(mad, 4), "unchanged": unchanged,
        "unchanged_definition": "restoration pixels before optional resize",
        "output_resized": settings.scale != 1,
        "warning": ("پیکسل‌ها تغییری نکردند؛ این نتیجه ترمیم موفق تلقی نمی‌شود."
                    if unchanged else "تغییر پیکسل نشانه بهبود کیفیت نیست؛ نتیجه را در بزرگ‌نمایی ۱۰۰٪ بررسی کنید."),
        "resize_method": "none" if settings.scale == 1 else "Lanczos (not neural SR)",
    }
    if settings.algorithm.startswith("nafnet"):
        from models import checked_model
        _, spec = checked_model(settings.algorithm)
        report["model_sha256"] = spec["sha256"]
    try:
        atomic_json(target.with_suffix(".json"), report)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    progress(100, "بدون تغییر" if unchanged else "پردازش تمام شد؛ مقایسه کنید")
    return report
