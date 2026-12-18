from __future__ import annotations

from pathlib import Path

from scraper.models import JobRecord
from scraper.pipeline.config import JOBS_DIR, update_sources_status_file

__all__ = ["JobRecord", "JOBS_DIR", "update_sources_status_file"]
