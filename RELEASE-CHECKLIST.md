# Release gates: not yet completed

This source preview is NOT a production-certified Windows release.

## Current evidence

- Core and synthetic regression run on Linux; exact results are in validation/.
- No PySide6, PyTorch, Windows, Wine, or Inno Setup in the authoring environment.
- No pretrained checkpoint, real-photo dataset, signed installer, or load/performance certification.
- No claim that every requested research model is integrated.

## Required before release to thousands of users

- [ ] Run build workflow on Windows 10/11 x64 with Python 3.11.
- [ ] Review/install current patched dependencies and archive exact versions + wheel hashes.
- [ ] Pin CI action revisions and review supply-chain provenance before release.
- [ ] Run dependency audit and triage every advisory, including bundled Qt/PyTorch/OpenCV components.
- [ ] Verify installation, launch, uninstall under a non-admin account, including Persian/Unicode paths.
- [ ] Verify packaged assets and both real NAFNet checkpoints on a clean machine.
- [ ] Verify the expected architecture and compare tiled output with upstream at fixed settings.
- [ ] Confirm checkpoint provenance, task suitability, licenses, and redistribution permission.
- [ ] Run source + frozen multiprocessing batch tests, cancel, close-window, timeout and OOM tests.
- [ ] Test Windows Defender / SmartScreen; sign EXE and installer with an appropriate code-signing certificate.
- [ ] Run with outbound networking blocked and an empty model cache: no network prompts/downloads.
- [ ] Test CPU-only and NVIDIA CUDA machines, 8/16/32 GiB RAM, low VRAM and no CUDA.
- [ ] Test malformed, truncated, giant-header, multi-frame, grayscale, CMYK, EXIF-rotated and transparent inputs.
- [ ] Test memory and responsiveness on 200-file queues, disk-full and read-only output/model folders.
- [ ] Assess real photos across noise, motion blur, defocus and JPEG artifacts with paired references when available.
- [ ] Set performance targets from actual hardware measurements; report p50/p95 latency and peak RAM/VRAM.
- [ ] Evaluate detail loss, ringing, color changes and face/text identity fidelity; do not use generated detail as evidence.
- [ ] Fix remaining issues, then version and publish with hashes and the exact test report.

## Known constraints

12 MP classical input, 6 MP neural input, 24 MP output, 64 MiB input file,
512 MiB checkpoint, one job process, 200 files/queue, 1 to 30 min per-image deadline.
These are conservative application limits, not OS-enforced resource quotas.
Tiled inference still uses full-image float32 accumulators. Use at least 8 GiB
RAM as an initial test target, not a measured minimum guarantee.
The app deliberately rejects multi-frame images and processes RGB8.

Process isolation is not a security sandbox. A local attacker with user/admin
rights can alter the application or model directory. No complete penetration
test, malware audit, dependency CVE audit or Windows GUI audit was performed here.
