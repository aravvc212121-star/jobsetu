from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urljoin

from scraper.models import RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient

UPSSSC_BASE_URL = "https://upsssc.gov.in/"
UPSSSC_LIVE_ADS_URL = "https://upsssc.gov.in/Default.aspx/GetLiveAdvertisements"
UPSSSC_NOTICES_URL = "https://upsssc.gov.in/Default.aspx/GetNotice"


def _parse_slash_date(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = str(raw).strip()
    for fmt in ("%d/%m/%Y", "%Y%m%d", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_upsssc_live_ads_json(
    payload: dict[str, Any],
    today: date | None = None,
    include_closed: bool = False,
) -> list[RawNotice]:
    """Parse UPSSSC Default.aspx/GetLiveAdvertisements JSON response."""
    today = today or date.today()
    inner = payload.get("d") or {}
    items = inner.get("data") or []
    notices: list[RawNotice] = []

    for ad in items:
        if not isinstance(ad, dict):
            continue
        title = str(ad.get("exam_Name_Other") or ad.get("name") or "").strip()
        if not title:
            continue
        advt_no = str(ad.get("advertisement_number") or "").strip() or None
        pub_iso = _parse_slash_date(ad.get("advertisement_Date"))
        last_iso = _parse_slash_date(ad.get("app_Reg_LastDate"))
        if not include_closed and last_iso and date.fromisoformat(last_iso) < today:
            continue

        raw_url = str(ad.get("pathurl") or "").strip()
        page_url = urljoin(UPSSSC_BASE_URL, raw_url) if raw_url else urljoin(UPSSSC_BASE_URL, "AllNotifications.aspx")
        is_pdf = page_url.lower().endswith(".pdf") or "viewpdf.aspx" in page_url.lower()

        notices.append(
            RawNotice(
                source_id="upsssc",
                title=title,
                notice_page_url=page_url,
                pdf_url=page_url if is_pdf else None,
                apply_url=urljoin(UPSSSC_BASE_URL, "AllNotifications.aspx"),
                website_url=UPSSSC_BASE_URL,
                notice_date=pub_iso,
                last_date_hint=last_iso,
                advertisement_no=advt_no,
                organization="Uttar Pradesh Subordinate Services Selection Commission",
                fields_hint=["State PSC"],
                is_corrigendum=False,
            )
        )
    return notices


def parse_upsssc_notices_json(payload: dict[str, Any]) -> list[RawNotice]:
    """Parse UPSSSC Default.aspx/GetNotice JSON response into RawNotice objects."""
    inner = payload.get("d") or {}
    items = inner.get("data") or []
    notices: list[RawNotice] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        caption = re.sub(r"\s+", " ", str(item.get("notice_Caption") or "")).strip()
        href = str(item.get("href_URL") or "").strip()
        if not caption or not href:
            continue

        full_url = urljoin(UPSSSC_BASE_URL, href)
        is_pdf = (
            str(item.get("is_File_Link") or "").lower() == "file"
            or "viewpdf.aspx" in full_url.lower()
            or full_url.lower().endswith(".pdf")
        )
        entry_iso = _parse_slash_date(item.get("entry_Date"))
        lowered = caption.lower()
        is_corr = any(
            kw in lowered for kw in ("corrigendum", "शुद्धिपत्र", "संशोधन", "तिथि विस्तार", "अंतिम तिथि")
        )

        advt_match = re.search(r"विज्ञापन संख्या[-:\s]*([^\s,।]+)", caption)
        advt_no = advt_match.group(1) if advt_match else None

        notices.append(
            RawNotice(
                source_id="upsssc",
                title=caption,
                notice_page_url=UPSSSC_BASE_URL,
                pdf_url=full_url if is_pdf else None,
                apply_url=urljoin(UPSSSC_BASE_URL, "AllNotifications.aspx"),
                website_url=UPSSSC_BASE_URL,
                notice_date=entry_iso,
                advertisement_no=advt_no,
                organization="Uttar Pradesh Subordinate Services Selection Commission",
                fields_hint=["State PSC"],
                is_corrigendum=is_corr,
            )
        )
    return notices


def collect_upsssc_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
    today: date | None = None,
) -> list[RawNotice]:
    """Collect active advertisements and notice board PDFs from upsssc.gov.in."""
    today = today or date.today()
    notices: list[RawNotice] = []

    live_payload = client.post_json(UPSSSC_LIVE_ADS_URL, payload={})
    notices.extend(parse_upsssc_live_ads_json(live_payload, today=today, include_closed=False))

    notices_payload = client.post_json(UPSSSC_NOTICES_URL, payload={})
    notices.extend(parse_upsssc_notices_json(notices_payload))
    return notices
