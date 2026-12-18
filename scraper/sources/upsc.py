from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urljoin

from scraper.models import JobField, RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient

UPSC_BASE_URL = "https://www.upsc.gov.in"
UPSC_ACTIVE_EXAMS_URL = "https://www.upsc.gov.in/active-examinations/"
UPSC_ADVERTISEMENTS_URL = "https://www.upsc.gov.in/advertisements/"

_RSC_CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')


def decode_next_rsc_payload(html: str) -> str:
    """Decode Next.js App Router RSC flight chunks embedded in HTML."""
    chunks: list[str] = []
    for match in _RSC_CHUNK_RE.finditer(html):
        raw_chunk = match.group(1)
        try:
            chunks.append(json.loads(f'"{raw_chunk}"'))
        except json.JSONDecodeError:
            chunks.append(raw_chunk)
    return "".join(chunks)


def _extract_json_value_after_key(text: str, key: str) -> Any | None:
    """Extract a JSON object or array immediately following `"<key>":` in decoded RSC text."""
    marker = f'"{key}":'
    idx = text.find(marker)
    if idx < 0:
        return None
    start = idx + len(marker)
    while start < len(text) and text[start].isspace():
        start += 1
    if start >= len(text) or text[start] not in ("{", "["):
        return None

    opener = text[start]
    closer = "}" if opener == "{" else "]"
    depth = 0
    in_string = False
    escaped = False

    for pos in range(start, len(text)):
        ch = text[pos]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                snippet = text[start : pos + 1]
                try:
                    return json.loads(snippet)
                except json.JSONDecodeError:
                    return None
    return None


def parse_upsc_date(raw: str | None) -> str | None:
    """Parse UPSC date strings like '22 Dec 2026, 06:00 PM' or '11/12/2026' into YYYY-MM-DD."""
    if not raw or raw == "$undefined" or raw.upper() == "N/A":
        return None
    cleaned = raw.split(",")[0].strip()
    for fmt in ("%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _guess_upsc_fields(title: str) -> list[JobField]:
    lowered = title.lower()
    fields: list[JobField] = ["UPSC"]
    if any(
        kw in lowered
        for kw in ("defence", "naval academy", "nda", "cds", "cisf", "capf", "armed police")
    ):
        fields.append("Defence")
    return fields


def parse_active_examinations_html(
    html: str,
    today: date | None = None,
    include_closed: bool = False,
) -> list[dict[str, Any]]:
    """Parse the active examinations list from UPSC's /active-examinations/ HTML."""
    today = today or date.today()
    decoded = decode_next_rsc_payload(html)
    exams = _extract_json_value_after_key(decoded, "examinations")
    if not isinstance(exams, list):
        return []

    results: list[dict[str, Any]] = []
    for item in exams:
        if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
            continue
        deadline_iso = parse_upsc_date(item.get("deadline"))
        if not include_closed:
            if deadline_iso:
                if date.fromisoformat(deadline_iso) < today:
                    continue
            else:
                # Skip past Mains/exam-only entries whose exam date has already passed
                exam_iso = parse_upsc_date(item.get("examDate"))
                if exam_iso and date.fromisoformat(exam_iso) < today:
                    continue
                if not exam_iso:
                    continue

        results.append(
            {
                "id": str(item["id"]),
                "name": str(item["name"]).strip(),
                "notice_no": None
                if item.get("noticeNo") in (None, "N/A", "$undefined", "")
                else str(item["noticeNo"]).strip(),
                "deadline_iso": deadline_iso,
                "exam_date": item.get("examDate"),
                "detail_url": f"{UPSC_BASE_URL}/active-examinations/{item['id']}/",
            }
        )
    return results


def parse_exam_detail_html(html: str, page_url: str) -> list[RawNotice]:
    """Parse a UPSC /active-examinations/<slug>/ detail page into RawNotice items."""
    decoded = decode_next_rsc_payload(html)
    exam_data = _extract_json_value_after_key(decoded, "examData")
    if not isinstance(exam_data, dict):
        return []

    title = str(exam_data.get("name") or "").strip()
    if not title:
        return []

    notice_no_raw = exam_data.get("noticeNo")
    notice_no = (
        None
        if notice_no_raw in (None, "N/A", "$undefined", "")
        else str(notice_no_raw).strip()
    )
    notice_date = parse_upsc_date(exam_data.get("dateOfNotification")) or parse_upsc_date(
        exam_data.get("dateOfUpload")
    )
    last_date_hint = parse_upsc_date(exam_data.get("hardCopyDeadline"))

    pdf_url = exam_data.get("notificationUrl")
    if isinstance(pdf_url, str) and pdf_url.strip():
        pdf_url = urljoin(UPSC_BASE_URL, pdf_url.strip())
    else:
        pdf_url = None

    apply_url = exam_data.get("applicationUrl")
    if isinstance(apply_url, str) and apply_url.strip():
        apply_url = apply_url.strip()
    else:
        apply_url = None

    notices: list[RawNotice] = []
    if pdf_url:
        notices.append(
            RawNotice(
                source_id="upsc",
                title=title,
                notice_page_url=page_url,
                pdf_url=pdf_url,
                apply_url=apply_url,
                website_url=page_url,
                notice_date=notice_date,
                last_date_hint=last_date_hint,
                advertisement_no=notice_no,
                organization="Union Public Service Commission",
                fields_hint=_guess_upsc_fields(title),
                is_corrigendum=False,
            )
        )

    # Also capture any linked corrigendum or addendum PDFs listed in examData.notifications
    for entry in exam_data.get("notifications") or []:
        if not isinstance(entry, dict):
            continue
        entry_title = str(entry.get("title") or "").strip()
        entry_type = str(entry.get("type") or "").strip()
        entry_url = entry.get("url")
        if not isinstance(entry_url, str) or not entry_url.strip():
            continue
        full_entry_url = urljoin(UPSC_BASE_URL, entry_url.strip())
        combined_label = f"{entry_type} {entry_title}".lower()
        if any(kw in combined_label for kw in ("corrigendum", "addendum", "extension", "erratum")):
            notices.append(
                RawNotice(
                    source_id="upsc",
                    title=f"{title} — {entry_title or entry_type}",
                    notice_page_url=page_url,
                    pdf_url=full_entry_url,
                    apply_url=apply_url,
                    website_url=page_url,
                    notice_date=parse_upsc_date(entry.get("uploadDate")) or notice_date,
                    last_date_hint=last_date_hint,
                    advertisement_no=notice_no,
                    organization="Union Public Service Commission",
                    fields_hint=_guess_upsc_fields(title),
                    is_corrigendum=True,
                )
            )

    return notices


def parse_advertisements_html(
    html: str,
    today: date | None = None,
    include_closed: bool = False,
) -> list[RawNotice]:
    """Parse UPSC /advertisements/ HTML into RawNotice items."""
    today = today or date.today()
    decoded = decode_next_rsc_payload(html)
    ads = _extract_json_value_after_key(decoded, "advertisements")
    if not isinstance(ads, list):
        return []

    notices: list[RawNotice] = []
    for ad in ads:
        if not isinstance(ad, dict):
            continue
        pdf_url = ad.get("pdfEnglishUrl") or ad.get("pdfHindiUrl")
        if not isinstance(pdf_url, str) or not pdf_url.strip():
            continue
        pdf_url = urljoin(UPSC_BASE_URL, pdf_url.strip())

        last_date_hint = parse_upsc_date(ad.get("availableUpTo"))
        if not include_closed and last_date_hint and date.fromisoformat(last_date_hint) < today:
            continue

        display_title = str(
            ad.get("displayTitle") or ad.get("title") or "UPSC Recruitment Advertisement"
        ).strip()
        advt_no = ad.get("advertisementNumber")
        advt_str = str(advt_no).strip() if advt_no else None
        apply_url = ad.get("applyOnline")
        apply_str = str(apply_url).strip() if isinstance(apply_url, str) and apply_url else None
        posting_date = parse_upsc_date(ad.get("postingDate"))

        notices.append(
            RawNotice(
                source_id="upsc",
                title=display_title,
                notice_page_url=UPSC_ADVERTISEMENTS_URL,
                pdf_url=pdf_url,
                apply_url=apply_str,
                website_url=UPSC_ADVERTISEMENTS_URL,
                notice_date=posting_date,
                last_date_hint=last_date_hint,
                advertisement_no=advt_str,
                organization="Union Public Service Commission",
                fields_hint=["UPSC"],
                is_corrigendum=False,
            )
        )
    return notices


def collect_upsc_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
    today: date | None = None,
) -> list[RawNotice]:
    """Collect active examination notices and recruitment advertisements from upsc.gov.in."""
    today = today or date.today()
    notices: list[RawNotice] = []

    exams_url = source.start_url or UPSC_ACTIVE_EXAMS_URL
    exams_html = client.fetch_text(exams_url)
    active_exams = parse_active_examinations_html(exams_html, today=today, include_closed=False)

    for exam in active_exams:
        detail_html = client.fetch_text(exam["detail_url"])
        detail_notices = parse_exam_detail_html(detail_html, exam["detail_url"])
        for n in detail_notices:
            if not n.last_date_hint and exam.get("deadline_iso"):
                n.last_date_hint = exam["deadline_iso"]
            notices.append(n)

    ads_html = client.fetch_text(UPSC_ADVERTISEMENTS_URL)
    notices.extend(parse_advertisements_html(ads_html, today=today, include_closed=False))
    return notices
