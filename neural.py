"""Checkpoint-gated NAFNet with bounded-memory overlapping tile inference."""
from __future__ import annotations
import os
import re
import numpy as np
from models import PROFILES, checked_model
_CACHE = {}


def load_network(model_id, device):
    import torch
    match = re.match(r"(\d+)\.(\d+)", torch.__version__)
    if not match or tuple(map(int, match.groups())) < (2, 6):
        raise RuntimeError("PyTorch باید نسخه ۲٫۶ یا جدیدتر باشد؛ آخرین نسخه امنیتی توصیه می‌شود.")
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA در دسترس نیست؛ دستگاه CPU را انتخاب کنید.")
    weight, spec = checked_model(model_id, verify=False)
    key = (model_id, spec["sha256"], device)
    if key in _CACHE:
        return torch, _CACHE[key]
    from nafnet import NAFNet
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    network = NAFNet(**PROFILES[model_id])
    import hashlib
    from torch._subclasses.fake_tensor import FakeTensorMode

    def unwrap(state):
        if isinstance(state, dict) and "params_ema" in state:
            return state["params_ema"]
        if isinstance(state, dict) and "params" in state:
            return state["params"]
        return state

    def check_hash(handle):
        handle.seek(0)
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if digest != spec["sha256"]:
            raise ValueError("SHA-256 mismatch")
        handle.seek(0)

    # Same open descriptor, preflight fake tensors before allocating checkpoint
    # storages; post-load hash rejects changes during the read. This mitigates,
    # but does not sandbox, a locally supplied PyTorch checkpoint.
    with weight.open("rb") as handle:
        check_hash(handle)
        with FakeTensorMode():
            meta = unwrap(torch.load(handle, map_location="cpu", weights_only=True))
        expected = network.state_dict()
        if not isinstance(meta, dict) or set(meta) != set(expected):
            raise RuntimeError("کلیدهای وزن با معماری مدل انتخابی یکسان نیست.")
        for name, value in meta.items():
            if (not isinstance(value, torch.Tensor) or value.shape != expected[name].shape
                    or value.dtype != expected[name].dtype):
                raise RuntimeError("شکل یا نوع پارامتر مدل معتبر نیست: " + name)
        check_hash(handle)
        state = unwrap(torch.load(handle, map_location="cpu", weights_only=True))
        check_hash(handle)
    if any(not isinstance(v, torch.Tensor) or not torch.isfinite(v).all().item()
           for v in state.values()):
        raise RuntimeError("checkpoint شامل داده نامعتبر یا غیرعددی است.")
    network.load_state_dict(state, strict=True)
    network.eval().requires_grad_(False)
    network.to(device)
    _CACHE.clear()
    _CACHE[key] = network
    return torch, network


def tiled_inference(rgb, tile, predict, progress=lambda *_: None):
    """Raised-cosine overlap blending, tested independently of PyTorch."""
    if type(tile) is not int or tile not in (128, 256, 384) or rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 1:
        raise ValueError("Invalid tile size or RGB image")
    h, w = rgb.shape[:2]
    overlap = 32
    step = tile - overlap * 2
    ys = list(range(0, max(1, h - tile + 1), step))
    xs = list(range(0, max(1, w - tile + 1), step))
    if ys[-1] != max(0, h - tile):
        ys.append(max(0, h - tile))
    if xs[-1] != max(0, w - tile):
        xs.append(max(0, w - tile))
    ramp = np.sin(np.linspace(0.05, np.pi - 0.05, tile, dtype=np.float32)) ** 2
    blend = np.outer(ramp, ramp)[:, :, None]
    accum = np.zeros((h, w, 3), np.float32)
    counts = np.zeros((h, w, 1), np.float32)
    total = len(ys) * len(xs)
    for index, (y, x) in enumerate((y, x) for y in ys for x in xs):
        patch = rgb[y:y + tile, x:x + tile]
        ph, pw = patch.shape[:2]
        patch = np.pad(patch, ((0, tile - ph), (0, tile - pw), (0, 0)), mode="edge")
        predicted = np.asarray(predict(patch))
        if predicted.shape != (tile, tile, 3) or not np.isfinite(predicted).all():
            raise RuntimeError("خروجی شبکه معتبر نیست.")
        weight = blend[:ph, :pw]
        accum[y:y + ph, x:x + pw] += predicted[:ph, :pw] * weight
        counts[y:y + ph, x:x + pw] += weight
        progress(12 + int(73 * (index + 1) / total), f"NAFNet: {index + 1}/{total}")
    return np.clip(accum / np.maximum(counts, 1e-8), 0, 255).round().astype(np.uint8)


def restore_nafnet(rgb, settings, progress):
    progress(5, "بررسی هش، بارگذاری وزن واقعی و بررسی معماری NAFNet")
    torch, network = load_network(settings.algorithm, settings.device)

    def predict(patch):
        a = np.ascontiguousarray(patch.transpose(2, 0, 1)).astype(np.float32) / 255
        x = torch.from_numpy(a).unsqueeze(0).to(settings.device)
        with torch.inference_mode():
            out = network(x)
            if not torch.isfinite(out).all().item():
                raise RuntimeError("شبکه خروجی NaN یا Infinity تولید کرد.")
            out = out.clamp_(0, 1)
        return out[0].permute(1, 2, 0).float().cpu().numpy() * 255

    try:
        return tiled_inference(rgb, settings.tile, predict, progress)
    except torch.OutOfMemoryError as exc:
        if settings.device == "cuda":
            torch.cuda.empty_cache()
        raise RuntimeError("حافظه کافی نیست؛ اندازه قطعه را ۱۲۸ یا دستگاه را CPU انتخاب کنید.") from exc
