from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from scraper.models import (
    JobDates,
    JobLinks,
    JobRecord,
    PendingReviewItem,
    RawNotice,
    SourceConfig,
    SourceRunLog,
)
from scraper.pipeline.config import (
    JOBS_DIR,
    PDF_CACHE_DIR,
    PENDING_DIR,
    STATE_DIR,
    ensure_data_dirs,
    load_sources,
    update_sources_status_file,
)
from scraper.pipeline.env import load_dotenv
from scraper.pipeline.extractor import GroqExtractor, extracted_post_to_job_record
from scraper.pipeline.local_extractor import extract_local_from_pages
from scraper.pipeline.http import BlockedError, PoliteHttpClient
from scraper.pipeline.pdf_reader import extract_pdf_pages
from scraper.pipeline.rate_limiter import QuotaExhaustedError
from scraper.pipeline.state import PipelineState, now_ist_iso
from scraper.pipeline.triage import (
    detect_update_kind,
    find_matching_existing_job,
    make_dedupe_key,
    should_skip_non_recruitment,
)
from scraper.pipeline.validate import parse_iso_date, validate_job_record
from scraper.sources.careers import collect_careers_page_notices
from scraper.sources.ibps import collect_ibps_notices
from scraper.sources.rrb import collect_rrb_notices
from scraper.sources.ssc import collect_ssc_notices
from scraper.sources.upsc import collect_upsc_notices
from scraper.sources.upsssc import collect_upsssc_notices

SourceCollector = Callable[[PoliteHttpClient, SourceConfig], list[RawNotice]]

ADAPTERS: dict[str, SourceCollector] = {
    "upsc": collect_upsc_notices,
    "ssc": collect_ssc_notices,
    "ibps": collect_ibps_notices,
    "rrb": collect_rrb_notices,
    "upsssc": collect_upsssc_notices,
    "careers": collect_careers_page_notices,
}


def get_collector_for_source(source: SourceConfig) -> SourceCollector | None:
    if source.id in ADAPTERS:
        return ADAPTERS[source.id]
    return ADAPTERS.get(source.adapter)


def is_notice_open_for_initial_enable(
    notice: RawNotice,
    today: date | None = None,
) -> bool:
    """Section 13: when a source is first enabled, process only open/recent notices to save Groq quota."""
    today = today or date.today()
    last_d = parse_iso_date(notice.last_date_hint)
    if last_d is not None:
        return last_d >= today
    notice_d = parse_iso_date(notice.notice_date)
    if notice_d is not None:
        return notice_d >= (today - timedelta(days=45))
    return True


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:72] or "recruitment-notice"


def build_item_id(source_id: str, title: str, url_or_hash: str) -> str:
    short_hash = hashlib.sha256(url_or_hash.encode("utf-8")).hexdigest()[:6]
    slug_part = slugify(title)[:40]
    return f"{source_id}-{slug_part}-{short_hash}"


def _build_draft_job(
    notice: RawNotice,
    source: SourceConfig,
    source_hash: str,
    item_id: str,
    now_iso: str,
) -> JobRecord:
    default_fields = (
        notice.fields_hint
        or source.default_fields
        or (["PSU"] if source.psu_category else ["UPSC"])
    )
    return JobRecord(
        id=item_id,
        slug=slugify(f"{notice.source_id}-{notice.title}"),
        title=notice.title,
        organization=notice.organization or source.name,
        source=source.id,
        employer_type=source.employer_type,
        psu_category=source.psu_category,
        job_type="regular",
        fields=default_fields,
        states=["ALL"],
        dates=JobDates(
            notification=notice.notice_date,
            last_date=notice.last_date_hint,
        ),
        links=JobLinks(
            apply=notice.apply_url,
            notification_pdf=notice.pdf_url,
            website=notice.website_url or notice.notice_page_url,
        ),
        source_hash=source_hash,
        last_checked_at=now_iso,
        is_sample=False,
    )


def _load_existing_dedupe_keys(jobs_dir: Path, pending_dir: Path) -> set[str]:
    keys: set[str] = set()
    if jobs_dir.exists():
        for path in jobs_dir.glob("*.json"):
            try:
                job = JobRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))
                if job.is_sample:
                    continue
                keys.add(make_dedupe_key(job.organization, None, job.title, job.dates.last_date))
            except Exception:
                continue
    if pending_dir.exists():
        for path in pending_dir.glob("*.json"):
            try:
                item = PendingReviewItem.model_validate(json.loads(path.read_text(encoding="utf-8")))
                keys.add(
                    make_dedupe_key(
                        item.job.organization,
                        item.advertisement_no,
                        item.job.title,
                        item.job.dates.last_date,
                    )
                )
            except Exception:
                continue
    return keys


def process_notice(
    notice: RawNotice,
    source: SourceConfig,
    client: PoliteHttpClient,
    state: PipelineState,
    pending_dir: Path = PENDING_DIR,
    jobs_dir: Path = JOBS_DIR,
    pdf_cache_dir: Path = PDF_CACHE_DIR,
    extractor: GroqExtractor | None = None,
) -> str:
    """Process one notice into data/pending/. Returns 'skipped', 'new', or 'updated'."""
    skip, _reason = should_skip_non_recruitment(notice.title)
    if skip:
        state.clear_deferred_notice(notice)
        return "skipped"

    target_url = notice.pdf_url or notice.notice_page_url
    pdf_pages: list[str] = []
    ocr_pages: list[int] = []
    local_pdf_rel: str | None = None

    if notice.pdf_url:
        pdf_bytes, source_hash = client.fetch_bytes(notice.pdf_url)
        if state.is_unchanged(target_url, source_hash):
            state.clear_deferred_notice(notice)
            return "skipped"

        pdf_cache_dir.mkdir(parents=True, exist_ok=True)
        pdf_filename = f"{source.id}-{source_hash[:16]}.pdf"
        local_pdf_path = pdf_cache_dir / pdf_filename
        local_pdf_path.write_bytes(pdf_bytes)
        local_pdf_rel = pdf_filename

        pdf_result = extract_pdf_pages(pdf_bytes)
        pdf_pages = pdf_result.pages
        ocr_pages = pdf_result.ocr_pages
    else:
        html_text = client.fetch_text(notice.notice_page_url)
        source_hash = hashlib.sha256(html_text.encode("utf-8")).hexdigest()
        if state.is_unchanged(target_url, source_hash):
            state.clear_deferred_notice(notice)
            return "skipped"

    if state.is_rejected_with_hash(target_url, source_hash):
        state.clear_deferred_notice(notice)
        return "skipped"

    update_kind = detect_update_kind(notice)
    existing_job, existing_job_id = find_matching_existing_job(
        notice, jobs_dir=jobs_dir, pending_dir=pending_dir
    )

    now_iso = now_ist_iso()

    # AI extraction (optional Stage 4) or fast offline deterministic PDF extraction (no API/quota limit)
    extracted_posts = []
    if extractor and extractor.is_configured and pdf_pages:
        try:
            extracted_posts = extractor.extract_from_pages(
                pdf_pages,
                notice_title=notice.title,
                organization=notice.organization or source.name,
            )
        except QuotaExhaustedError as exc:
            state.defer_notice(notice, str(exc))
            raise
        except Exception as exc:
            state.defer_notice(notice, f"Groq extraction error: {exc}")
            raise
    elif pdf_pages:
        extracted_posts = extract_local_from_pages(
            pdf_pages,
            notice_title=notice.title,
            organization=notice.organization or source.name,
            default_fields=notice.fields_hint or source.default_fields,
        )

    if update_kind in ("corrigendum", "update", "cancellation") and existing_job:
        item_id = f"{existing_job.id}-update-{source_hash[:6]}"
        updated_job = existing_job.model_copy(deep=True)
        if extracted_posts:
            updated_job = extracted_post_to_job_record(extracted_posts[0], updated_job)
        if notice.last_date_hint:
            updated_job.dates.last_date = notice.last_date_hint
        if notice.pdf_url:
            updated_job.links.notification_pdf = notice.pdf_url
        updated_job.source_hash = source_hash
        updated_job.last_checked_at = now_iso

        field_status, issues = validate_job_record(
            updated_job, source.allowed_domains, pdf_pages=pdf_pages
        )
        pending_item = PendingReviewItem(
            job=updated_job,
            status="pending",
            update_type=update_kind,
            target_job_id=existing_job_id,
            previous_job=existing_job,
            advertisement_no=notice.advertisement_no,
            notice_page_url=notice.notice_page_url,
            local_pdf_path=local_pdf_rel,
            pdf_pages=pdf_pages,
            ocr_pages=ocr_pages,
            field_status=field_status,
            validation_issues=issues,
            review_notes=(
                f"Detected {update_kind}: {notice.title}. Compare old vs new values before approving."
            ),
            created_at=now_iso,
            updated_at=now_iso,
        )
        pending_dir.mkdir(parents=True, exist_ok=True)
        out_path = pending_dir / f"{item_id}.json"
        out_path.write_text(
            pending_item.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        state.mark_seen(
            target_url,
            source_hash=source_hash,
            status="pending",
            job_id=item_id,
            source_id=source.id,
            advertisement_no=notice.advertisement_no,
        )
        state.clear_deferred_notice(notice)
        return "updated"

    # Regular new notice: deduplicate against existing non-sample jobs and pending items
    dedupe_key = make_dedupe_key(
        notice.organization or source.name,
        notice.advertisement_no,
        notice.title,
        notice.last_date_hint,
    )
    existing_keys = _load_existing_dedupe_keys(jobs_dir, pending_dir)
    if dedupe_key in existing_keys:
        state.mark_seen(
            target_url,
            source_hash=source_hash,
            status="duplicate",
            job_id=existing_job_id or "",
            source_id=source.id,
            advertisement_no=notice.advertisement_no,
        )
        state.clear_deferred_notice(notice)
        return "skipped"

    base_id = build_item_id(source.id, notice.title, f"{target_url}:{source_hash}")
    base_job = _build_draft_job(notice, source, source_hash, base_id, now_iso)

    if extracted_posts:
        job_records = [
            extracted_post_to_job_record(
                post,
                base_job,
                post_index=idx,
                total_posts=len(extracted_posts),
            )
            for idx, post in enumerate(extracted_posts)
        ]
    else:
        job_records = [base_job]

    pending_dir.mkdir(parents=True, exist_ok=True)
    for draft_job in job_records:
        if notice.last_date_hint:
            hint_d = parse_iso_date(notice.last_date_hint)
            cur_d = parse_iso_date(draft_job.dates.last_date)
            if hint_d and (not cur_d or hint_d > cur_d):
                draft_job.dates.last_date = notice.last_date_hint
        field_status, issues = validate_job_record(
            draft_job, source.allowed_domains, pdf_pages=pdf_pages
        )
        pending_item = PendingReviewItem(
            job=draft_job,
            status="pending",
            update_type="new",
            advertisement_no=notice.advertisement_no,
            notice_page_url=notice.notice_page_url,
            local_pdf_path=local_pdf_rel,
            pdf_pages=pdf_pages,
            ocr_pages=ocr_pages,
            field_status=field_status,
            validation_issues=issues,
            created_at=now_iso,
            updated_at=now_iso,
        )
        out_path = pending_dir / f"{draft_job.id}.json"
        out_path.write_text(
            pending_item.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

    state.mark_seen(
        target_url,
        source_hash=source_hash,
        status="pending",
        job_id=job_records[0].id,
        source_id=source.id,
        advertisement_no=notice.advertisement_no,
    )
    state.clear_deferred_notice(notice)
    return "new"


def run_pipeline(
    source_filter: str | None = None,
    client: PoliteHttpClient | None = None,
    pending_dir: Path = PENDING_DIR,
    jobs_dir: Path = JOBS_DIR,
    state_dir: Path = STATE_DIR,
    pdf_cache_dir: Path = PDF_CACHE_DIR,
    extractor: GroqExtractor | None = None,
    use_ai: bool = True,
) -> list[SourceRunLog]:
    """Run enabled sources, carrying unfinished notices across quota/failure runs without losing any."""
    load_dotenv()
    ensure_data_dirs()
    sources = load_sources()
    state = PipelineState(state_dir=state_dir)
    http_client = client or PoliteHttpClient()

    groq_enabled = os.environ.get("GROQ_ENABLED", "true").strip().lower() not in (
        "false",
        "0",
        "no",
        "off",
    )
    active_extractor: GroqExtractor | None = None
    if extractor is not None:
        active_extractor = extractor if extractor.is_configured else None
    elif use_ai and groq_enabled:
        candidate_extractor = GroqExtractor()
        if candidate_extractor.is_configured:
            active_extractor = candidate_extractor

    logs: list[SourceRunLog] = []
    last_checked_map: dict[str, str] = {}
    status_map: dict[str, str] = {}

    for source in sources:
        if source_filter and source.id != source_filter:
            continue
        if not source.enabled and not source_filter:
            continue

        collector = get_collector_for_source(source)
        if not collector:
            continue

        ts = now_ist_iso()
        log = SourceRunLog(source_id=source.id, timestamp=ts)
        quota_paused = False
        first_run = state.is_first_run_for_source(source.id)

        try:
            deferred_list = state.get_deferred_notices(source.id)
            fresh_notices = collector(http_client, source)
            log.found = len(fresh_notices)

            if first_run:
                fresh_notices = [
                    n for n in fresh_notices if is_notice_open_for_initial_enable(n)
                ]

            combined: list[RawNotice] = []
            seen_urls: set[str] = set()
            for item in deferred_list + fresh_notices:
                key = item.pdf_url or item.notice_page_url
                if key in seen_urls:
                    continue
                seen_urls.add(key)
                combined.append(item)

            for idx, notice in enumerate(combined):
                if quota_paused:
                    state.defer_notice(notice, "Deferred after earlier Groq quota limit")
                    continue

                try:
                    outcome = process_notice(
                        notice,
                        source=source,
                        client=http_client,
                        state=state,
                        pending_dir=pending_dir,
                        jobs_dir=jobs_dir,
                        pdf_cache_dir=pdf_cache_dir,
                        extractor=active_extractor,
                    )
                    if outcome == "new":
                        log.new += 1
                    elif outcome == "updated":
                        log.updated += 1
                    else:
                        log.skipped += 1
                except QuotaExhaustedError as exc:
                    quota_paused = True
                    log.failed += 1
                    log.error = f"Groq quota paused (carried to next run): {exc}"
                    for remaining_notice in combined[idx + 1 :]:
                        state.defer_notice(remaining_notice, "Deferred after Groq quota limit")
                except BlockedError as exc:
                    log.failed += 1
                    log.error = str(exc)
                except Exception as exc:
                    log.failed += 1
                    log.error = f"Notice deferred ({notice.title[:60]}): {exc}"
        except BlockedError as exc:
            log.status = "error"
            log.error = str(exc)
        except Exception as exc:
            log.status = "error"
            log.error = str(exc)

        recorded = state.record_run(log)
        logs.append(recorded)
        last_checked_map[source.id] = ts
        status_map[source.id] = (
            "Active"
            if recorded.status == "ok"
            else f"Needs check ({recorded.status})"
        )

    state.save()
    update_sources_status_file(sources, last_checked_map, status_map)
    return logs
