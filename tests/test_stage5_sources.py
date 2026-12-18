from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import requests

from scraper.models import RawNotice, SourceConfig
from scraper.pipeline.config import load_sources
from scraper.pipeline.runner import is_notice_open_for_initial_enable
from scraper.pipeline.triage import should_skip_non_recruitment
from scraper.sources.careers import parse_careers_page_html
from scraper.sources.ibps import parse_ibps_crp_updates_html, parse_ibps_recruitment_html
from scraper.sources.rrb import parse_rrb_advertisements_json
from scraper.sources.ssc import (
    SSC_LIVE_EXAMS_URL,
    SSC_NOTICE_BOARDS_URL,
    collect_ssc_notices,
    parse_ssc_live_exams_json,
    parse_ssc_notice_boards_json,
)
from scraper.sources.upsssc import parse_upsssc_live_ads_json, parse_upsssc_notices_json

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "sources"


def test_ssc_saved_api_fixtures_parse_and_triage() -> None:
    live_payload = json.loads((FIXTURES_DIR / "ssc-live-exams.json").read_text(encoding="utf-8"))
    live_notices = parse_ssc_live_exams_json(live_payload, today=date(2026, 12, 18))
    assert len(live_notices) == 1
    assert live_notices[0].advertisement_no == "STENOLDC"
    assert live_notices[0].last_date_hint == "2026-12-22"

    board_payload = json.loads((FIXTURES_DIR / "ssc-notices-real.json").read_text(encoding="utf-8"))
    board_notices = parse_ssc_notice_boards_json(board_payload)
    assert len(board_notices) >= 20
    # Verify PDF attachment URL normalization (forward slashes, ssc.gov.in domain)
    assert all(
        n.pdf_url is None or (n.pdf_url.startswith("https://ssc.gov.in/api/attachment/") and "\\" not in n.pdf_url)
        for n in board_notices
    )

    # Confirm non-recruitment answer keys / admit cards are skipped while recruitment notices remain
    kept = [n for n in board_notices if not should_skip_non_recruitment(n.title)[0]]
    skipped = [n for n in board_notices if should_skip_non_recruitment(n.title)[0]]
    assert len(skipped) >= 5
    assert any("coast guard" in n.title.lower() or "stenographer" in n.title.lower() for n in kept)


def test_ssc_notice_board_fallback_when_live_exams_times_out() -> None:
    board_payload = json.loads((FIXTURES_DIR / "ssc-notices-real.json").read_text(encoding="utf-8"))

    class FallbackClient:
        def fetch_text(self, url: str) -> str:
            if url == SSC_LIVE_EXAMS_URL:
                raise requests.Timeout("live exams timed out")
            if url == SSC_NOTICE_BOARDS_URL:
                return json.dumps(board_payload)
            raise AssertionError(f"Unexpected URL: {url}")

    source = next(s for s in load_sources() if s.id == "ssc")
    notices = collect_ssc_notices(FallbackClient(), source, today=date(2026, 12, 18))

    assert notices


def test_ssc_homepage_fallback_when_api_endpoints_fail() -> None:
    class FallbackClient:
        def fetch_text(self, url: str) -> str:
            if url in (SSC_LIVE_EXAMS_URL, SSC_NOTICE_BOARDS_URL):
                raise requests.Timeout("SSC API timed out")
            return """
                <html><body><main>
                    <a href="/uploads/SSC-CHSL-2026.pdf">SSC CHSL 2026 Recruitment Notification</a>
                </main></body></html>
            """

    source = next(s for s in load_sources() if s.id == "ssc")
    notices = collect_ssc_notices(FallbackClient(), source, today=date(2026, 12, 18))

    assert len(notices) == 1
    assert notices[0].title == "SSC CHSL 2026 Recruitment Notification"


def test_ibps_saved_html_fixtures_parse_accurately() -> None:
    rec_html = (FIXTURES_DIR / "ibps-recruitment.html").read_text(encoding="utf-8")
    rec_notices = parse_ibps_recruitment_html(rec_html, today=date(2026, 12, 18))
    assert len(rec_notices) >= 5
    assert any("CRNSSBL" in n.title and n.last_date_hint == "2026-12-31" for n in rec_notices)
    assert all(n.apply_url and "ibpsreg.ibps.in" in n.apply_url for n in rec_notices)

    crp_html = (FIXTURES_DIR / "ibps-crp-updates.html").read_text(encoding="utf-8")
    crp_notices = parse_ibps_crp_updates_html(crp_html)
    assert len(crp_notices) >= 10
    corrigenda = [n for n in crp_notices if n.is_corrigendum]
    assert len(corrigenda) >= 2


def test_rrb_saved_api_fixture_parses_cen_and_pdf() -> None:
    payload = json.loads((FIXTURES_DIR / "rrb-all-ads.json").read_text(encoding="utf-8"))
    # Test with Nov 2026 date when both CEN 08 and CEN 09 were open, and Dec 18 when closed
    open_nov = parse_rrb_advertisements_json(payload, today=date(2026, 11, 15))
    assert len(open_nov) == 2
    assert open_nov[0].advertisement_no == "CEN No. 09/2026"
    assert open_nov[0].pdf_url == "https://www.rrbapply.gov.in/assets/forms/CEN_09_2026_IsolatedCategory.pdf"

    open_dec = parse_rrb_advertisements_json(payload, today=date(2026, 12, 18))
    assert open_dec == []


def test_upsssc_saved_json_fixtures_parse_and_skip_hindi_results_admit_cards() -> None:
    live_ads = json.loads((FIXTURES_DIR / "upsssc-live-ads.json").read_text(encoding="utf-8"))
    open_ads = parse_upsssc_live_ads_json(live_ads, today=date(2026, 11, 20))
    assert len(open_ads) == 3
    assert open_ads[0].advertisement_no == "26-EXAM/2026"
    assert open_ads[0].last_date_hint == "2026-12-01"

    notices_json = json.loads((FIXTURES_DIR / "upsssc-notices.json").read_text(encoding="utf-8"))
    notices = parse_upsssc_notices_json(notices_json)
    assert len(notices) == 34
    # First 5 in the saved fixture were results, shortlisting results, and admit cards -> must be skipped
    for n in notices[:5]:
        skipped, _reason = should_skip_non_recruitment(n.title)
        assert skipped is True, f"Expected Hindi non-recruitment notice to be skipped: {n.title}"


def test_shared_careers_adapter_finds_english_and_hindi_recruitment_links() -> None:
    html = """
    <html><body>
      <header><a href="/about">About Us</a><a href="/careers/">Careers</a></header>
      <main>
        <ul>
          <li><a href="/uploads/advt-gt-2027.pdf">Recruitment of Graduate Trainee via GATE 2026-27</a></li>
          <li><a href="/careers/भर्ती-विज्ञापन-04">विज्ञापन संख्या 04/2026 - इंजीनियर भर्ती</a></li>
          <li><a href="https://evil.example.com/phishing.pdf">External Phishing Link</a></li>
          <li><a href="/privacy-policy">Privacy Policy</a></li>
        </ul>
      </main>
    </body></html>
    """
    src = SourceConfig(
        id="ongc",
        name="ONGC",
        category="Maharatna PSUs (14)",
        employer_type="psu",
        psu_category="maharatna",
        start_url="https://www.ongcindia.com/web/eng/career",
        allowed_domains=["ongcindia.com", "www.ongcindia.com"],
        default_fields=["PSU"],
    )
    notices = parse_careers_page_html(html, source=src, base_url=src.start_url or "")
    assert len(notices) == 2
    assert notices[0].pdf_url == "https://www.ongcindia.com/uploads/advt-gt-2027.pdf"
    assert "भर्ती" in notices[1].title


def test_initial_enable_processes_only_open_and_recent_notices() -> None:
    today = date(2026, 12, 18)
    open_notice = RawNotice(
        source_id="ibps",
        title="Open Recruitment",
        notice_page_url="https://www.ibps.in/open",
        last_date_hint="2026-12-31",
    )
    closed_notice = RawNotice(
        source_id="ibps",
        title="Old Closed Recruitment",
        notice_page_url="https://www.ibps.in/old",
        last_date_hint="2026-11-30",
    )
    old_undated = RawNotice(
        source_id="ibps",
        title="2024 Corrigendum",
        notice_page_url="https://www.ibps.in/2024",
        notice_date="2024-11-04",
    )
    assert is_notice_open_for_initial_enable(open_notice, today=today) is True
    assert is_notice_open_for_initial_enable(closed_notice, today=today) is False
    assert is_notice_open_for_initial_enable(old_undated, today=today) is False


def test_sources_yaml_covers_all_required_core_defence_banks_and_psus() -> None:
    sources = load_sources()
    ids = {s.id for s in sources}
    for required_core in ("upsc", "ssc", "ibps", "rrb", "upsssc"):
        assert required_core in ids
    for required_maharatna in (
        "ongc", "iocl", "ntpc", "bhel", "sail", "gail", "bpcl",
        "hpcl", "cil", "pgcil", "hal", "oil", "pfc", "rec",
    ):
        assert required_maharatna in ids
