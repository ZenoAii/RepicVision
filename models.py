"""Fixed local model allowlist; no model-provided executable code."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from engine import data_dir

PROFILES = {
    "nafnet-sidd": dict(width=64, enc=[2, 2, 4, 8], middle=12, dec=[2, 2, 2, 2]),
    "nafnet-gopro": dict(width=32, enc=[1, 1, 1, 28], middle=1, dec=[1, 1, 1, 1]),
}
MAX_WEIGHT_BYTES = 512 * 1024 * 1024


def model_dir():
    return data_dir() / "models"


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_model(model_id, verify=True):
    if model_id not in PROFILES:
        raise ValueError("مدل ناشناخته است.")
    folder = model_dir()
    manifest = folder / f"{model_id}.json"
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "bundled-models"
    if not manifest.exists() and (bundled / f"{model_id}.json").is_file():
        folder = bundled
        manifest = folder / f"{model_id}.json"
    if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 4096:
        raise RuntimeError("بسته مدل نصب نیست یا manifest معتبر نیست.")
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or set(spec) != {"id", "sha256", "file"} or spec["id"] != model_id:
        raise ValueError("ساختار manifest مدل معتبر نیست.")
    if (not isinstance(spec["sha256"], str) or len(spec["sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in spec["sha256"])):
        raise ValueError("هش مدل معتبر نیست.")
    filename = f"{model_id}-{spec['sha256']}.pth"
    if spec["file"] != filename:
        raise ValueError("مسیر وزن مدل معتبر نیست.")
    weight = folder / filename
    if weight.is_symlink() or not weight.is_file() or not 0 < weight.stat().st_size <= MAX_WEIGHT_BYTES:
        raise ValueError("وزن مدل پیدا نشد یا حجم آن معتبر نیست.")
    if verify and sha256_file(weight) != spec["sha256"]:
        raise ValueError("وزن مدل تغییر کرده است؛ بررسی SHA-256 ناموفق بود.")
    return weight, spec


def model_status(model_id):
    if importlib.util.find_spec("torch") is None:
        return False, "PyTorch نصب نیست"
    try:
        checked_model(model_id, verify=False)
        return True, "فایل موجود؛ هش و معماری هنگام اجرا بررسی می‌شود"
    except (ValueError, RuntimeError, OSError) as e:
        return False, str(e)
