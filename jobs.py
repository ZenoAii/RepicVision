"""Isolated worker. Native-code hangs can be stopped without killing the UI."""
from __future__ import annotations
import os
from pathlib import Path
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_key] = "4"


def batch_main(connection, files, out_dir, options):
    import uuid
    import cv2
    from engine import Settings, restore_file
    from transactions import RunLock
    cv2.setNumThreads(2)
    settings = Settings(**options)
    guard = None
    try:
        settings.validate()
        root = Path(out_dir)
        root.mkdir(parents=True, exist_ok=True)
        guard = RunLock(root).acquire()
        staging = root / ".staging"
        staging.mkdir(parents=True, exist_ok=True)
        for index, name in enumerate(files):
            source = Path(name)
            unique = f"{index + 1:04d}_{uuid.uuid4().hex[:12]}"
            stage = staging / unique
            stage.mkdir()
            committed = root / unique
            target = stage / "restored.png"
            connection.send({"event": "begin", "index": index, "source": name})
            try:
                def progress(value, message):
                    connection.send({"event": "progress", "value": value, "message": message})
                report = restore_file(source, target, settings, progress)
                # Directory rename publishes PNG and JSON as one completed unit.
                os.replace(stage, committed)
                connection.send({"event": "result", "source": name,
                                 "output": str(committed / "restored.png"), "report": report})
            except Exception as exc:
                connection.send({"event": "error", "source": name, "message": str(exc)[:800]})
            finally:
                if stage.exists():
                    import shutil
                    shutil.rmtree(stage, ignore_errors=True)
        connection.send({"event": "complete"})
    except BaseException as exc:
        try:
            connection.send({"event": "fatal", "message": str(exc)[:800]})
        except (OSError, EOFError):
            pass
    finally:
        connection.close()
        if guard is not None:
            guard.release()


def clean_staging(output):
    """Call only after the worker is dead; never remove committed results."""
    import shutil
    path = Path(output) / ".staging"
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
