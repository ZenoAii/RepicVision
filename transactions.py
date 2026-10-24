"""Cross-platform run lock and conservative abandoned-staging recovery."""
from pathlib import Path
import os
import shutil


class RunLock:
    def __init__(self, folder):
        self.path = Path(folder) / ".run.lock"
        self.handle = None

    def acquire(self):
        if self.path.is_symlink():
            raise OSError("Refusing symlink run lock")
        self.handle = self.path.open("a+b")
        try:
            self.handle.seek(0, 2)
            if self.handle.tell() == 0:
                self.handle.write(b"0")
                self.handle.flush()
            self.handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return self
        except BaseException:
            self.handle.close()
            self.handle = None
            raise

    def release(self):
        if self.handle is not None:
            # OS closing the descriptor releases the lock even on process death.
            self.handle.close()
            self.handle = None


def recover_abandoned(output_root, limit=200):
    """Never removes completed results; skips any run with a live worker lock."""
    root = Path(output_root)
    if not root.is_dir() or root.is_symlink():
        return 0
    cleaned = 0
    candidates = 0
    with os.scandir(root) as entries:
        for entry in entries:
            if not entry.is_dir(follow_symlinks=False):
                continue
            run = Path(entry.path)
            stage = run / ".staging"
            # Only recover directories carrying our own run marker.
            if not (run / ".run.lock").is_file() or not stage.is_dir() or stage.is_symlink():
                continue
            if candidates >= limit:
                break
            candidates += 1
            lock = RunLock(run)
            try:
                lock.acquire()
                shutil.rmtree(stage)
                cleaned += 1
            except OSError:
                pass  # Active run, disk permissions or transient filesystem failure.
            finally:
                lock.release()
    return cleaned
