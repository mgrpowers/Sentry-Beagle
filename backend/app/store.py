import os
from pathlib import Path
from uuid import uuid4

from app.config import settings


def case_dir(case_id: str) -> Path:
    d = Path(settings.data_dir) / "cases" / case_id
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def save_upload(case_id: str, filename: str, content: bytes) -> Path:
    """Write upload to disk with restrictive permissions."""
    cdir = case_dir(case_id)
    safe = filename.replace("/", "_").replace("\\", "_")
    dest = cdir / f"{uuid4().hex}_{safe}"
    dest.write_bytes(content)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    return dest
