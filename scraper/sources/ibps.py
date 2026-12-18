from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.models import RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient

IBPS_BASE_URL = "https://www.ibps.in"
IBPS_RECRUITMENT_URL = "https://www.ibps.in/index.php/recruitment/"
IBPS_CRP_UPDATES_URL = "https://www.ibps.in/index.php/crp-updates/"

_RANGE_DATE_RE = re.compile(
    r"(\d{1,2}-[A-Za-z]{3}-\d{4})\s+(\d{1,2}-[A-Za-z]{3}-\d{4})\s*$"
)
_CRP_DATE_RE = re.compile(r"^(\d{1,2}\s+[A-Za-z]{3}\s+\d{2})\s+(.*)$")


def parse_ibps_date(raw: str) -> str | None:
    cleaned = raw.strip()
    for fmt in ("%d-%b-%Y", "%d %b %y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_ibps_recruitment_html(
    html: str,
    today: date | None = None,
    include_closed: bool = False,
) -> list[RawNotice]:
    """Parse IBPS /index.php/recruitment/ links (containing start/end dates and ibpsreg.ibps.in URLs)."""
    today = today or date.today()
    soup = BeautifulSoup(html, "html.parser")
    notices: list[RawNotice] = []
    seen_urls: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = urljoin(IBPS_BASE_URL, a["href"].strip())
        if "ibpsreg.ibps.in" not in href and not href.lower().endswith(".pdf"):
            continue
        if href in seen_urls:
            continue
        text = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
        if not text:
            continue

        start_date: str | None = None
        last_date: str | None = None
        title = text

        m = _RANGE_DATE_RE.search(text)
        if m:
            start_date = parse_ibps_date(m.group(1))
            last_date = parse_ibps_date(m.group(2))
            title = text[: m.start()].strip()

        if not include_closed and last_date and date.fromisoformat(last_date) < today:
            continue

        seen_urls.add(href)
        is_pdf = href.lower().endswith(".pdf")
        notices.append(
            RawNotice(
                source_id="ibps",
                title=title,
                notice_page_url=href,
                pdf_url=href if is_pdf else None,
                apply_url=href if "ibpsreg.ibps.in" in href else None,
                website_url=IBPS_RECRUITMENT_URL,
                notice_date=start_date,
                last_date_hint=last_date,
                organization="Institute of Banking Personnel Selection",
                fields_hint=["Banking"],
                is_corrigendum="corrigendum" in title.lower(),
            )
        )
    return notices


def parse_ibps_crp_updates_html(html: str) -> list[RawNotice]:
    """Parse IBPS /index.php/crp-updates/ notice list."""
    soup = BeautifulSoup(html, "html.parser")
    notices: list[RawNotice] = []
    seen: set[str] = set()

    main = soup.find("main") or soup.find("div", id="primary") or soup
    for a in main.find_all("a", href=True):
        href = urljoin(IBPS_BASE_URL, a["href"].strip())
        if href in seen or href.endswith("#"):
            continue
        if not (
            "/wp-content/uploads/" in href
            or "ibpsreg.ibps.in" in href
            or "index.php/rural-bank" in href
            or "index.php/clerical-cadre" in href
            or "index.php/management-trainees" in href
            or "index.php/specialist-officers" in href
        ):
            continue

        raw_text = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
        if len(raw_text) < 12:
            continue

        notice_date: str | None = None
        title = raw_text
        m = _CRP_DATE_RE.match(raw_text)
        if m:
            notice_date = parse_ibps_date(m.group(1))
            title = m.group(2).strip()
        else:
            # Skip static menu navigation items that don't have a leading update date
            continue

        seen.add(href)
        is_pdf = href.lower().endswith(".pdf")
        lowered = title.lower()
        is_corr = any(k in lowered for k in ("corrigendum", "updated vacancies", "extension"))

        notices.append(
            RawNotice(
                source_id="ibps",
                title=title,
                notice_page_url=IBPS_CRP_UPDATES_URL if is_pdf else href,
                pdf_url=href if is_pdf else None,
                apply_url=href if "ibpsreg.ibps.in" in href else None,
                website_url=IBPS_CRP_UPDATES_URL,
                notice_date=notice_date,
                organization="Institute of Banking Personnel Selection",
                fields_hint=["Banking"],
                is_corrigendum=is_corr,
            )
        )
    return notices


def collect_ibps_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
    today: date | None = None,
) -> list[RawNotice]:
    """Collect active recruitment notices and CRP updates from ibps.in."""
    today = today or date.today()
    notices: list[RawNotice] = []

    rec_html = client.fetch_text(IBPS_RECRUITMENT_URL)
    notices.extend(parse_ibps_recruitment_html(rec_html, today=today, include_closed=False))

    crp_html = client.fetch_text(IBPS_CRP_UPDATES_URL)
    notices.extend(parse_ibps_crp_updates_html(crp_html))
    return notices
