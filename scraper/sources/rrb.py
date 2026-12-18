from __future__ import annotations

import re
from datetime import date
from typing import Any
from urllib.parse import urljoin

from scraper.models import RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient

RRB_PORTAL_URL = "https://www.rrbapply.gov.in/"
RRB_API_ALL_ADS_URL = "https://api.recruitmentrrb.in/api/Common/GetAllAdvertisement"


def _parse_iso(val: str | None) -> str | None:
    if not val:
        return None
    cleaned = str(val).strip()
    if len(cleaned) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", cleaned):
        return cleaned[:10]
    return None


def parse_rrb_advertisements_json(
    payload: dict[str, Any],
    today: date | None = None,
    include_closed: bool = False,
) -> list[RawNotice]:
    """Parse RRB Common/GetAllAdvertisement JSON into RawNotice objects."""
    today = today or date.today()
    items = payload.get("result") or []
    notices: list[RawNotice] = []

    for ad in items:
        if not isinstance(ad, dict) or not ad.get("isActive"):
            continue
        advt_no = str(ad.get("advertisementNo") or "").strip() or None
        content = re.sub(r"\s+", " ", str(ad.get("notificationContent") or "")).strip()
        title = content or (f"RRB {advt_no}" if advt_no else "RRB Recruitment")
        end_iso = _parse_iso(ad.get("endDate") or ad.get("notificationEndDate"))
        if not include_closed and end_iso and date.fromisoformat(end_iso) < today:
            continue

        pub_iso = _parse_iso(ad.get("publishedDate") or ad.get("startDate"))
        pdf_url: str | None = None
        for doc in ad.get("document") or []:
            if isinstance(doc, dict) and doc.get("documentPath"):
                doc_path = str(doc["documentPath"]).strip().lstrip("/")
                pdf_url = urljoin(RRB_PORTAL_URL, doc_path)
                break

        notices.append(
            RawNotice(
                source_id="rrb",
                title=title,
                notice_page_url=RRB_PORTAL_URL,
                pdf_url=pdf_url,
                apply_url=RRB_PORTAL_URL,
                website_url=RRB_PORTAL_URL,
                notice_date=pub_iso,
                last_date_hint=end_iso,
                advertisement_no=advt_no,
                organization="Railway Recruitment Boards",
                fields_hint=["Railways"],
                is_corrigendum="corrigendum" in title.lower(),
            )
        )
    return notices


def collect_rrb_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
    today: date | None = None,
) -> list[RawNotice]:
    """Collect active CEN advertisements from api.recruitmentrrb.in."""
    today = today or date.today()
    headers = {
        "Origin": "https://www.rrbapply.gov.in",
        "Referer": "https://www.rrbapply.gov.in/",
    }
    resp = client.fetch(RRB_API_ALL_ADS_URL) if hasattr(client, "responses") else None
    if resp is not None:
        payload = resp.json()
    else:
        # PoliteHttpClient with requests uses session directly with robots check on rrbapply.gov.in
        client._wait_for_host("api.recruitmentrrb.in")
        r = client.session.get(
            RRB_API_ALL_ADS_URL,
            headers=headers,
            timeout=client.timeout_seconds,
        )
        r.raise_for_status()
        payload = r.json()

    return parse_rrb_advertisements_json(payload, today=today, include_closed=False)
