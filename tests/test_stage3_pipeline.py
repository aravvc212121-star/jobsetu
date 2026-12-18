from __future__ import annotations

import hashlib
import io
import json
from datetime import date, timedelta
from pathlib import Path

import pymupdf
import pytest
from PIL import Image, ImageDraw
from starlette.requests import Request

from admin.app import dashboard, process_pending_action, serve_cached_pdf
from scraper.models import (
    JobDates,
    JobLinks,
    JobQualification,
    JobRecord,
    PendingReviewItem,
    RawNotice,
    SourceConfig,
    SourceRunLog,
)
from scraper.pipeline.http import BlockedError, PoliteHttpClient
from scraper.pipeline.pdf_reader import configure_tesseract, extract_pdf_pages
from scraper.pipeline.runner import process_notice, run_pipeline
from scraper.pipeline.state import PipelineState
from scraper.pipeline.triage import make_dedupe_key, should_skip_non_recruitment
from scraper.pipeline.validate import quote_appears_in_pages, validate_job_record
from scraper.sources.upsc import (
    parse_active_examinations_html,
    parse_advertisements_html,
    parse_exam_detail_html,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "upsc"


def _make_sample_pdf_bytes(include_scanned_page: bool = True) -> bytes:
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text(
        (72, 72),
        (
            "UNION PUBLIC SERVICE COMMISSION\n"
            "Examination Notice No. 04/2027-CDS-I\n"
            "Combined Defence Services Examination (I), 2027\n"
            "Last Date for Submission of Applications: 22 December 2026\n"
            "Vacancies: 457\n"
            "Educational Qualification: Degree of a recognised University.\n"
            "Age Limits: Born not earlier than 2nd January 2003 and not later than 1st January 2009.\n"
            "Fee: Rs. 200 (Exempted for Female/SC/ST candidates).\n"
        ),
        fontsize=11,
    )

    if include_scanned_page:
        # Render an image-only page with large crisp text so PyMuPDF extracts 0 chars and triggers OCR
        img = Image.new("RGB", (1200, 500), "white")
        draw = ImageDraw.Draw(img)
        draw.text(
            (40, 60),
            "SELECTION PROCEDURE: WRITTEN EXAM AND SSB INTERVIEW 2027",
            fill="black",
        )
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        page2 = doc.new_page()
        page2.insert_image(pymupdf.Rect(36, 72, 560, 280), stream=buf.getvalue())

    out = doc.tobytes()
    doc.close()
    return out


class FakeHttpClient(PoliteHttpClient):
    """Offline HTTP client serving saved HTML/PDF bytes without network calls."""

    def __init__(self, responses: dict[str, bytes | str]) -> None:
        super().__init__(min_delay_seconds=3.0)
        self.responses = responses
        self.requested_urls: list[str] = []

    def can_fetch(self, url: str) -> bool:
        return True

    def fetch_text(self, url: str) -> str:
        self.requested_urls.append(url)
        val = self.responses[url]
        return val.decode("utf-8") if isinstance(val, bytes) else val

    def fetch_bytes(self, url: str) -> tuple[bytes, str]:
        self.requested_urls.append(url)
        raw = self.responses[url]
        data = raw.encode("utf-8") if isinstance(raw, str) else raw
        return data, hashlib.sha256(data).hexdigest()


def test_upsc_saved_html_fixtures_parse_accurately() -> None:
    active_html = (FIXTURES_DIR / "active-examinations.html").read_text(encoding="utf-8")
    exams = parse_active_examinations_html(active_html, today=date(2026, 12, 18))
    ids = {e["id"] for e in exams}
    assert "combined-defence-services-examination-i-2027" in ids
    assert "cbi-dsp-ldce-3" in ids
    # Past deadlines must be filtered out when include_closed=False
    assert "cisf-acexe-ldce-2027" not in ids

    cds_html = (FIXTURES_DIR / "exam-detail-cds.html").read_text(encoding="utf-8")
    cds_notices = parse_exam_detail_html(
        cds_html,
        "https://www.upsc.gov.in/active-examinations/combined-defence-services-examination-i-2027/",
    )
    assert len(cds_notices) == 1
    cds = cds_notices[0]
    assert cds.advertisement_no == "04/2027"
    assert cds.last_date_hint == "2026-12-22"
    assert cds.apply_url == "https://upsconline.nic.in/"
    assert cds.pdf_url == "https://www.upsc.gov.in/uploads/2026/09/Notif-CDSE-I-27-Engl-02122027.pdf"

    ads_html = (FIXTURES_DIR / "advertisements.html").read_text(encoding="utf-8")
    ads = parse_advertisements_html(ads_html, today=date(2026, 12, 18))
    assert len(ads) == 2
    assert ads[0].advertisement_no == "15 - 2026"
    assert ads[0].pdf_url == "https://www.upsc.gov.in/uploads/2026/12/AdvtNo-15-2026-Engl-111226.pdf"


def test_non_recruitment_triage_english_and_hindi() -> None:
    assert should_skip_non_recruitment("Final Result of Civil Services Exam 2026")[0] is True
    assert should_skip_non_recruitment("Download e-Admit Card for NDA")[0] is True
    assert should_skip_non_recruitment("Provisional Answer Key - CAPF")[0] is True
    assert should_skip_non_recruitment("अंतिम परिणाम घोषित 2026")[0] is True
    assert should_skip_non_recruitment("प्रवेश पत्र डाउनलोड करें")[0] is True
    assert should_skip_non_recruitment("उत्तर कुंजी जारी")[0] is True

    # Recruitment notices and corrigenda must be kept
    assert should_skip_non_recruitment("Advertisement No. 15 - 2026")[0] is False
    assert should_skip_non_recruitment("Corrigendum: Last date extended for CDS")[0] is False
    assert should_skip_non_recruitment("भर्ती विज्ञापन संख्या 04/2026")[0] is False
    assert should_skip_non_recruitment("शुद्धिपत्र - अंतिम तिथि विस्तार")[0] is False


def test_pdf_reader_extracts_text_and_runs_ocr_on_scanned_page() -> None:
    pdf_bytes = _make_sample_pdf_bytes(include_scanned_page=True)
    result = extract_pdf_pages(pdf_bytes)
    assert len(result.pages) == 2
    assert "Combined Defence Services Examination" in result.pages[0]
    assert 1 not in result.ocr_pages
    assert 2 in result.ocr_pages
    if configure_tesseract():
        assert "SELECTION" in result.pages[1].upper() or "INTERVIEW" in result.pages[1].upper()


def test_validation_checks_quotes_dates_age_fees_and_domains() -> None:
    future_last = (date.today() + timedelta(days=20)).isoformat()
    future_start = date.today().isoformat()
    job = JobRecord(
        id="upsc-test-1",
        slug="upsc-test-1",
        title="Test Post",
        organization="UPSC",
        source="upsc",
        vacancies=50,
        qualification=JobQualification(min_level="graduate"),
        age={"min": 21, "max": 30},
        fee={"General": 200},
        dates=JobDates(apply_start=future_start, last_date=future_last),
        links=JobLinks(
            apply="https://upsconline.nic.in/",
            notification_pdf="https://www.upsc.gov.in/uploads/test.pdf",
            website="https://www.upsc.gov.in/",
        ),
        evidence={"last_date": {"quote": "Last Date for   Submission", "page": 1}},
    )
    pages = ["Last Date\nfor Submission of Applications: 22 Dec 2026"]
    assert quote_appears_in_pages("Last Date for   Submission", pages) is True

    status, issues = validate_job_record(
        job,
        allowed_domains=["upsc.gov.in", "upsconline.nic.in"],
        pdf_pages=pages,
    )
    assert issues == []
    assert all(val == "OK" for val in status.values())

    # Break domain, age, dates, and quote -> flagged Check
    bad_job = job.model_copy(deep=True)
    bad_job.age.min = 35
    bad_job.dates.last_date = "2020-01-01"
    bad_job.links.apply = "https://unofficial-fake-site.example.com/apply"
    bad_job.evidence["last_date"].quote = "This text never appeared"
    bad_status, bad_issues = validate_job_record(
        bad_job,
        allowed_domains=["upsc.gov.in", "upsconline.nic.in"],
        pdf_pages=pages,
    )
    assert bad_status["age"] == "Check"
    assert bad_status["last_date"] == "Check"
    assert bad_status["apply_link"] == "Check"
    assert len(bad_issues) >= 4


def test_scraper_no_duplicates_and_corrigendum_update_and_rejected_persistence(
    tmp_path: Path,
) -> None:
    pending_dir = tmp_path / "pending"
    jobs_dir = tmp_path / "jobs"
    state_dir = tmp_path / "state"
    pdf_dir = state_dir / "pdfs"
    pending_dir.mkdir()
    jobs_dir.mkdir()

    source = SourceConfig(
        id="upsc",
        name="UPSC",
        category="Core",
        employer_type="central",
        start_url="https://www.upsc.gov.in/active-examinations/",
        allowed_domains=["upsc.gov.in", "upsconline.nic.in"],
        enabled=True,
    )

    pdf_v1 = _make_sample_pdf_bytes(include_scanned_page=False)
    pdf_url = "https://www.upsc.gov.in/uploads/cds.pdf"
    notice = RawNotice(
        source_id="upsc",
        title="Combined Defence Services Examination (I), 2027",
        notice_page_url="https://www.upsc.gov.in/active-examinations/cds-1-2027/",
        pdf_url=pdf_url,
        apply_url="https://upsconline.nic.in/",
        notice_date="2026-12-02",
        last_date_hint="2026-12-22",
        advertisement_no="04/2027",
        organization="Union Public Service Commission",
        fields_hint=["UPSC", "Defence"],
    )

    client = FakeHttpClient({pdf_url: pdf_v1})
    state = PipelineState(state_dir=state_dir)

    # Run 1 -> creates 1 pending item
    outcome1 = process_notice(
        notice,
        source=source,
        client=client,
        state=state,
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        pdf_cache_dir=pdf_dir,
    )
    assert outcome1 == "new"
    pending_files = list(pending_dir.glob("*.json"))
    assert len(pending_files) == 1

    # Run 2 with unchanged PDF -> creates no duplicate
    outcome2 = process_notice(
        notice,
        source=source,
        client=client,
        state=state,
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        pdf_cache_dir=pdf_dir,
    )
    assert outcome2 == "skipped"
    assert len(list(pending_dir.glob("*.json"))) == 1

    # Approve the job into data/jobs/
    pending_obj = PendingReviewItem.model_validate(
        json.loads(pending_files[0].read_text(encoding="utf-8"))
    )
    approved_job = pending_obj.job.model_copy(deep=True)
    approved_job.published_at = "2026-12-18T01:00:00+05:30"
    (jobs_dir / f"{approved_job.id}.json").write_text(
        approved_job.model_dump_json(indent=2), encoding="utf-8"
    )
    pending_files[0].unlink()

    # Corrigendum extends last_date -> creates pending update with previous_job side-by-side
    corrigendum_url = "https://www.upsc.gov.in/uploads/cds-corrigendum.pdf"
    corrigendum_pdf = _make_sample_pdf_bytes(include_scanned_page=False) + b"\n%extended"
    client.responses[corrigendum_url] = corrigendum_pdf
    corrigendum = RawNotice(
        source_id="upsc",
        title="Combined Defence Services Examination (I), 2027 — Corrigendum Date Extended",
        notice_page_url="https://www.upsc.gov.in/active-examinations/cds-1-2027/",
        pdf_url=corrigendum_url,
        apply_url="https://upsconline.nic.in/",
        notice_date="2026-12-18",
        last_date_hint="2026-12-30",
        advertisement_no="04/2027",
        organization="Union Public Service Commission",
        fields_hint=["UPSC", "Defence"],
        is_corrigendum=True,
    )
    outcome3 = process_notice(
        corrigendum,
        source=source,
        client=client,
        state=state,
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        pdf_cache_dir=pdf_dir,
    )
    assert outcome3 == "updated"
    update_files = list(pending_dir.glob("*.json"))
    assert len(update_files) == 1
    update_item = PendingReviewItem.model_validate(
        json.loads(update_files[0].read_text(encoding="utf-8"))
    )
    assert update_item.update_type == "corrigendum"
    assert update_item.target_job_id == approved_job.id
    assert update_item.previous_job is not None
    assert update_item.previous_job.dates.last_date == "2026-12-22"
    assert update_item.job.dates.last_date == "2026-12-30"

    # Rejecting an item keeps it skipped until source hash changes
    corr_hash = hashlib.sha256(corrigendum_pdf).hexdigest()
    state.mark_seen(
        corrigendum_url,
        source_hash=corr_hash,
        status="rejected",
        job_id=update_item.job.id,
        source_id="upsc",
    )
    update_files[0].unlink()
    assert (
        process_notice(
            corrigendum,
            source=source,
            client=client,
            state=state,
            pending_dir=pending_dir,
            jobs_dir=jobs_dir,
            pdf_cache_dir=pdf_dir,
        )
        == "skipped"
    )
    # New hash re-surfaces it
    client.responses[corrigendum_url] = corrigendum_pdf + b"\n%v2"
    assert (
        process_notice(
            corrigendum,
            source=source,
            client=client,
            state=state,
            pending_dir=pending_dir,
            jobs_dir=jobs_dir,
            pdf_cache_dir=pdf_dir,
        )
        == "updated"
    )


def test_state_marks_zero_notice_run_as_broken_when_usually_active(tmp_path: Path) -> None:
    state = PipelineState(state_dir=tmp_path)
    first = state.record_run(
        SourceRunLog(source_id="upsc", timestamp="2026-12-18T00:00:00+05:30", found=4, new=4)
    )
    assert first.status == "ok"

    second = state.record_run(
        SourceRunLog(source_id="upsc", timestamp="2026-12-18T06:00:00+05:30", found=0, new=0)
    )
    assert second.status == "broken"


def test_one_failing_source_does_not_stop_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import scraper.pipeline.runner as runner_mod

    src_ok = SourceConfig(
        id="ok_src",
        name="OK Source",
        category="Core",
        start_url="https://upsc.gov.in",
        allowed_domains=["upsc.gov.in"],
        enabled=True,
    )
    src_fail = SourceConfig(
        id="fail_src",
        name="Failing Source",
        category="Core",
        start_url="https://ssc.gov.in",
        allowed_domains=["ssc.gov.in"],
        enabled=True,
    )

    def collect_fail(_client, _src):
        raise BlockedError("Simulated network block")

    def collect_ok(_client, _src):
        return [
            RawNotice(
                source_id="ok_src",
                title="Sample Official Recruitment",
                notice_page_url="https://upsc.gov.in/notice1",
                apply_url="https://upsconline.nic.in/",
                last_date_hint=(date.today() + timedelta(days=15)).isoformat(),
                fields_hint=["UPSC"],
            )
        ]

    monkeypatch.setattr(runner_mod, "load_sources", lambda: [src_fail, src_ok])
    monkeypatch.setattr(
        runner_mod,
        "ADAPTERS",
        {"fail_src": collect_fail, "ok_src": collect_ok},
    )
    monkeypatch.setattr(runner_mod, "update_sources_status_file", lambda *args, **kwargs: None)

    client = FakeHttpClient({"https://upsc.gov.in/notice1": "<html>Notice page</html>"})
    logs = run_pipeline(
        client=client,
        pending_dir=tmp_path / "pending",
        jobs_dir=tmp_path / "jobs",
        state_dir=tmp_path / "state",
        pdf_cache_dir=tmp_path / "state" / "pdfs",
    )
    assert len(logs) == 2
    assert logs[0].source_id == "fail_src"
    assert logs[0].status == "error"
    assert logs[1].source_id == "ok_src"
    assert logs[1].status == "ok"
    assert logs[1].new == 1


def test_admin_review_ui_draft_approve_and_reject(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import admin.app as admin_mod

    pending_dir = tmp_path / "pending"
    jobs_dir = tmp_path / "jobs"
    rejected_dir = tmp_path / "rejected"
    state_dir = tmp_path / "state"
    pdf_dir = state_dir / "pdfs"
    for d in (pending_dir, jobs_dir, rejected_dir, pdf_dir):
        d.mkdir(parents=True)

    monkeypatch.setattr(admin_mod, "PENDING_DIR", pending_dir)
    monkeypatch.setattr(admin_mod, "JOBS_DIR", jobs_dir)
    monkeypatch.setattr(admin_mod, "REJECTED_DIR", rejected_dir)
    monkeypatch.setattr(admin_mod, "PDF_CACHE_DIR", pdf_dir)
    monkeypatch.setattr(admin_mod, "PipelineState", lambda: PipelineState(state_dir=state_dir))
    monkeypatch.setattr(
        admin_mod,
        "_get_allowed_domains_for_source",
        lambda _s: ["upsc.gov.in", "upsconline.nic.in"],
    )
    monkeypatch.setattr(admin_mod, "_git_changed_publish_files", lambda: [])

    future_last = (date.today() + timedelta(days=25)).isoformat()
    job1 = JobRecord(
        id="upsc-demo-1",
        slug="upsc-demo-1",
        title="Demo Examination 2027",
        organization="Union Public Service Commission",
        source="upsc",
        fields=["UPSC"],
        states=["ALL"],
        vacancies=100,
        qualification=JobQualification(min_level="graduate"),
        dates=JobDates(notification="2026-12-18", last_date=future_last),
        links=JobLinks(
            apply="https://upsconline.nic.in/",
            notification_pdf="https://www.upsc.gov.in/uploads/demo.pdf",
            website="https://www.upsc.gov.in/",
        ),
        source_hash="hash1",
        is_sample=False,
    )
    item1 = PendingReviewItem(
        job=job1,
        status="pending",
        created_at="2026-12-18T00:00:00+05:30",
        updated_at="2026-12-18T00:00:00+05:30",
    )
    (pending_dir / "upsc-demo-1.json").write_text(item1.model_dump_json(indent=2), encoding="utf-8")

    fake_req = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
    res = dashboard(fake_req, tab="pending")
    assert res.status_code == 200
    body = res.body.decode("utf-8")
    assert "Demo Examination 2027" in body

    # Approve moves file from pending to data/jobs
    form_payload = {
        "title": "Demo Examination 2027",
        "organization": "Union Public Service Commission",
        "slug": "upsc-demo-1",
        "fields": "UPSC",
        "employer_type": "central",
        "job_type": "regular",
        "psu_category": "",
        "states": "ALL",
        "vacancies": "120",
        "min_level": "graduate",
        "degrees": "",
        "qualification_text": "Any graduate",
        "streams": "",
        "pay": "Level 10",
        "extra_rules": "",
        "age_min": "21",
        "age_max": "32",
        "age_as_on": "2027-01-01",
        "relaxation_json": '{"OBC": 3, "SC": 5}',
        "born_from": "",
        "born_to": "",
        "fee_json": '{"General": 100}',
        "dates_notification": "2026-12-18",
        "dates_apply_start": "",
        "dates_last_date": future_last,
        "dates_fee_last_date": "",
        "selection": "Prelims, Mains",
        "how_to_apply": "Apply online",
        "apply_link": "https://upsconline.nic.in/",
        "notification_pdf": "https://www.upsc.gov.in/uploads/demo.pdf",
        "website_link": "https://www.upsc.gov.in/",
        "review_notes": "",
    }
    approve_res = process_pending_action("upsc-demo-1", "approve", form_payload)
    assert approve_res.status_code == 303
    assert not (pending_dir / "upsc-demo-1.json").exists()
    assert (jobs_dir / "upsc-demo-1.json").exists()

    # Second item: test save_draft, needs_fixing on validation error, and reject workflow
    item2 = item1.model_copy(deep=True)
    item2.job.id = "upsc-demo-2"
    item2.job.source_hash = "hash2"
    item2.job.links.notification_pdf = "https://www.upsc.gov.in/uploads/demo2.pdf"
    (pending_dir / "upsc-demo-2.json").write_text(item2.model_dump_json(indent=2), encoding="utf-8")

    form_payload_2 = {
        **form_payload,
        "slug": "upsc-demo-2",
        "notification_pdf": "https://www.upsc.gov.in/uploads/demo2.pdf",
    }
    draft_res = process_pending_action(
        "upsc-demo-2", "save_draft", {**form_payload_2, "vacancies": "200"}
    )
    assert draft_res.status_code == 303
    saved2 = PendingReviewItem.model_validate(
        json.loads((pending_dir / "upsc-demo-2.json").read_text(encoding="utf-8"))
    )
    assert saved2.job.vacancies == 200

    # Attempting to approve with a past last_date routes to needs_fixing instead of publishing
    bad_approve_res = process_pending_action(
        "upsc-demo-2", "approve", {**form_payload_2, "dates_last_date": "2020-01-01"}
    )
    assert bad_approve_res.status_code == 303
    assert "tab=needs_fixing" in bad_approve_res.headers["location"]
    assert (pending_dir / "upsc-demo-2.json").exists()

    reject_res = process_pending_action("upsc-demo-2", "reject", form_payload_2)
    assert reject_res.status_code == 303
    assert not (pending_dir / "upsc-demo-2.json").exists()
    assert (rejected_dir / "upsc-demo-2.json").exists()
    assert PipelineState(state_dir=state_dir).is_rejected_with_hash(
        "https://www.upsc.gov.in/uploads/demo2.pdf", "hash2"
    )

    # Check tabs render cleanly
    for tab in ("published", "sources", "logs", "needs_fixing"):
        tab_res = dashboard(fake_req, tab=tab)
        assert tab_res.status_code == 200
