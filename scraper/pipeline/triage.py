from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from scraper.models import JobRecord, PendingReviewItem, RawNotice

# English & Hindi keywords for non-recruitment notices to skip before AI (Section 5 step 2)
NON_RECRUITMENT_KEYWORDS = (
    "result",
    "final result",
    "written result",
    "merit list",
    "cut off",
    "cutoff",
    "cut-off",
    "admit card",
    "e-admit",
    "call letter",
    "hall ticket",
    "answer key",
    "model answer",
    "provisional key",
    "scorecard",
    "score card",
    "marks information",
    "marks of",
    "interview schedule",
    "rejected list",
    "shortlisted candidates",
    "shortlisting of candidates",
    "tentative answer key",
    "response sheet",
    "city of examination",
    "admission certificate",
    "debarred",
    "provisional allotment",
    "reserve list",
    "scores of",
    "uploading documents",
    "uploading of documents",
    "tender",
    "identity verification",
    "tentative vacancy",
    "tentative vacancies",
    "final vacancy",
    "final vacancies",
    "change in pet",
    "rescheduling of",
    "re-exam",
    "advisory for candidates",
    "calling options",
    "परिणाम",
    "अंतिम परिणाम",
    "चयन परिणाम",
    "चयन सूची",
    "मेरिट सूची",
    "शार्टलिस्ट",
    "शॉर्टलिस्ट",
    "प्रवेश पत्र",
    "ई-प्रवेश पत्र",
    "उत्तर कुंजी",
    "प्राप्तांक",
    "अंक",
    "अभिलेख परीक्षण",
    "साक्षात्कार पत्र",
)

# Recruitment keywords that override ambiguous matches only when paired with clear hiring terms
RECRUITMENT_KEEP_KEYWORDS = (
    "advertisement",
    "recruitment",
    "vacancy",
    "vacancies",
    "online application",
    "apply online",
    "corrigendum",
    "extension",
    "भर्ती",
    "विज्ञापन",
    "रिक्ति",
)

CORRIGENDUM_KEYWORDS = (
    "corrigendum",
    "addendum",
    "erratum",
    "date extended",
    "last date extended",
    "extension of",
    "extended",
    "rescheduled",
    "cancellation",
    "cancelled",
    "canceled",
    "withdrawn",
    "शुद्धिपत्र",
    "संशोधन",
    "तिथि विस्तार",
    "अंतिम तिथि",
    "निरस्त",
    "रद्द",
)


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def should_skip_non_recruitment(title: str) -> tuple[bool, str | None]:
    """Return (True, reason) if notice title indicates result/admit card/answer key/marks."""
    lowered = title.lower()
    # Never skip corrigenda or explicit extensions/cancellations even if they mention exam terms
    if any(kw in lowered for kw in CORRIGENDUM_KEYWORDS):
        return False, None

    matched_skip = [kw for kw in NON_RECRUITMENT_KEYWORDS if kw in lowered]
    if not matched_skip:
        return False, None

    # Allow if it explicitly says recruitment/advertisement/vacancy AND doesn't say admit card / answer key / result
    hard_skip = (
        "admit card",
        "e-admit",
        "call letter",
        "answer key",
        "response sheet",
        "result",
        "scorecard",
        "score card",
        "scores of",
        "provisional allotment",
        "reserve list",
        "tender",
        "shortlisting of",
        "shortlisted",
        "city of examination",
        "admission certificate",
        "identity verification",
        "uploading documents",
        "uploading of documents",
        "tentative vacancy",
        "tentative vacancies",
        "final vacancy",
        "final vacancies",
        "प्रवेश पत्र",
        "उत्तर कुंजी",
        "परिणाम",
        "शार्टलिस्ट",
        "शॉर्टलिस्ट",
    )
    if any(kw in lowered for kw in hard_skip):
        return True, f"Non-recruitment notice ({matched_skip[0]})"

    if any(kw in lowered for kw in RECRUITMENT_KEEP_KEYWORDS):
        return False, None

    return True, f"Non-recruitment notice ({matched_skip[0]})"


def detect_update_kind(
    notice: RawNotice,
) -> Literal["new", "update", "corrigendum", "cancellation"]:
    lowered = notice.title.lower()
    if any(k in lowered for k in ("cancel", "withdrawn", "निरस्त", "रद्द")):
        return "cancellation"
    if notice.is_corrigendum or any(
        k in lowered for k in ("corrigendum", "addendum", "erratum", "शुद्धिपत्र", "संशोधन")
    ):
        return "corrigendum"
    if any(k in lowered for k in ("extension", "extended", "date extended", "तिथि विस्तार")):
        return "update"
    return "new"


def _token_set(text: str) -> set[str]:
    stop = {"the", "of", "and", "for", "examination", "exam", "recruitment", "no", "upsc"}
    return {t for t in normalize_text(text).split() if len(t) > 1 and t not in stop}


def make_dedupe_key(
    organization: str,
    advertisement_no: str | None,
    post_name: str,
    last_date: str | None,
) -> str:
    """Create canonical deduplication key from org, advt no, post name, and last date."""
    parts = [
        normalize_text(organization),
        normalize_text(advertisement_no or ""),
        normalize_text(post_name),
        (last_date or "").strip(),
    ]
    return "|".join(parts)


def find_matching_existing_job(
    notice: RawNotice,
    jobs_dir: Path,
    pending_dir: Path,
) -> tuple[JobRecord | None, str | None]:
    """Find an existing published or pending job matching this notice/corrigendum."""
    candidates: list[tuple[JobRecord, str | None]] = []

    if jobs_dir.exists():
        for path in sorted(jobs_dir.glob("*.json")):
            try:
                job = JobRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))
                candidates.append((job, None))
            except Exception:
                continue

    if pending_dir.exists():
        for path in sorted(pending_dir.glob("*.json")):
            try:
                pending = PendingReviewItem.model_validate(
                    json.loads(path.read_text(encoding="utf-8"))
                )
                candidates.append((pending.job, pending.advertisement_no))
            except Exception:
                continue

    notice_tokens = _token_set(notice.title)
    notice_advt = normalize_text(notice.advertisement_no or "")
    notice_key = make_dedupe_key(
        notice.organization or notice.source_id,
        notice.advertisement_no,
        notice.title,
        notice.last_date_hint,
    )

    for job, advt_no in candidates:
        if job.source != notice.source_id:
            continue

        existing_key = make_dedupe_key(
            job.organization,
            advt_no,
            job.title,
            job.dates.last_date,
        )
        if notice_key == existing_key:
            return job, job.id

        if notice_advt and advt_no and notice_advt == normalize_text(advt_no):
            return job, job.id

        if notice.notice_page_url and job.links.website == notice.notice_page_url:
            return job, job.id

        if notice.pdf_url and job.links.notification_pdf == notice.pdf_url:
            return job, job.id

        job_tokens = _token_set(job.title)
        if notice_tokens and job_tokens:
            overlap = len(notice_tokens & job_tokens) / max(len(job_tokens), 1)
            if overlap >= 0.75:
                return job, job.id

    return None, None
