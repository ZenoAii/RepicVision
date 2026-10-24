"""Register a locally acquired official checkpoint. No downloads."""
from __future__ import annotations
import argparse
import os
import tempfile
from pathlib import Path
from engine import atomic_json
from models import MAX_WEIGHT_BYTES, PROFILES, model_dir, sha256_file


def install(model_id, source, expected_sha256):
    source = Path(source)
    if model_id not in PROFILES:
        raise ValueError("Unknown model profile")
    if (len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256)):
        raise ValueError("Provide a lowercase SHA-256 from a trusted acquisition record")
    if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= MAX_WEIGHT_BYTES:
        raise ValueError("Checkpoint must be a regular file, at most 512 MiB")
    folder = model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".install-", dir=folder)
    try:
        with source.open("rb") as src, os.fdopen(fd, "wb") as dst:
            total = 0
            while block := src.read(1024 * 1024):
                total += len(block)
                if total > MAX_WEIGHT_BYTES:
                    raise ValueError("Checkpoint exceeds file size limit")
                dst.write(block)
        if sha256_file(tmp) != expected_sha256:
            raise ValueError("SHA-256 mismatch")
        name = f"{model_id}-{expected_sha256}.pth"
        final = folder / name
        os.replace(tmp, final)
        atomic_json(folder / f"{model_id}.json",
                    {"id": model_id, "file": name, "sha256": expected_sha256})
        return final
    finally:
        Path(tmp).unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True, choices=PROFILES)
    parser.add_argument("--file", required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(install(args.id, args.file, args.sha256.lower()))
