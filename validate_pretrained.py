"""Release-machine smoke test of both REAL local checkpoints, not a quality benchmark."""
import argparse
from pathlib import Path
import numpy as np
import models
from engine import Settings
from neural import restore_nafnet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory.resolve(strict=True)
    models.model_dir = lambda: directory
    rng = np.random.default_rng(7)
    sample = rng.integers(40, 200, (48, 48, 3), dtype=np.uint8)
    for key in models.PROFILES:
        models.checked_model(key)
        out = restore_nafnet(sample, Settings(algorithm=key, tile=128), lambda *_: None)
        if out.shape != sample.shape or out.dtype != np.uint8 or np.array_equal(out, sample):
            raise RuntimeError(f"{key}: invalid or unchanged smoke-test output")
        print(f"{key}: actual checkpoint loaded and inferred on CPU")


if __name__ == "__main__":
    main()
