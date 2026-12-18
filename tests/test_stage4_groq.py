from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pymupdf
import pytest

from scraper.models import JobRecord, PendingReviewItem, RawNotice, SourceConfig
from scraper.pipeline.extractor import (
    SYSTEM_INSTRUCTION,
    GroqExtractor,
    extracted_post_to_job_record,
)
from scraper.pipeline.http import PoliteHttpClient
from scraper.pipeline.pdf_sections import estimate_tokens, select_pdf_sections
from scraper.pipeline.rate_limiter import (
    GroqRateConfig,
    GroqRateLimiter,
    QuotaExhaustedError,
    parse_retry_after_seconds,
)
from scraper.pipeline.runner import run_pipeline
from scraper.pipeline.state import PipelineState
from scraper.pipeline.validate import validate_job_record


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = pymupdf.open()
    for txt in pages_text:
        page = doc.new_page()
        page.insert_text((54, 72), txt, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


class _MockResponse:
    def __init__(self, status_code: int, body: dict | None = None, headers: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body or {}
        self.headers = headers or {}

    def json(self) -> dict:
        return self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _MockSession:
    def __init__(self, responses: list[_MockResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    def post(self, url: str, headers: dict, json: dict, timeout: int):
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        if not self._responses:
            raise RuntimeError("No mock Groq response left")
        return self._responses.pop(0)


class _OfflineHttp(PoliteHttpClient):
    def __init__(self, files: dict[str, bytes]) -> None:
        super().__init__(min_delay_seconds=3.0)
        self.files = files

    def can_fetch(self, url: str) -> bool:
        return True

    def fetch_bytes(self, url: str) -> tuple[bytes, str]:
        data = self.files[url]
        return data, hashlib.sha256(data).hexdigest()


def test_pdf_section_selector_keeps_near_4500_tokens_and_supports_pass2() -> None:
    pages: list[str] = []
    # Page 1 & 2: intro
    pages.append("MINISTRY OF DEFENCE\nAdvertisement No. 01/2027\n" + ("General instructions.\n" * 60))
    pages.append("Table of contents and general notes.\n" + ("Note text.\n" * 60))
    # Pages 3..25: filler syllabus / annexures
    for i in range(3, 26):
        pages.append(f"Annexure {i}: Detailed syllabus topic {i}.\n" + ("Syllabus line.\n" * 90))
    # Page 12: actual qualification + age + fee + last date
    pages[11] = (
        "Educational Qualification: B.Tech / B.E. in Mechanical or Civil Engineering.\n"
        "Age Limit: 21 to 30 years. Age relaxation: OBC 3 years, SC/ST 5 years.\n"
        "Application Fee: Rs. 200 General, Nil SC/ST.\n"
        "Last date for submission of online applications: 2027-01-25.\n"
    )
    # Page 19: Hindi vacancies & selection section
    pages[18] = (
        "पद का नाम: सहायक अभियंता। कुल रिक्तियां: 120 पद।\n"
        "वेतनमान: Level 10। चयन प्रक्रिया: लिखित परीक्षा एवं साक्षात्कार।\n"
    )

    sel1 = select_pdf_sections(pages, target_input_tokens=4500)
    assert 1 in sel1.included_pages
    assert 2 in sel1.included_pages
    assert 12 in sel1.included_pages
    assert 19 in sel1.included_pages
    assert sel1.estimated_tokens <= 5200
    assert len(sel1.included_pages) < len(pages)

    sel2 = select_pdf_sections(
        pages,
        target_input_tokens=4500,
        already_sent_pages=set(sel1.included_pages),
        additional_sections_only=1,
    )
    assert len(sel2.included_pages) == 1
    assert sel2.included_pages[0] not in sel1.included_pages


def test_rate_limiter_enforces_daily_limits_and_parses_retry_after(tmp_path: Path) -> None:
    assert parse_retry_after_seconds("12") == 12.0
    assert parse_retry_after_seconds("7.5s") == 7.5
    assert parse_retry_after_seconds("1m30s") == 90.0

    sleeps: list[float] = []
    limiter = GroqRateLimiter(
        config=GroqRateConfig(max_rpm=10, max_rpd=2, max_tpm=8000, max_tpd=5000, max_wait_seconds=60),
        state_dir=tmp_path,
        sleep_fn=sleeps.append,
    )

    limiter.acquire(1000)
    limiter.record_actual_usage(prompt_tokens=800, completion_tokens=200, estimated_tokens=1000)
    limiter.acquire(1000)
    limiter.record_actual_usage(prompt_tokens=800, completion_tokens=200, estimated_tokens=1000)

    # Third request exceeds max_rpd=2
    with pytest.raises(QuotaExhaustedError):
        limiter.acquire(500)

    # Retry-After sleep obeys header
    waited = limiter.handle_retry_after("4")
    assert waited == 4.0
    assert sleeps[-1] == 4.0


def test_groq_extractor_retries_on_validation_error_and_handles_429_and_multipost(tmp_path: Path) -> None:
    future_last = (date.today() + timedelta(days=30)).isoformat()
    valid_payload = {
        "posts": [
            {
                "title": "Junior Engineer (Civil)",
                "organization": "Union Public Service Commission",
                "job_type": "regular",
                "fields": ["UPSC"],
                "states": ["ALL"],
                "vacancies": 40,
                "min_level": "graduate",
                "degrees": ["B.Tech/B.E."],
                "streams": ["Civil"],
                "extra_rules": [],
                "qualification_text": "B.E. / B.Tech in Civil Engineering",
                "age_min": 21,
                "age_max": 30,
                "age_as_on": "2027-01-01",
                "born_from": None,
                "born_to": None,
                "relaxation": [{"category": "OBC", "years": 3}],
                "fee": [{"category": "General", "amount": 200}],
                "pay": "Level 7",
                "selection": ["Written Exam", "Interview"],
                "gate": None,
                "notification_date": "2026-12-18",
                "apply_start": "2026-12-18",
                "last_date": future_last,
                "fee_last_date": future_last,
                "exams": [],
                "how_to_apply": ["Apply on upsconline.nic.in"],
                "evidence": [
                    {"field_name": "last_date", "quote": f"Last date is {future_last}", "page": 1}
                ],
            },
            {
                "title": "Medical Officer",
                "organization": "Union Public Service Commission",
                "job_type": "regular",
                "fields": ["UPSC", "Health"],
                "states": ["ALL"],
                "vacancies": 15,
                "min_level": "graduate",
                "degrees": ["MBBS"],
                "streams": [],
                "extra_rules": [],
                "qualification_text": "MBBS degree",
                "age_min": 21,
                "age_max": 35,
                "age_as_on": "2027-01-01",
                "born_from": None,
                "born_to": None,
                "relaxation": [{"category": "SC", "years": 5}],
                "fee": [{"category": "General", "amount": 200}],
                "pay": "Level 10",
                "selection": ["Interview"],
                "gate": None,
                "notification_date": "2026-12-18",
                "apply_start": "2026-12-18",
                "last_date": future_last,
                "fee_last_date": future_last,
                "exams": [],
                "how_to_apply": [],
                "evidence": [
                    {"field_name": "vacancies", "quote": "Medical Officer 15 posts", "page": 1}
                ],
            },
        ]
    }

    sleeps: list[float] = []
    limiter = GroqRateLimiter(state_dir=tmp_path, sleep_fn=sleeps.append)
    mock_session = _MockSession(
        [
            # Attempt 1 fails Pydantic validation (empty posts)
            _MockResponse(
                200,
                body={
                    "choices": [{"message": {"content": '{"posts": []}'}}],
                    "usage": {"prompt_tokens": 500, "completion_tokens": 10},
                },
            ),
            # Retry gets 429 with Retry-After: 2
            _MockResponse(429, headers={"Retry-After": "2"}),
            # Succeeds with two posts
            _MockResponse(
                200,
                body={
                    "choices": [{"message": {"content": json.dumps(valid_payload)}}],
                    "usage": {"prompt_tokens": 900, "completion_tokens": 250},
                },
            ),
        ]
    )

    extractor = GroqExtractor(
        api_key="test-key",
        model="openai/gpt-oss-120b",
        rate_limiter=limiter,
        http_session=mock_session,
    )
    pages = [
        f"Junior Engineer (Civil) 40 posts. Last date is {future_last}. Medical Officer 15 posts."
    ]
    posts = extractor.extract_from_pages(pages, "Advt 15/2026", "UPSC")
    assert len(posts) == 2
    assert sleeps == [2.0]
    assert mock_session.calls[0]["json"]["temperature"] == 0
    assert mock_session.calls[0]["json"]["reasoning_effort"] == "low"
    assert mock_session.calls[0]["json"]["messages"][0]["content"] == SYSTEM_INSTRUCTION

    # Verify links are never touched by AI output and multi-post IDs split cleanly
    base = JobRecord(
        id="upsc-advt-15",
        slug="upsc-advt-15",
        title="Advt 15",
        organization="UPSC",
        source="upsc",
        links={"apply": "https://upsconline.nic.in/", "notification_pdf": "https://www.upsc.gov.in/a.pdf"},
    )
    rec0 = extracted_post_to_job_record(posts[0], base, 0, 2)
    rec1 = extracted_post_to_job_record(posts[1], base, 1, 2)
    assert rec0.id == "upsc-advt-15-p1"
    assert rec1.id == "upsc-advt-15-p2"
    assert rec0.links.apply == "https://upsconline.nic.in/"

    # Validate quotes against page text
    status, issues = validate_job_record(rec0, ["upsc.gov.in", "upsconline.nic.in"], pdf_pages=pages)
    assert issues == []
    assert status["last_date"] == "OK"


def test_groq_limit_carries_unfinished_notices_to_next_run_without_loss(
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
        id="upsc",
        name="UPSC",
        category="Core",
        start_url="https://www.upsc.gov.in/active-examinations/",
        allowed_domains=["upsc.gov.in", "upsconline.nic.in"],
        enabled=True,
    )
    future_last = (date.today() + timedelta(days=20)).isoformat()
    pdf1_url = "https://www.upsc.gov.in/uploads/n1.pdf"
    pdf2_url = "https://www.upsc.gov.in/uploads/n2.pdf"

    pdf1 = _make_pdf_bytes([f"Post Alpha 10 vacancies. Last date {future_last}."])
    pdf2 = _make_pdf_bytes([f"Post Beta 20 vacancies. Last date {future_last}."])

    n1 = RawNotice(
        source_id="upsc",
        title="Post Alpha Recruitment",
        notice_page_url="https://www.upsc.gov.in/n1",
        pdf_url=pdf1_url,
        apply_url="https://upsconline.nic.in/",
        last_date_hint=future_last,
    )
    n2 = RawNotice(
        source_id="upsc",
        title="Post Beta Recruitment",
        notice_page_url="https://www.upsc.gov.in/n2",
        pdf_url=pdf2_url,
        apply_url="https://upsconline.nic.in/",
        last_date_hint=future_last,
    )

    monkeypatch.setattr(runner_mod, "load_sources", lambda: [src])
    monkeypatch.setattr(runner_mod, "update_sources_status_file", lambda *a, **k: None)

    http = _OfflineHttp({pdf1_url: pdf1, pdf2_url: pdf2})

    # Run 1: collector returns n1 & n2, but Groq daily limit allows only 1 call
    monkeypatch.setattr(runner_mod, "ADAPTERS", {"upsc": lambda _c, _s: [n1, n2]})

    def ok_body(title: str, vacancies: int, quote: str) -> _MockResponse:
        return _MockResponse(
            200,
            body={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "posts": [
                                        {
                                            "title": title,
                                            "organization": "UPSC",
                                            "job_type": "regular",
                                            "fields": ["UPSC"],
                                            "states": ["ALL"],
                                            "vacancies": vacancies,
                                            "min_level": "graduate",
                                            "degrees": [],
                                            "streams": [],
                                            "extra_rules": [],
                                            "qualification_text": "Graduate",
                                            "age_min": 21,
                                            "age_max": 30,
                                            "age_as_on": None,
                                            "born_from": None,
                                            "born_to": None,
                                            "relaxation": [],
                                            "fee": [],
                                            "pay": None,
                                            "selection": [],
                                            "gate": None,
                                            "notification_date": None,
                                            "apply_start": None,
                                            "last_date": future_last,
                                            "fee_last_date": None,
                                            "exams": [],
                                            "how_to_apply": [],
                                            "evidence": [
                                                {"field_name": "last_date", "quote": quote, "page": 1}
                                            ],
                                        }
                                    ]
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 200, "completion_tokens": 100},
            },
        )

    limiter1 = GroqRateLimiter(
        config=GroqRateConfig(max_rpm=10, max_rpd=1, max_tpm=8000, max_tpd=200000),
        state_dir=state_dir,
    )
    extractor1 = GroqExtractor(
        api_key="test-key",
        rate_limiter=limiter1,
        http_session=_MockSession([ok_body("Post Alpha", 10, f"Last date {future_last}")]),
    )
    logs1 = run_pipeline(
        client=http,
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        state_dir=state_dir,
        pdf_cache_dir=pdf_dir,
        extractor=extractor1,
    )
    assert logs1[0].new == 1
    assert logs1[0].failed == 1
    assert len(list(pending_dir.glob("*.json"))) == 1
    # n2 must be carried over in deferred_notices.json
    state_after_1 = PipelineState(state_dir=state_dir)
    assert len(state_after_1.get_deferred_notices("upsc")) == 1

    # Run 2: even if portal feed no longer lists n2 (empty fresh notices), deferred n2 is processed!
    monkeypatch.setattr(runner_mod, "ADAPTERS", {"upsc": lambda _c, _s: []})
    # Reset quota file for "next day"
    (state_dir / "groq_quota.json").unlink(missing_ok=True)
    limiter2 = GroqRateLimiter(
        config=GroqRateConfig(max_rpm=10, max_rpd=5, max_tpm=8000, max_tpd=200000),
        state_dir=state_dir,
    )
    extractor2 = GroqExtractor(
        api_key="test-key",
        rate_limiter=limiter2,
        http_session=_MockSession([ok_body("Post Beta", 20, f"Last date {future_last}")]),
    )
    logs2 = run_pipeline(
        client=http,
        pending_dir=pending_dir,
        jobs_dir=jobs_dir,
        state_dir=state_dir,
        pdf_cache_dir=pdf_dir,
        extractor=extractor2,
    )
    assert logs2[0].new == 1
    assert len(list(pending_dir.glob("*.json"))) == 2
    state_after_2 = PipelineState(state_dir=state_dir)
    assert len(state_after_2.get_deferred_notices("upsc")) == 0
