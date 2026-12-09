"""Atomic file write: readers see the old file or the new file, never half a file."""
import os
import tempfile
from pathlib import Path


def atomic_write(path, data: bytes) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # temp file in the SAME folder, so os.replace is a rename on one filesystem (atomic)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())  # bytes are on disk before the rename
        os.replace(tmp, path)  # the atomic switch
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)  # never leave half-written junk behind
        raise
    return path
