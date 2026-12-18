from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urlparse

from scraper.models import FieldStatus, JobRecord


def _normalize_ws(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def is_allowed_domain(url: str | None, allowed_domains: list[str]) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = parsed.netloc.lower().split(":")[0]
    if not allowed_domains:
        return True
    return any(host == dom.lower() or host.endswith("." + dom.lower()) for dom in allowed_domains)


def quote_appears_in_pages(quote: str, pdf_pages: list[str]) -> bool:
    """Verify an evidence quote appears in extracted source text ignoring spacing differences."""
    norm_quote = _normalize_ws(quote)
    if not norm_quote:
        return False
    combined = _normalize_ws("\n".join(pdf_pages))
    return norm_quote in combined


def validate_job_record(
    job: JobRecord,
    allowed_domains: list[str],
    pdf_pages: list[str] | None = None,
    today: date | None = None,
) -> tuple[dict[str, FieldStatus], list[str]]:
    """Run code validation checks and return per-field OK/Check flags plus human-readable issues."""
    today = today or date.today()
    issues: list[str] = []
    status: dict[str, FieldStatus] = {}

    status["title"] = "OK" if job.title.strip() else "Check"
    if status["title"] == "Check":
        issues.append("Title is empty.")

    status["organization"] = "OK" if job.organization.strip() else "Check"
    if status["organization"] == "Check":
        issues.append("Organization is empty.")

    # Vacancies
    if job.vacancies is not None and job.vacancies < 0:
        status["vacancies"] = "Check"
        issues.append("Vacancies cannot be negative.")
    elif job.vacancies is None:
        status["vacancies"] = "Check"
        issues.append("Vacancies not filled (verify against PDF).")
    else:
        status["vacancies"] = "OK"

    # Qualification
    if not job.qualification.min_level and not job.qualification.degrees:
        status["qualification"] = "Check"
        issues.append("Qualification level or specific degree is missing.")
    else:
        status["qualification"] = "OK"

    # Age
    age_ok = True
    if job.age.min is not None and (job.age.min < 14 or job.age.min > 65):
        age_ok = False
        issues.append(f"Minimum age {job.age.min} looks out of range.")
    if job.age.max is not None and (job.age.max < 16 or job.age.max > 70):
        age_ok = False
        issues.append(f"Maximum age {job.age.max} looks out of range.")
    if job.age.min is not None and job.age.max is not None and job.age.min >= job.age.max:
        age_ok = False
        issues.append("Minimum age must be lower than maximum age.")
    if (
        job.age.min is None
        and job.age.max is None
        and not (job.age.born_from and job.age.born_to)
    ):
        age_ok = False
        issues.append("Age limits not entered yet.")
    status["age"] = "OK" if age_ok else "Check"

    # Fee
    fee_ok = True
    if job.fee:
        for cat, amt in job.fee.items():
            if amt < 0:
                fee_ok = False
                issues.append(f"Negative fee for {cat}.")
    status["fee"] = "OK" if fee_ok else "Check"

    # Dates
    dates_ok = True
    d_notif = parse_iso_date(job.dates.notification)
    d_start = parse_iso_date(job.dates.apply_start)
    d_last = parse_iso_date(job.dates.last_date)

    if job.dates.notification and not d_notif:
        dates_ok = False
        issues.append("Notification date must be YYYY-MM-DD.")
    if job.dates.apply_start and not d_start:
        dates_ok = False
        issues.append("Apply start date must be YYYY-MM-DD.")
    if not job.dates.last_date:
        dates_ok = False
        issues.append("Last date is missing.")
    elif not d_last:
        dates_ok = False
        issues.append("Last date must be YYYY-MM-DD.")
    else:
        if d_start and d_last < d_start:
            dates_ok = False
            issues.append("Last date cannot be before apply start date.")
        if d_last < today:
            dates_ok = False
            issues.append(f"Last date ({job.dates.last_date}) is already in the past.")
    status["last_date"] = "OK" if dates_ok else "Check"

    # Links
    for key, url in (
        ("apply_link", job.links.apply),
        ("notification_pdf", job.links.notification_pdf),
        ("website_link", job.links.website),
    ):
        if url is None:
            status[key] = "Check" if key in ("apply_link", "notification_pdf") else "OK"
            if key in ("apply_link", "notification_pdf"):
                issues.append(f"{key.replace('_', ' ').title()} is missing.")
        elif is_allowed_domain(url, allowed_domains):
            status[key] = "OK"
        else:
            status[key] = "Check"
            issues.append(f"Link {url} is outside allowed official domains.")

    # Evidence quote verification if source text pages are available
    if pdf_pages and job.evidence:
        for field_name, ev in job.evidence.items():
            if ev.quote and not quote_appears_in_pages(ev.quote, pdf_pages):
                status[field_name] = "Check"
                issues.append(
                    f"Evidence quote for '{field_name}' was not found in extracted source text."
                )

    return status, issues
