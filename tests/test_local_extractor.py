from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pymupdf
import pytest

from scraper.models import PendingReviewItem, RawNotice, SourceConfig
from scraper.pipeline.http import PoliteHttpClient
from scraper.pipeline.local_extractor import extract_local_from_pages, parse_indian_date_str
from scraper.pipeline.runner import run_pipeline
from scraper.pipeline.validate import quote_appears_in_pages, validate_job_record


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = pymupdf.open()
    for txt in pages_text:
        page = doc.new_page()
        page.insert_text((54, 72), txt, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


class _OfflineHttp(PoliteHttpClient):
    def __init__(self, files: dict[str, bytes]) -> None:
        super().__init__(min_delay_seconds=3.0)
        self.files = files

    def can_fetch(self, url: str) -> bool:
        return True

    def fetch_bytes(self, url: str) -> tuple[bytes, str]:
        data = self.files[url]
        return data, hashlib.sha256(data).hexdigest()


def test_parse_indian_date_formats() -> None:
    assert parse_indian_date_str("20.12.2026") == "2026-12-20"
    assert parse_indian_date_str("02/01/2027") == "2027-01-02"
    assert parse_indian_date_str("22 December 2026") == "2026-12-22"
    assert parse_indian_date_str("November 27, 2026") == "2026-11-27"
    assert parse_indian_date_str("2026-12-31") == "2026-12-31"
    assert parse_indian_date_str("32.13.2026") is None


def test_local_extractor_extracts_fields_and_verbatim_quotes_offline() -> None:
    future_last = (date.today() + timedelta(days=20)).strftime("%d.%m.%Y")
    future_start = date.today().strftime("%d.%m.%Y")
    pages = [
        (
            "RASHTRIYA POWER LIMITED\n"
            "Advertisement No. 02/2026\n"
            "Recruitment of Trainee Engineer through GATE 2026\n"
            "Total Vacancies: 45\n"
            f"Online Registration of Application: from {future_start} to {future_last}\n"
            "Essential Qualification: Full time B.E. / B.Tech in Electrical Engineering.\n"
            "Upper age Limit: 28 years as on 01.12.2026\n"
            "Age relaxation: OBC (NCL) 3 years, SC/ST 5 years, PwBD 10 years.\n"
            "Application Fee: Rs. 500/- for General/OBC candidates, No fee for SC/ST/PwBD.\n"
            "Selection Process: GATE 2026 paper EE, Group Discussion and Personal Interview.\n"
        )
    ]

    posts = extract_local_from_pages(
        pages,
        notice_title="Trainee Engineer (Electrical)",
        organization="Rashtriya Power Limited",
        default_fields=["PSU"],
    )
    assert len(posts) == 1
    post = posts[0]
    assert post.vacancies == 45
    assert post.min_level == "graduate"
    assert "B.Tech/B.E." in post.degrees
    assert post.age_max == 28
    assert post.age_as_on == "2026-12-01"
    assert {r.category: r.years for r in post.relaxation} == {"OBC": 3, "SC": 5, "ST": 5, "PwBD": 10}
    fee_map = {f.category: f.amount for f in post.fee}
    assert fee_map["General"] == 500
    assert fee_map["SC"] == 0
    assert post.gate is not None and post.gate.required is True
    assert "EE" in post.gate.papers
    assert 2026 in post.gate.years
    assert "Group Discussion" in post.selection
    assert "Interview" in post.selection
    assert all(quote_appears_in_pages(ev.quote, pages) for ev in post.evidence)


def test_run_pipeline_without_groq_prefills_unlimited_notices_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import scraper.pipeline.runner as runner_mod

    pending_dir = tmp_path / "pending"
    jobs_dir = tmp_path / "jobs"
    state_dir = tmp_path / "state"
    pdf_dir = state_dir / "pdfs"
    pending_dir.mkdir()
    jobs_dir.mkdir()

    src = SourceConfig(
        id="ssc",
        name="SSC",
        category="Core",
        employer_type="central",
        start_url="https://ssc.gov.in/",
        allowed_domains=["ssc.gov.in"],
        default_fields=["SSC"],
        enabled=True,
    )
    future_iso = (date.today() + timedelta(days=15)).isoformat()
    future_ind = (date.today() + timedelta(days=15)).strftime("%d.%m.%Y")
    pdf_url = "https://ssc.gov.in/uploads/notice.pdf"
    pdf_bytes = _make_pdf_bytes(
        [
            "Staff Selection Commission\n"
            f"Last date for online application: {future_ind}\n"
            "Total Vacancies: 120\n"
            "Educational Qualification: Bachelor's Degree from a recognized University.\n"
            "Age Limit: Minimum 18 years to 27 years.\n"
            "Application Fee: Rs. 100/- for General/OBC candidates.\n"
        ]
    )
    notice = RawNotice(
        source_id="ssc",
        title="Combined Graduate Exam 2026",
        notice_page_url="https://ssc.gov.in/",
        pdf_url=pdf_url,
        apply_url="https://ssc.gov.in/",
        last_date_hint=future_iso,
        fields_hint=["SSC"],
    )

    monkeypatch.setenv("GROQ_ENABLED", "false")
    monkeypatch.setattr(runner_mod, "load_sources", lambda: [src])
    monkeypatch.setattr(runner_mod, "ADAPTERS", {"ssc": lambda _c, _s: [notice]})
    monkeypatch.setattr(runner_mod, "update_sources_status_file", lambda *a, **k: None)

    logs = run_pipeline(
        client=_OfflineHttp({pdf_url: pdf_bytes}),
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        state_dir=state_dir,
        pdf_cache_dir=pdf_dir,
        use_ai=False,
    )
    assert logs[0].status == "ok"
    assert logs[0].new == 1
    pending_files = list(pending_dir.glob("*.json"))
    assert len(pending_files) == 1
    pending = PendingReviewItem.model_validate(json.loads(pending_files[0].read_text(encoding="utf-8")))
    assert pending.job.vacancies == 120
    assert pending.job.qualification.min_level == "graduate"
    assert pending.job.age.min == 18
    assert pending.job.age.max == 27
    assert pending.job.dates.last_date == future_iso
    assert pending.job.fee == {"General": 100, "OBC": 100}
    status, issues = validate_job_record(pending.job, src.allowed_domains, pdf_pages=pending.pdf_pages)
    assert issues == []
    assert all(v == "OK" for v in status.values())
