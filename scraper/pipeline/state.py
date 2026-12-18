from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scraper.models import RawNotice, SourceRunLog
from scraper.pipeline.config import STATE_DIR

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


class PipelineState:
    """Manages seen links/hashes, deferred notices, rejected items, and run logs in data/state/."""

    def __init__(self, state_dir: Path = STATE_DIR) -> None:
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.seen_path = self.state_dir / "seen.json"
        self.runs_path = self.state_dir / "runs.json"
        self.deferred_path = self.state_dir / "deferred_notices.json"
        self.seen: dict[str, dict[str, Any]] = self._load_json(self.seen_path, {})
        self.runs: list[dict[str, Any]] = self._load_json(self.runs_path, [])
        self.deferred: list[dict[str, Any]] = self._load_json(self.deferred_path, [])

    @staticmethod
    def _load_json(path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return default

    def save(self) -> None:
        self.seen_path.write_text(
            json.dumps(self.seen, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        self.runs_path.write_text(
            json.dumps(self.runs[-500:], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        self.deferred_path.write_text(
            json.dumps(self.deferred, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def defer_notice(self, notice: RawNotice, reason: str) -> None:
        """Store an unfinished notice so the next run retries it without losing it."""
        key = notice.pdf_url or notice.notice_page_url
        for entry in self.deferred:
            existing_notice = entry.get("notice") or {}
            existing_key = existing_notice.get("pdf_url") or existing_notice.get("notice_page_url")
            if existing_key == key and existing_notice.get("source_id") == notice.source_id:
                entry["reason"] = reason
                entry["updated_at"] = now_ist_iso()
                return

        self.deferred.append(
            {
                "notice": notice.model_dump(mode="json"),
                "reason": reason,
                "deferred_at": now_ist_iso(),
                "updated_at": now_ist_iso(),
            }
        )

    def get_deferred_notices(self, source_id: str) -> list[RawNotice]:
        results: list[RawNotice] = []
        for entry in self.deferred:
            raw = entry.get("notice")
            if isinstance(raw, dict) and raw.get("source_id") == source_id:
                try:
                    results.append(RawNotice.model_validate(raw))
                except Exception:
                    continue
        return results

    def clear_deferred_notice(self, notice: RawNotice) -> None:
        key = notice.pdf_url or notice.notice_page_url
        self.deferred = [
            entry
            for entry in self.deferred
            if not (
                (entry.get("notice") or {}).get("source_id") == notice.source_id
                and (
                    (entry.get("notice") or {}).get("pdf_url")
                    or (entry.get("notice") or {}).get("notice_page_url")
                )
                == key
            )
        ]

    def is_unchanged(self, url: str, source_hash: str) -> bool:
        """Return True if URL has already been seen with the same source hash (including rejected items)."""
        entry = self.seen.get(url)
        if not entry:
            return False
        if not source_hash:
            return True
        return entry.get("source_hash") == source_hash

    def is_rejected_with_hash(self, url: str, source_hash: str) -> bool:
        entry = self.seen.get(url)
        if not entry:
            return False
        return entry.get("status") == "rejected" and entry.get("source_hash") == source_hash

    def mark_seen(
        self,
        url: str,
        source_hash: str,
        status: str,
        job_id: str,
        source_id: str,
        advertisement_no: str | None = None,
    ) -> None:
        self.seen[url] = {
            "source_id": source_id,
            "source_hash": source_hash,
            "status": status,
            "job_id": job_id,
            "advertisement_no": advertisement_no,
            "updated_at": now_ist_iso(),
        }

    def usually_has_notices(self, source_id: str) -> bool:
        """Check whether previous ok runs for this source found at least one notice."""
        return any(
            r.get("source_id") == source_id and int(r.get("found", 0)) > 0
            for r in self.runs
        )

    def is_first_run_for_source(self, source_id: str) -> bool:
        """Return True if this source has no previous recorded runs in state."""
        return not any(r.get("source_id") == source_id for r in self.runs)

    def record_run(self, log: SourceRunLog) -> SourceRunLog:
        if log.status == "ok" and log.found == 0 and self.usually_has_notices(log.source_id):
            log.status = "broken"
            log.error = log.error or "Returned 0 notices when previous runs found notices."
        self.runs.append(log.model_dump(mode="json"))
        return log
