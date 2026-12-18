from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from scraper.models import (
    EmployerType,
    JobDates,
    JobField,
    JobGateRequirement,
    JobLinks,
    JobQualification,
    JobRecord,
    JobType,
    PendingReviewItem,
    PsuCategory,
    QualificationLevel,
)
from scraper.pipeline.config import (
    JOBS_DIR,
    PDF_CACHE_DIR,
    PENDING_DIR,
    REJECTED_DIR,
    ROOT_DIR,
    STATE_DIR,
    ensure_data_dirs,
    load_sources,
)
from scraper.pipeline.state import PipelineState, now_ist_iso
from scraper.pipeline.validate import validate_job_record

ADMIN_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = ADMIN_DIR / "templates"
STATIC_DIR = ADMIN_DIR / "static"

app = FastAPI(title="JobSetu Local Admin", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _safe_domain(url: str | None) -> str:
    if not url:
        return "local"
    parsed = urlparse(url)
    return parsed.netloc or "local"


def _safe_http_url(url: str | None) -> str | None:
    if not url:
        return None
    stripped = url.strip()
    if stripped.lower().startswith(("http://", "https://")):
        return stripped
    return None


def _load_pending_items(
    pending_dir: Path = PENDING_DIR,
    status_filter: str | None = None,
) -> list[PendingReviewItem]:
    if not pending_dir.exists():
        return []
    items: list[PendingReviewItem] = []
    for path in sorted(pending_dir.glob("*.json")):
        try:
            item = PendingReviewItem.model_validate(
                json.loads(path.read_text(encoding="utf-8"))
            )
            if status_filter is None or item.status == status_filter:
                items.append(item)
        except Exception:
            continue
    return sorted(items, key=lambda x: x.updated_at, reverse=True)


def _load_published_jobs(jobs_dir: Path = JOBS_DIR) -> list[JobRecord]:
    if not jobs_dir.exists():
        return []
    jobs: list[JobRecord] = []
    for path in sorted(jobs_dir.glob("*.json")):
        try:
            jobs.append(
                JobRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))
            )
        except Exception:
            continue
    return sorted(jobs, key=lambda j: j.published_at or j.id, reverse=True)


def _parse_csv(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_lines(raw: str) -> list[str]:
    return [line.strip() for line in raw.splitlines() if line.strip()]


def _parse_int_dict(raw: str) -> dict[str, int]:
    text = raw.strip()
    if not text:
        return {}
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Must be a JSON object, e.g. {\"OBC\": 3, \"SC\": 5}")
    result: dict[str, int] = {}
    for k, v in parsed.items():
        result[str(k)] = int(v)
    return result


def _git_changed_publish_files() -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "status", "--short", "data/jobs", "data/sources-status.json"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return []
        return [line for line in proc.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def _get_allowed_domains_for_source(source_id: str) -> list[str]:
    for src in load_sources():
        if src.id == source_id:
            return src.allowed_domains
    return []


def _get_last_run_label(state: PipelineState) -> str:
    if not state.runs:
        return "Scraper has not run yet"
    last = state.runs[-1]
    return f"Last run ({last.get('source_id', '?')}): {last.get('timestamp', '')} [{last.get('status', '')}]"


def _build_updated_job_from_form(
    base_job: JobRecord,
    form: dict[str, Any],
) -> JobRecord:
    vacancies_raw = str(form.get("vacancies") or "").strip()
    vacancies = int(vacancies_raw) if vacancies_raw else None

    min_level_raw = str(form.get("min_level") or "").strip()
    min_level: QualificationLevel | None = (
        min_level_raw if min_level_raw else None  # type: ignore[assignment]
    )

    age_min_raw = str(form.get("age_min") or "").strip()
    age_max_raw = str(form.get("age_max") or "").strip()
    relax_raw = str(form.get("relaxation_json") or "").strip()
    fee_raw = str(form.get("fee_json") or "").strip()

    psu_raw = str(form.get("psu_category") or "").strip()
    psu_cat: PsuCategory | None = psu_raw if psu_raw else None  # type: ignore[assignment]

    gate_required = str(form.get("gate_required") or "") == "on"
    gate_papers = _parse_csv(str(form.get("gate_papers") or ""))
    gate_years = [int(y) for y in _parse_csv(str(form.get("gate_years") or ""))]
    gate_obj = (
        JobGateRequirement(required=True, papers=gate_papers, years=gate_years)
        if gate_required
        else None
    )

    fields_raw = _parse_csv(str(form.get("fields") or ""))
    fields_typed: list[JobField] = fields_raw  # type: ignore[assignment]

    return JobRecord(
        id=base_job.id,
        slug=str(form.get("slug") or base_job.slug).strip(),
        title=str(form.get("title") or "").strip(),
        organization=str(form.get("organization") or "").strip(),
        source=base_job.source,
        employer_type=str(form.get("employer_type") or base_job.employer_type).strip(),  # type: ignore[arg-type]
        psu_category=psu_cat,
        job_type=str(form.get("job_type") or base_job.job_type).strip(),  # type: ignore[arg-type]
        fields=fields_typed,
        states=_parse_csv(str(form.get("states") or "")) or ["ALL"],
        vacancies=vacancies,
        qualification=JobQualification(
            min_level=min_level,
            degrees=_parse_csv(str(form.get("degrees") or "")),
            streams=_parse_csv(str(form.get("streams") or "")),
            extra=_parse_lines(str(form.get("extra_rules") or "")),
        ),
        qualification_text=str(form.get("qualification_text") or "").strip() or None,
        age={
            "min": int(age_min_raw) if age_min_raw else None,
            "max": int(age_max_raw) if age_max_raw else None,
            "as_on": str(form.get("age_as_on") or "").strip() or None,
            "born_from": str(form.get("born_from") or "").strip() or None,
            "born_to": str(form.get("born_to") or "").strip() or None,
            "relaxation": _parse_int_dict(relax_raw),
        },
        fee=_parse_int_dict(fee_raw) if fee_raw else None,
        pay=str(form.get("pay") or "").strip() or None,
        selection=_parse_csv(str(form.get("selection") or "")),
        gate=gate_obj,
        dates=JobDates(
            notification=str(form.get("dates_notification") or "").strip() or None,
            apply_start=str(form.get("dates_apply_start") or "").strip() or None,
            last_date=str(form.get("dates_last_date") or "").strip() or None,
            fee_last_date=str(form.get("dates_fee_last_date") or "").strip() or None,
            exams=base_job.dates.exams,
        ),
        how_to_apply=_parse_lines(str(form.get("how_to_apply") or "")),
        links=JobLinks(
            apply=str(form.get("apply_link") or "").strip() or None,
            notification_pdf=str(form.get("notification_pdf") or "").strip() or None,
            website=str(form.get("website_link") or "").strip() or None,
        ),
        evidence=base_job.evidence,
        source_hash=base_job.source_hash,
        published_at=base_job.published_at,
        updated_at=now_ist_iso(),
        last_checked_at=now_ist_iso(),
        is_sample=False,
    )


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    tab: str = "pending",
    id: str | None = None,
    msg: str | None = None,
    err: str | None = None,
    publish_preview: int = 0,
):
    ensure_data_dirs()
    state = PipelineState()
    valid_tabs = {"pending", "needs_fixing", "published", "sources", "logs"}
    active_tab = tab if tab in valid_tabs else "pending"

    pending_items = _load_pending_items(PENDING_DIR, status_filter="pending")
    fixing_items = _load_pending_items(PENDING_DIR, status_filter="needs_fixing")
    published_jobs = _load_published_jobs(JOBS_DIR)
    sources = load_sources()
    runs = list(reversed(state.runs[-100:]))

    selected_pending: PendingReviewItem | None = None
    selected_published: JobRecord | None = None

    if active_tab == "pending" and pending_items:
        selected_pending = next((x for x in pending_items if x.job.id == id), pending_items[0])
    elif active_tab == "needs_fixing" and fixing_items:
        selected_pending = next((x for x in fixing_items if x.job.id == id), fixing_items[0])
    elif active_tab == "published" and published_jobs:
        selected_published = next((x for x in published_jobs if x.id == id), published_jobs[0])

    changed_files = _git_changed_publish_files()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_tab": active_tab,
            "pending_items": pending_items,
            "fixing_items": fixing_items,
            "published_jobs": published_jobs,
            "selected_pending": selected_pending,
            "selected_published": selected_published,
            "sources": sources,
            "runs": runs,
            "last_run_label": _get_last_run_label(state),
            "changed_files": changed_files,
            "publish_preview": bool(publish_preview),
            "msg": msg,
            "err": err,
            "safe_domain": _safe_domain,
            "safe_http_url": _safe_http_url,
            "json_dumps": lambda v: json.dumps(v, indent=2, ensure_ascii=False),
        },
    )


@app.get("/api/pdf/{filename}")
def serve_cached_pdf(filename: str):
    safe_name = Path(filename).name
    target = (PDF_CACHE_DIR / safe_name).resolve()
    if not target.exists() or target.parent != PDF_CACHE_DIR.resolve():
        raise HTTPException(status_code=404, detail="Cached PDF not found")
    return FileResponse(str(target), media_type="application/pdf", filename=safe_name)


def process_pending_action(
    item_id: str,
    action: str,
    form_data: dict[str, Any],
) -> RedirectResponse:
    ensure_data_dirs()
    pending_path = PENDING_DIR / f"{Path(item_id).name}.json"
    if not pending_path.exists():
        return RedirectResponse("/?tab=pending&err=Pending+item+not+found", status_code=303)

    item = PendingReviewItem.model_validate(json.loads(pending_path.read_text(encoding="utf-8")))
    state = PipelineState()
    now_iso = now_ist_iso()

    if action == "reject":
        item.status = "rejected"
        item.updated_at = now_iso
        REJECTED_DIR.mkdir(parents=True, exist_ok=True)
        (REJECTED_DIR / pending_path.name).write_text(
            item.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        pending_path.unlink(missing_ok=True)
        seen_url = item.job.links.notification_pdf or item.notice_page_url or item.job.links.website
        if seen_url:
            state.mark_seen(
                seen_url,
                source_hash=item.job.source_hash,
                status="rejected",
                job_id=item.job.id,
                source_id=item.job.source,
                advertisement_no=item.advertisement_no,
            )
            state.save()
        return RedirectResponse("/?tab=pending&msg=Item+rejected+and+blocked+unless+source+changes", status_code=303)

    try:
        updated_job = _build_updated_job_from_form(item.job, form_data)
    except Exception as exc:
        return RedirectResponse(
            f"/?tab={item.status}&id={item.job.id}&err=Invalid+input:+{str(exc).replace(' ', '+')}",
            status_code=303,
        )

    allowed_domains = _get_allowed_domains_for_source(updated_job.source)
    field_status, issues = validate_job_record(
        updated_job, allowed_domains=allowed_domains, pdf_pages=item.pdf_pages
    )

    if action in ("save_draft", "needs_fixing"):
        item.job = updated_job
        item.field_status = field_status
        item.validation_issues = issues
        item.review_notes = str(form_data.get("review_notes") or "").strip()
        item.status = "needs_fixing" if action == "needs_fixing" else item.status
        item.updated_at = now_iso
        pending_path.write_text(item.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return RedirectResponse(
            f"/?tab={item.status}&id={item.job.id}&msg=Draft+saved",
            status_code=303,
        )

    if action == "approve":
        if issues:
            # Save edits and explain remaining validation items clearly if still flagged
            item.job = updated_job
            item.field_status = field_status
            item.validation_issues = issues
            item.status = "needs_fixing"
            item.updated_at = now_iso
            pending_path.write_text(item.model_dump_json(indent=2) + "\n", encoding="utf-8")
            return RedirectResponse(
                f"/?tab=needs_fixing&id={item.job.id}&err=Please+resolve+flagged+Check+fields+before+approving",
                status_code=303,
            )

        target_id = item.target_job_id or updated_job.id
        updated_job.id = target_id
        if not updated_job.published_at:
            updated_job.published_at = now_iso
        updated_job.updated_at = now_iso
        updated_job.is_sample = False

        job_out = JOBS_DIR / f"{Path(target_id).name}.json"
        job_out.write_text(updated_job.model_dump_json(indent=2) + "\n", encoding="utf-8")
        pending_path.unlink(missing_ok=True)

        seen_url = updated_job.links.notification_pdf or item.notice_page_url or updated_job.links.website
        if seen_url:
            state.mark_seen(
                seen_url,
                source_hash=updated_job.source_hash,
                status="approved",
                job_id=target_id,
                source_id=updated_job.source,
                advertisement_no=item.advertisement_no,
            )
            state.save()

        return RedirectResponse(
            f"/?tab=published&id={target_id}&msg=Approved+and+moved+to+data/jobs",
            status_code=303,
        )

    return RedirectResponse("/?tab=pending&err=Unknown+action", status_code=303)


@app.post("/pending/{item_id}")
async def handle_pending_action(
    request: Request,
    item_id: str,
    action: str = Form(...),
):
    form_data = dict(await request.form())
    return process_pending_action(item_id=item_id, action=action, form_data=form_data)


@app.post("/publish")
def publish_changes():
    changed = _git_changed_publish_files()
    if not changed:
        return RedirectResponse("/?tab=published&msg=No+approved+changes+to+publish", status_code=303)

    add_proc = subprocess.run(
        ["git", "add", "data/jobs", "data/sources-status.json"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if add_proc.returncode != 0:
        err_msg = (add_proc.stderr or "git add failed").strip()[:160]
        return RedirectResponse(f"/?tab=published&publish_preview=1&err={err_msg}", status_code=303)

    commit_proc = subprocess.run(
        ["git", "commit", "-m", "Publish approved JobSetu updates"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if commit_proc.returncode != 0:
        err_msg = (commit_proc.stderr or commit_proc.stdout or "git commit failed").strip()[:160]
        return RedirectResponse(f"/?tab=published&publish_preview=1&err={err_msg}", status_code=303)

    push_proc = subprocess.run(
        ["git", "push"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if push_proc.returncode != 0:
        err_msg = (push_proc.stderr or "Committed locally, git push failed (configure remote)").strip()[:160]
        return RedirectResponse(f"/?tab=published&err={err_msg}", status_code=303)

    return RedirectResponse("/?tab=published&msg=Published+and+pushed+to+GitHub", status_code=303)
