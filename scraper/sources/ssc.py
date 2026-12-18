from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urljoin

import requests

from scraper.models import JobField, RawNotice, SourceConfig
from scraper.pipeline.http import BlockedError, PoliteHttpClient
from scraper.sources.careers import parse_careers_page_html

SSC_BASE_URL = "https://ssc.gov.in"
SSC_NOTICE_BOARDS_URL = (
    "https://ssc.gov.in/api/general-website/portal/notice-boards"
    "?page=1&limit=25&orderBy=createdAt&order=DESC"
    "&isPaginationRequired=false&isAttachment=true&language=english"
    "&attributes=id,headline,examId,contentType,startDate,endDate,language,createdAt"
)
SSC_LIVE_EXAMS_URL = "https://ssc.gov.in/api/admin/5.1/liveExams"


def _parse_iso_date(val: str | None) -> str | None:
    if not val:
        return None
    cleaned = str(val).strip()
    if len(cleaned) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", cleaned):
        return cleaned[:10]
    return None


def _guess_ssc_fields(title: str) -> list[JobField]:
    lowered = title.lower()
    fields: list[JobField] = ["SSC"]
    if "delhi police" in lowered or "constable" in lowered or "sub-inspector" in lowered:
        fields.append("Police")
    if "capf" in lowered or "coast guard" in lowered or "cgept" in lowered:
        fields.append("Defence")
    return fields


def parse_ssc_live_exams_json(
    payload: dict[str, Any],
    today: date | None = None,
) -> list[RawNotice]:
    """Parse SSC /api/admin/5.1/liveExams JSON payload into RawNotice objects."""
    today = today or date.today()
    items = payload.get("data") or []
    notices: list[RawNotice] = []
    for item in items:
        if not isinstance(item, dict) or not item.get("isActive"):
            continue
        title = str(item.get("examName") or item.get("examDescription") or "").strip()
        if not title:
            continue
        end_iso = _parse_iso_date(item.get("applicationEndDate"))
        if end_iso and date.fromisoformat(end_iso) < today:
            continue

        notice_date = _parse_iso_date(item.get("applicationStartDate"))
        exam_code = item.get("examCode")
        attachments = item.get("attachments") or []
        pdf_url = None
        if attachments and isinstance(attachments[0], dict):
            path = str(attachments[0].get("path") or "").replace("\\", "/").lstrip("/")
            if path:
                pdf_url = urljoin(SSC_BASE_URL + "/api/attachment/", path)

        notices.append(
            RawNotice(
                source_id="ssc",
                title=title,
                notice_page_url=f"{SSC_BASE_URL}/for-candidates/apply",
                pdf_url=pdf_url,
                apply_url=f"{SSC_BASE_URL}/",
                website_url=SSC_BASE_URL,
                notice_date=notice_date,
                last_date_hint=end_iso,
                advertisement_no=str(exam_code).strip() if exam_code else None,
                organization="Staff Selection Commission",
                fields_hint=_guess_ssc_fields(title),
                is_corrigendum=False,
            )
        )
    return notices


def parse_ssc_notice_boards_json(
    payload: dict[str, Any],
) -> list[RawNotice]:
    """Parse SSC /api/general-website/portal/notice-boards JSON response into RawNotice objects."""
    items = payload.get("data") or []
    notices: list[RawNotice] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        headline = re.sub(r"\s+", " ", str(item.get("headline") or "")).strip()
        if not headline:
            continue

        attachments = item.get("attachments") or []
        pdf_url = None
        if attachments and isinstance(attachments[0], dict):
            raw_path = str(attachments[0].get("path") or "").replace("\\", "/").lstrip("/")
            if raw_path:
                pdf_url = urljoin(SSC_BASE_URL + "/api/attachment/", raw_path)

        created_iso = _parse_iso_date(item.get("createdAt"))
        end_iso = _parse_iso_date(item.get("endDate"))
        lowered = headline.lower()
        is_corr = any(
            kw in lowered
            for kw in ("corrigendum", "addendum", "revised dates", "cancellation", "cancelled", "extended")
        )

        notices.append(
            RawNotice(
                source_id="ssc",
                title=headline,
                notice_page_url=f"{SSC_BASE_URL}/",
                pdf_url=pdf_url,
                apply_url=f"{SSC_BASE_URL}/",
                website_url=SSC_BASE_URL,
                notice_date=created_iso,
                last_date_hint=end_iso,
                advertisement_no=None,
                organization="Staff Selection Commission",
                fields_hint=_guess_ssc_fields(headline),
                is_corrigendum=is_corr,
            )
        )
    return notices


def collect_ssc_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
    today: date | None = None,
) -> list[RawNotice]:
    """Collect active exam applications and notice-board PDFs from ssc.gov.in."""
    today = today or date.today()
    notices: list[RawNotice] = []

    try:
        live_text = client.fetch_text(SSC_LIVE_EXAMS_URL)
        notices.extend(parse_ssc_live_exams_json(json.loads(live_text), today=today))
    except (requests.RequestException, json.JSONDecodeError, BlockedError):
        # The live-exams API is separate and can be unavailable even when the
        # public notice board remains healthy. Continue with the notice board.
        pass

    board_failed = False
    try:
        board_text = client.fetch_text(SSC_NOTICE_BOARDS_URL)
        notices.extend(parse_ssc_notice_boards_json(json.loads(board_text)))
    except (requests.RequestException, json.JSONDecodeError, BlockedError):
        board_failed = True

    if board_failed:
        try:
            homepage = client.fetch_text(source.start_url or SSC_BASE_URL)
            notices.extend(
                parse_careers_page_html(
                    homepage,
                    source=source,
                    base_url=source.start_url or SSC_BASE_URL,
                )
            )
        except (requests.RequestException, json.JSONDecodeError, BlockedError):
            raise RuntimeError("SSC live-exams, notice-board, and homepage endpoints are unavailable")
    return notices
