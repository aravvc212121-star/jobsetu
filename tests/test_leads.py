from __future__ import annotations

from scraper.sources.leads import is_official_lead_url


def test_is_official_lead_url_accepts_government_and_blocks_aggregators() -> None:
    assert is_official_lead_url("https://www.upsc.gov.in/uploads/2026/12/AdvtNo-15-2026-Engl-111226.pdf") is True
    assert is_official_lead_url("https://bankofmaharashtra.bank.in/writereaddata/documentlibrary/test.pdf") is True
    assert is_official_lead_url("https://rrcer.org/Notification.pdf") is True
    assert is_official_lead_url("https://ibpsreg.ibps.in/rbiocsgaug26/") is True

    assert is_official_lead_url("https://www.freejobalert.com/articles/something") is False
    assert is_official_lead_url("https://t.me/somechannel") is False
    assert is_official_lead_url("javascript:void(0)") is False
