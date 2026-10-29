from __future__ import annotations
import hashlib
import importlib.util
import json
import multiprocessing as mp
import os
import socket
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np
from PIL import Image
from engine import (Settings, load_image, restore_file, restore_array, psf_kernel,
                    MAX_INPUT_PIXELS, atomic_json)
from install_model import install
from models import checked_model, model_dir, sha256_file
from neural import tiled_inference
from jobs import batch_main, clean_staging
from transactions import RunLock, recover_abandoned


def scene(size=192):
    y, x = np.mgrid[:size, :size]
    base = np.stack([50 + x * 0.5, 55 + y * 0.45, 90 + x * 0.25], axis=-1)
    base[35:105, 30:112] = [190, 100, 60]
    base[115:158, 65:165] = [40, 175, 120]
    cv2.circle(base, (135, 45), 21, (65, 85, 195), -1)
    return np.clip(base, 0, 255).astype(np.uint8)


def mse(a, b):
    return float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "user")})
        self.env.start()
        self.clean = scene()
        self.source = self.root / "ورودی.png"
        Image.fromarray(self.clean).save(self.source)

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_noise_reduction_improves_reference_mse(self):
        noisy = np.clip(self.clean.astype(float) + np.random.default_rng(19).normal(
            0, 18, self.clean.shape), 0, 255).astype(np.uint8)
        out = restore_array(noisy, Settings(strength=9))
        self.assertLess(mse(out, self.clean), mse(noisy, self.clean) * 0.6)
        self.assertFalse(np.array_equal(noisy, out))

    def test_wiener_improves_known_gaussian_blur(self):
        s = Settings(algorithm="wiener", radius=1.5, balance=0.003, strength=1)
        blurred = cv2.filter2D(self.clean, -1, psf_kernel(s), borderType=cv2.BORDER_REFLECT)
        out = restore_array(blurred, s)
        self.assertLess(mse(out[20:-20, 20:-20], self.clean[20:-20, 20:-20]),
                        mse(blurred[20:-20, 20:-20], self.clean[20:-20, 20:-20]))

    def test_rl_improves_known_gaussian_blur(self):
        s = Settings(algorithm="rl", radius=1.5, iterations=12, strength=1)
        blurred = cv2.filter2D(self.clean, -1, psf_kernel(s), borderType=cv2.BORDER_REFLECT)
        out = restore_array(blurred, s)
        self.assertLess(mse(out[20:-20, 20:-20], self.clean[20:-20, 20:-20]),
                        mse(blurred[20:-20, 20:-20], self.clean[20:-20, 20:-20]))

    def test_export_no_network_and_source_untouched(self):
        before = hashlib.sha256(self.source.read_bytes()).digest()
        target = self.root / "out.png"
        with patch.object(socket, "socket", side_effect=AssertionError("network forbidden")):
            report = restore_file(self.source, target, Settings())
        self.assertEqual(before, hashlib.sha256(self.source.read_bytes()).digest())
        self.assertEqual(json.loads(target.with_suffix(".json").read_text(encoding="utf-8"))["settings"]["algorithm"], "nlm")
        self.assertIn("unchanged", report)
        with Image.open(target) as im:
            self.assertEqual(im.size, (192, 192))
            self.assertEqual(im.format, "PNG")

    def test_never_overwrite_input(self):
        with self.assertRaises(ValueError):
            restore_file(self.source, self.source, Settings())

    def test_never_overwrite_output(self):
        target = self.root / "out.png"
        target.write_bytes(b"KEEP")
        with self.assertRaises(ValueError):
            restore_file(self.source, target, Settings())
        self.assertEqual(target.read_bytes(), b"KEEP")

    def test_never_overwrite_sidecar(self):
        target = self.root / "out.png"
        target.with_suffix(".json").write_text("KEEP")
        with self.assertRaises(ValueError):
            restore_file(self.source, target, Settings())
        self.assertEqual(target.with_suffix(".json").read_text(), "KEEP")

    def test_no_change_is_reported(self):
        Image.new("RGB", (40, 40), (0, 0, 0)).save(self.source)
        report = restore_file(self.source, self.root / "black.png", Settings())
        self.assertTrue(report["unchanged"])
        self.assertEqual(report["mean_absolute_pixel_change"], 0)

    def test_resize_is_not_misrepresented_as_restoration(self):
        Image.new("RGB", (40, 40), (0, 0, 0)).save(self.source)
        report = restore_file(self.source, self.root / "black2.png", Settings(scale=2))
        self.assertTrue(report["unchanged"])
        self.assertTrue(report["output_resized"])
        self.assertEqual(report["output_size"], [80, 80])

    def test_staging_cleanup_preserves_committed_results(self):
        root = self.root / "output"
        partial = root / ".staging" / "incomplete"
        partial.mkdir(parents=True)
        (partial / "restored.png").write_bytes(b"partial")
        committed = root / "complete"
        committed.mkdir()
        (committed / "restored.png").write_bytes(b"keep")
        clean_staging(root)
        self.assertFalse((root / ".staging").exists())
        self.assertEqual((committed / "restored.png").read_bytes(), b"keep")

    def test_recovery_skips_locked_run_and_cleans_abandoned_staging(self):
        root = self.root / "output"
        run = root / "run"
        stage = run / ".staging" / "partial"
        stage.mkdir(parents=True)
        (stage / "part.png").write_bytes(b"incomplete")
        committed = run / "complete"
        committed.mkdir()
        (committed / "restored.png").write_bytes(b"keep")
        lock = RunLock(run).acquire()
        try:
            self.assertEqual(recover_abandoned(root), 0)
            self.assertTrue(stage.exists())
        finally:
            lock.release()
        self.assertEqual(recover_abandoned(root), 1)
        self.assertFalse(stage.exists())
        self.assertEqual((committed / "restored.png").read_bytes(), b"keep")

    def test_alpha_preserved_and_resized(self):
        rgba = np.dstack([self.clean, np.arange(192, dtype=np.uint8)[None, :].repeat(192, 0)])
        Image.fromarray(rgba).save(self.source)
        target = self.root / "rgba.png"
        restore_file(self.source, target, Settings(scale=2))
        with Image.open(target) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.size, (384, 384))
            self.assertLess(image.getchannel("A").getextrema()[0], 10)

    def test_exif_orientation_and_metadata_removed(self):
        path = self.root / "rotated.jpg"
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "private metadata"
        Image.new("RGB", (30, 50), "red").save(path, exif=exif)
        im, _ = load_image(path)
        self.assertEqual(im.size, (50, 30))
        target = self.root / "rotation.png"
        restore_file(path, target, Settings())
        with Image.open(target) as out:
            self.assertFalse(out.getexif())

    def test_corrupt_rejected(self):
        self.source.write_bytes(b"not an image")
        with self.assertRaises(Exception):
            load_image(self.source)

    def test_animation_rejected(self):
        path = self.root / "animated.png"
        Image.new("RGB", (10, 10), "red").save(
            path, save_all=True, append_images=[Image.new("RGB", (10, 10), "blue")])
        with self.assertRaises(ValueError):
            load_image(path)

    def test_dimensions_rejected_before_load(self):
        with patch("engine.Image.open") as opened:
            header = opened.return_value.__enter__.return_value
            header.size = (MAX_INPUT_PIXELS, 2)
            with self.assertRaises(ValueError):
                load_image(self.source)
            header.load.assert_not_called()

    def test_output_memory_limit_rejected_before_load(self):
        with patch("engine.Image.open") as opened:
            header = opened.return_value.__enter__.return_value
            header.size = (2000, 2000)
            with self.assertRaises(ValueError):
                load_image(self.source, 4)
            header.load.assert_not_called()

    def test_settings_reject_invalid_values(self):
        cases = [dict(scale=0), dict(scale=True), dict(strength=31), dict(radius=float("nan")),
                 dict(balance=float("inf")), dict(iterations=100), dict(tile=64),
                 dict(device="remote"), dict(algorithm="fake-model"), dict(tile=128.0)]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                replace(Settings(), **case).validate()

    def test_motion_psf_normalized(self):
        k = psf_kernel(Settings(psf="motion", motion_length=10))
        self.assertEqual(k.shape, (11, 11))
        self.assertAlmostEqual(float(k.sum()), 1, places=6)

    def test_tiling_has_no_seams_for_identity(self):
        rng = np.random.default_rng(1)
        for shape in [(1, 1, 3), (85, 177, 3), (400, 511, 3), (256, 256, 3)]:
            rgb = rng.integers(0, 256, shape, dtype=np.uint8)
            out = tiled_inference(rgb, 128, lambda x: x.astype(np.float32))
            np.testing.assert_array_equal(out, rgb)

    def test_nonfinite_neural_output_rejected(self):
        with self.assertRaises(RuntimeError):
            tiled_inference(self.clean, 128, lambda _: np.full((128, 128, 3), np.nan))

    def test_bad_tile_rejected(self):
        with self.assertRaises(ValueError):
            tiled_inference(self.clean, 64, lambda x: x)

    def test_missing_neural_model_fails_not_fallback(self):
        with self.assertRaises((RuntimeError, ImportError, ValueError)):
            restore_file(self.source, self.root / "fake.png", Settings(algorithm="nafnet-sidd"))
        self.assertFalse((self.root / "fake.png").exists())

    def test_local_model_registration_and_tamper_detection(self):
        weight = self.root / "checkpoint.pth"
        weight.write_bytes(b"test-only-not-a-real-checkpoint")
        digest = sha256_file(weight)
        installed = install("nafnet-sidd", weight, digest)
        self.assertEqual(checked_model("nafnet-sidd")[0], installed)
        installed.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            checked_model("nafnet-sidd")

    def test_bad_model_hash_rejected_without_manifest(self):
        weight = self.root / "checkpoint.pth"
        weight.write_bytes(b"test")
        with self.assertRaises(ValueError):
            install("nafnet-sidd", weight, "0" * 64)
        self.assertFalse((model_dir() / "nafnet-sidd.json").exists())

    def test_manifest_path_traversal_rejected(self):
        folder = model_dir()
        folder.mkdir(parents=True)
        atomic_json(folder / "nafnet-sidd.json",
                    {"id": "nafnet-sidd", "file": "../../evil.pth", "sha256": "0" * 64})
        with self.assertRaises(ValueError):
            checked_model("nafnet-sidd")

    def test_symlink_weight_rejected(self):
        if os.name == "nt":
            self.skipTest("Windows symlink creation requires special permissions")
        folder = model_dir()
        folder.mkdir(parents=True)
        digest = sha256_file(self.source)
        name = f"nafnet-sidd-{digest}.pth"
        (folder / name).symlink_to(self.source)
        atomic_json(folder / "nafnet-sidd.json", {"id": "nafnet-sidd", "file": name, "sha256": digest})
        with self.assertRaises(ValueError):
            checked_model("nafnet-sidd")

    def test_batch_continues_after_corruption_and_names_do_not_collide(self):
        a, b = self.root / "a", self.root / "b"
        a.mkdir()
        b.mkdir()
        Image.fromarray(self.clean).save(a / "same.png")
        Image.fromarray(self.clean).save(b / "same.png")
        broken = self.root / "broken.jpg"
        broken.write_bytes(b"broken")
        output = self.root / "output"
        ctx = mp.get_context("spawn")
        parent, child = ctx.Pipe(duplex=False)
        proc = ctx.Process(target=batch_main, args=(
            child, list(map(str, [broken, a / "same.png", b / "same.png"])),
            str(output), {"algorithm": "nlm"}))
        proc.start()
        child.close()
        events = []
        deadline = time.monotonic() + 30
        try:
            while time.monotonic() < deadline:
                if parent.poll(0.1):
                    event = parent.recv()
                    events.append(event)
                    if event["event"] == "complete":
                        break
            proc.join(5)
            self.assertEqual(proc.exitcode, 0)
            self.assertEqual(sum(e["event"] == "error" for e in events), 1)
            results = [e for e in events if e["event"] == "result"]
            self.assertEqual(len(results), 2)
            self.assertNotEqual(results[0]["output"], results[1]["output"])
            self.assertEqual(len(list(output.glob("*/restored.png"))), 2)
            self.assertEqual(len(list(output.glob("*/restored.json"))), 2)
        finally:
            if proc.is_alive():
                proc.terminate()
                proc.join(2)
            proc.close()
            parent.close()

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch not installed")
    def test_nafnet_architecture_shape(self):
        import torch
        from nafnet import NAFNet
        network = NAFNet(width=4, enc=[1, 1], middle=1, dec=[1, 1]).eval()
        with torch.inference_mode():
            out = network(torch.zeros(1, 3, 37, 59))
        self.assertEqual(tuple(out.shape), (1, 3, 37, 59))


if __name__ == "__main__":
    unittest.main()
