from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scraper.models import RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient
from scraper.pipeline.validate import is_allowed_domain

CAREER_LINK_KEYWORDS = (
    "career",
    "recruit",
    "recruitment",
    "advertisement",
    "advt",
    "vacancy",
    "vacancies",
    "opening",
    "openings",
    "engagement",
    "apprentice",
    "trainee",
    "management trainee",
    "executive trainee",
    "notification",
    "corrigendum",
    "apply",
    "भर्ती",
    "विज्ञापन",
    "रिक्ति",
    "आवेदन",
)

NAV_IGNORE_TEXTS = {
    "careers",
    "career",
    "recruitment",
    "home",
    "about us",
    "contact us",
    "skip to main content",
    "read more",
    "click here",
    "login",
    "register",
}

DATE_HINT_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})"
)


def _fetch_rendered_html_with_playwright(url: str) -> str:
    """Fallback renderer using Playwright Chromium only for JS-rendered career pages."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            return page.content()
        finally:
            browser.close()


def parse_careers_page_html(
    html: str,
    source: SourceConfig,
    base_url: str,
) -> list[RawNotice]:
    """Extract recruitment/career PDFs and notice links from any PSU/Defence/Bank careers HTML page."""
    soup = BeautifulSoup(html, "html.parser")
    notices: list[RawNotice] = []
    seen_urls: set[str] = set()

    # Prefer main content area if present to avoid header/footer navigation links
    container = soup.find("main") or soup.find(attrs={"role": "main"}) or soup.body or soup

    default_fields = source.default_fields or (
        ["PSU"]
        if source.psu_category
        else (["Banking"] if source.employer_type == "bank" else ["Defence"])
    )

    for anchor in container.find_all("a", href=True):
        href_raw = anchor["href"].strip()
        if not href_raw or href_raw.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        full_url = urljoin(base_url, href_raw)
        parsed = urlparse(full_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if source.allowed_domains and not is_allowed_domain(full_url, source.allowed_domains):
            continue
        if full_url in seen_urls:
            continue

        link_text = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip()
        parent_text = re.sub(
            r"\s+",
            " ",
            (anchor.parent.get_text(" ", strip=True) if anchor.parent else ""),
        ).strip()

        title = link_text
        if len(title) < 8 or title.lower() in NAV_IGNORE_TEXTS:
            # Check enclosing list/row context (e.g., "Advt 04/2026 Engineer Trainee - Download PDF")
            if 10 <= len(parent_text) <= 220 and parent_text.lower() not in NAV_IGNORE_TEXTS:
                title = parent_text
            else:
                continue

        combined = f"{title} {href_raw}".lower()
        is_pdf = full_url.lower().endswith(".pdf") or ".pdf?" in full_url.lower()
        if not is_pdf and not any(kw in combined for kw in CAREER_LINK_KEYWORDS):
            continue
        if is_pdf and not any(
            kw in combined for kw in (*CAREER_LINK_KEYWORDS, "gate", "post", "engineer", "officer", "nurse", "teacher")
        ):
            continue

        seen_urls.add(full_url)
        is_corr = any(
            kw in combined for kw in ("corrigendum", "addendum", "extended", "cancellation", "शुद्धिपत्र")
        )

        notices.append(
            RawNotice(
                source_id=source.id,
                title=title[:220],
                notice_page_url=base_url if is_pdf else full_url,
                pdf_url=full_url if is_pdf else None,
                apply_url=full_url if "apply" in combined and not is_pdf else None,
                website_url=base_url,
                organization=source.name,
                fields_hint=default_fields,
                is_corrigendum=is_corr,
            )
        )

    return notices


def collect_careers_page_notices(
    client: PoliteHttpClient,
    source: SourceConfig,
) -> list[RawNotice]:
    """Shared careers page adapter for Defence, Banks, Maharatna, Navratna, and Miniratna sources."""
    if not source.start_url:
        return []

    html = ""
    if source.uses_js:
        if not client.can_fetch(source.start_url):
            return []
        html = _fetch_rendered_html_with_playwright(source.start_url)
    else:
        html = client.fetch_text(source.start_url)

    return parse_careers_page_html(html, source=source, base_url=source.start_url)
