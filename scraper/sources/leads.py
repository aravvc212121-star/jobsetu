from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from scraper.pipeline.config import STATE_DIR

OFFICIAL_DOMAIN_SUFFIXES = (
    ".gov.in",
    ".nic.in",
    ".ac.in",
    ".res.in",
    ".edu.in",
    ".bank.in",
    "ibpsreg.ibps.in",
    "mazagondock.in",
    "midhani-india.in",
    "wapcos.co.in",
    "nhpcindia.com",
    "licindia.in",
    "bharatpetroleum.in",
    "sailcareers.com",
    "coalindia.in",
    "powergrid.in",
    "bel-india.in",
    "bdl-india.in",
    "cochinshipyard.in",
    "grse.in",
    "bankofmaharashtra.in",
    "bankofbaroda.in",
    "ippbonline.com",
    "rrcer.org",
    "barconlineexam.com",
)


@dataclass
class RecruitmentLead:
    lead_source: str
    post_date: str | None
    organization: str
    title: str
    qualification_hint: str | None
    advt_no: str | None
    last_date_hint: str | None
    lead_url: str
    official_links: list[str]
    pdf_links: list[str]


def is_official_lead_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = parsed.netloc.lower().split(":")[0]
    if any(bad in host for bad in ("freejobalert", "facebook", "twitter", "instagram", "youtube", "t.me", "whatsapp", "play.google")):
        return False
    return any(host == suf or host.endswith(suf) for suf in OFFICIAL_DOMAIN_SUFFIXES)


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; JobSetu/1.0; +https://jobsetu.in)",
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    })
    return s


def fetch_freejobalert_leads(limit: int = 40, resolve_official: bool = False) -> list[RecruitmentLead]:
    """Fetch open Dec 2026 / Jan 2027 government recruitment leads from FreeJobAlert."""
    sess = _session()
    url = "https://www.freejobalert.com/latest-notifications/"
    resp = sess.get(url, timeout=25)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    leads: list[RecruitmentLead] = []
    seen_urls: set[str] = set()
    for tr in soup.select("table tr"):
        cols = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all(["td", "th"])]
        a = tr.find("a", href=True)
        if not cols or len(cols) < 5 or not a:
            continue
        href = urljoin(resp.url, a["href"])
        if href in seen_urls or "/articles/" not in href:
            continue
        joined = " ".join(cols)
        if not any(y in joined for y in ("2026", "2027")):
            continue
        last_hint = cols[5] if len(cols) > 5 else (cols[4] if len(cols) > 4 else "")
        if not any(pat in last_hint for pat in ("12-2026", "01-2027", "02-2027", "03-2027", "12/2026", "01/2027")):
            continue
        seen_urls.add(href)

        official_links: list[str] = []
        pdf_links: list[str] = []
        if resolve_official:
            time.sleep(0.3)
            try:
                art = sess.get(href, timeout=20)
                if art.status_code == 200:
                    asoup = BeautifulSoup(art.text, "html.parser")
                    for link in asoup.find_all("a", href=True):
                        cand = urljoin(art.url, link["href"])
                        if is_official_lead_url(cand):
                            if cand not in official_links:
                                official_links.append(cand)
                            if ".pdf" in cand.lower() and cand not in pdf_links:
                                pdf_links.append(cand)
            except Exception:
                pass

        leads.append(
            RecruitmentLead(
                lead_source="freejobalert",
                post_date=cols[0] or None,
                organization=cols[1] or "",
                title=cols[2] or "",
                qualification_hint=cols[3] if len(cols) > 3 else None,
                advt_no=cols[4] if len(cols) > 4 else None,
                last_date_hint=last_hint or None,
                lead_url=href,
                official_links=official_links,
                pdf_links=pdf_links,
            )
        )
        if len(leads) >= limit:
            break
    return leads


def fetch_ncs_leads(use_playwright: bool = True) -> tuple[list[RecruitmentLead], str | None]:
    """Check National Career Service (ncs.gov.in) portal for government job leads."""
    sess = _session()
    leads: list[RecruitmentLead] = []
    pw_note: str | None = None

    if use_playwright:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(
                    "https://ncs.gov.in/job-listing?isGovernmentJob=true",
                    wait_until="domcontentloaded",
                    timeout=25000,
                )
                page.wait_for_timeout(4000)
                body_text = re.sub(r"\s+", " ", page.inner_text("body"))
                urls_found = sorted(set(re.findall(r"https?://[^\s\)\],;\"'<>]+", body_text)))
                for pdf_u in urls_found:
                    if is_official_lead_url(pdf_u):
                        leads.append(
                            RecruitmentLead(
                                lead_source="ncs",
                                post_date=None,
                                organization="National Career Service (NCS Govt Listing)",
                                title=pdf_u.split("/")[-1].replace("_", " ").replace(".pdf", "") or "NCS Government Lead",
                                qualification_hint=None,
                                advt_no=None,
                                last_date_hint=None,
                                lead_url="https://ncs.gov.in/job-listing?isGovernmentJob=true",
                                official_links=[pdf_u],
                                pdf_links=[pdf_u] if ".pdf" in pdf_u.lower() else [],
                            )
                        )
                browser.close()
                pw_note = "NCS government job listing rendered via Playwright."
        except Exception as exc:
            pw_note = f"NCS Playwright check skipped/failed ({exc}); falling back to static links."

    try:
        r = sess.get("https://www.ncs.gov.in/", timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            txt = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
            href = urljoin(r.url, a["href"])
            if "government" in (txt + href).lower() or ".pdf" in href.lower():
                leads.append(
                    RecruitmentLead(
                        lead_source="ncs",
                        post_date=None,
                        organization="National Career Service (NCS)",
                        title=txt or "NCS Government Job Portal",
                        qualification_hint=None,
                        advt_no=None,
                        last_date_hint=None,
                        lead_url=href,
                        official_links=[href] if is_official_lead_url(href) else [],
                        pdf_links=[href] if ".pdf" in href.lower() else [],
                    )
                )
        return leads, pw_note or "NCS official portal links collected."
    except Exception as exc:
        return leads, str(exc)


def fetch_employment_news_leads() -> tuple[list[RecruitmentLead], str | None]:
    """Check Employment News (employmentnews.gov.in) for recruitment leads."""
    sess = _session()
    leads: list[RecruitmentLead] = []
    try:
        r = sess.get("https://employmentnews.gov.in/NewEmp/Home.aspx", timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            txt = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
            href = urljoin(r.url, a["href"])
            if len(txt) > 12 and any(k in (txt + href).lower() for k in ("recruit", "vacanc", "advt", ".pdf", "upsc", "ssc", "post")):
                leads.append(
                    RecruitmentLead(
                        lead_source="employmentnews",
                        post_date=None,
                        organization="Employment News",
                        title=txt,
                        qualification_hint=None,
                        advt_no=None,
                        last_date_hint=None,
                        lead_url=href,
                        official_links=[href] if is_official_lead_url(href) else [],
                        pdf_links=[href] if ".pdf" in href.lower() else [],
                    )
                )
        note = None if leads else "Home.aspx loads weekly issue tables dynamically / e-version paywall."
        return leads, note
    except Exception as exc:
        return leads, str(exc)


def collect_all_leads(
    freejobalert_limit: int = 35,
    resolve_official: bool = True,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Collect leads from FreeJobAlert, NCS, and Employment News and save to data/state/leads.json."""
    fja = fetch_freejobalert_leads(limit=freejobalert_limit, resolve_official=resolve_official)
    ncs, ncs_note = fetch_ncs_leads()
    emp, emp_note = fetch_employment_news_leads()

    payload = {
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "notes": {
            "policy": "Leads only. Every job published to data/jobs/ must be confirmed against its official recruiter domain & PDF.",
            "ncs": ncs_note,
            "employmentnews": emp_note,
        },
        "counts": {
            "freejobalert": len(fja),
            "ncs": len(ncs),
            "employmentnews": len(emp),
        },
        "leads": [asdict(item) for item in (fja + emp + ncs)],
    }
    dest = output_path or (STATE_DIR / "leads.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload
