from __future__ import annotations

import os
from pathlib import Path

from scraper.pipeline.config import ROOT_DIR


def load_dotenv(path: Path | None = None) -> None:
    """Load simple KEY=VALUE lines from .env into os.environ if not already set."""
    env_path = path or (ROOT_DIR / ".env")
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val
