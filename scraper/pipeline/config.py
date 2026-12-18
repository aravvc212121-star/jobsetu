from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

from scraper.models import SourceConfig

ROOT_DIR = Path(__file__).resolve().parents[2]
SCRAPER_DIR = ROOT_DIR / "scraper"
SOURCES_YAML_PATH = SCRAPER_DIR / "sources.yaml"

DATA_DIR = ROOT_DIR / "data"
PENDING_DIR = DATA_DIR / "pending"
JOBS_DIR = DATA_DIR / "jobs"
REJECTED_DIR = DATA_DIR / "rejected"
STATE_DIR = DATA_DIR / "state"
PDF_CACHE_DIR = STATE_DIR / "pdfs"
SOURCES_STATUS_PATH = DATA_DIR / "sources-status.json"


def ensure_data_dirs() -> None:
    """Create required data and state subdirectories if missing."""
    for folder in (PENDING_DIR, JOBS_DIR, REJECTED_DIR, STATE_DIR, PDF_CACHE_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def get_contact_email() -> str:
    return os.environ.get("JOBSETU_CONTACT_EMAIL", "").strip() or "contact@jobsetu.local"


def get_user_agent() -> str:
    custom = os.environ.get("JOBSETU_USER_AGENT", "").strip()
    if custom:
        return custom
    return f"JobSetu/0.1 (+mailto:{get_contact_email()}; official-recruitment-indexer)"


def load_sources(path: Path = SOURCES_YAML_PATH) -> list[SourceConfig]:
    """Load configured recruitment sources from sources.yaml."""
    if not path.exists():
        return []
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = raw.get("sources") or []
    return [SourceConfig.model_validate(item) for item in items]


def update_sources_status_file(
    sources: list[SourceConfig],
    last_checked_map: dict[str, str],
    status_map: dict[str, str],
    path: Path = SOURCES_STATUS_PATH,
) -> None:
    """Update data/sources-status.json with latest source check times and statuses."""
    if not path.exists():
        return
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    source_by_id = {src.id: src for src in sources}

    latest_ts: str | None = data.get("last_updated")
    for group in data.get("groups", []):
        for entry in group.get("sources", []):
            sid = entry.get("id")
            if sid in source_by_id:
                entry["enabled"] = source_by_id[sid].enabled
                if source_by_id[sid].start_url:
                    entry["url"] = source_by_id[sid].start_url
            if sid in last_checked_map:
                entry["last_checked"] = last_checked_map[sid]
                if not latest_ts or last_checked_map[sid] > latest_ts:
                    latest_ts = last_checked_map[sid]
            if sid in status_map:
                entry["status"] = status_map[sid]

    if latest_ts:
        data["last_updated"] = latest_ts

    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sync_sources_status_from_yaml(
    sources_path: Path = SOURCES_YAML_PATH,
    status_path: Path = SOURCES_STATUS_PATH,
) -> None:
    """Rebuild data/sources-status.json groups/urls from scraper/sources.yaml while keeping last_checked."""
    sources = load_sources(sources_path)
    existing = (
        json.loads(status_path.read_text(encoding="utf-8"))
        if status_path.exists()
        else {}
    )
    prev_checked: dict[str, str | None] = {}
    for g in existing.get("groups", []):
        for s in g.get("sources", []):
            prev_checked[s["id"]] = s.get("last_checked")

    grouped: dict[str, list[dict[str, Any]]] = {}
    for src in sources:
        grouped.setdefault(src.category, []).append(
            {
                "id": src.id,
                "name": src.name,
                "url": src.start_url,
                "enabled": src.enabled,
                "last_checked": prev_checked.get(src.id),
                "status": src.status or ("Active" if src.enabled else "Planned"),
            }
        )

    descriptions = {
        "Core recruiters": "Verified and active in the scraper pipeline.",
        "Defence": "NDA and CDS are covered through UPSC; Defence portals verified directly before enabling.",
        "Banks and finance": "Major public sector banks, regulators, and insurance recruiters.",
        "Maharatna PSUs (14)": "Official Maharatna CPSEs (Department of Public Enterprises categories, rechecked twice a year).",
        "Major Navratna PSUs": "Major Navratna CPSEs using the shared careers page adapter.",
        "Major Miniratna PSUs": "Major Miniratna CPSEs using the shared careers page adapter.",
    }

    payload = {
        "last_updated": existing.get("last_updated"),
        "coverage_note": (
            "JobSetu lists only jobs from the official sources below. "
            "PSU categories follow the Department of Public Enterprises (dpe.gov.in) schedule, rechecked twice a year."
        ),
        "groups": [
            {
                "category": cat,
                "description": descriptions.get(cat, ""),
                "sources": entries,
            }
            for cat, entries in grouped.items()
        ],
    }
    status_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
