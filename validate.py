"""Write exact local core-test evidence; exits nonzero on any failure."""
from __future__ import annotations
import io
import json
import platform
import sys
import unittest
from pathlib import Path
import cv2
import numpy as np
import PIL
import scipy


def main():
    folder = Path("validation")
    folder.mkdir(exist_ok=True)
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    text = stream.getvalue()
    (folder / "test-results.txt").write_text(text, encoding="utf-8")
    record = {
        "tests_total": result.testsRun,
        "passed": result.testsRun - len(result.skipped) - len(result.failures) - len(result.errors),
        "skipped": len(result.skipped), "failures": len(result.failures), "errors": len(result.errors),
        "skipped_reasons": [reason for _, reason in result.skipped],
        "system": platform.platform(), "python": sys.version.split()[0],
        "libraries": {"opencv": cv2.__version__, "numpy": np.__version__,
                      "pillow": PIL.__version__, "scipy": scipy.__version__},
        "not_validated": ["Windows UI", "Windows installer", "pretrained NAFNet inference",
                          "real photographs", "production-scale performance", "dependency security audit"],
    }
    (folder / "test-summary.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(text)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
