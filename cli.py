"""Headless offline restoration, useful before installing the Windows GUI."""
import argparse
from pathlib import Path
from engine import Settings, restore_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="new PNG filename")
    parser.add_argument("--algorithm", choices=["nlm", "wiener", "rl", "nafnet-sidd", "nafnet-gopro"], default="nlm")
    parser.add_argument("--strength", type=int, default=8)
    parser.add_argument("--radius", type=float, default=1.2)
    parser.add_argument("--balance", type=float, default=0.01)
    parser.add_argument("--iterations", type=int, default=12)
    parser.add_argument("--scale", type=int, choices=[1, 2, 3, 4], default=1)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--tile", type=int, choices=[128, 256, 384], default=256)
    args = parser.parse_args()
    options = vars(args).copy()
    source, target = options.pop("input"), options.pop("output")
    report = restore_file(source, target, Settings(**options), lambda p, m: print(f"{p}% {m}"))
    print(report["warning"])


if __name__ == "__main__":
    main()
