"""Deterministic rule-based PDF field extractor for running JobSetu without Groq AI."""

from __future__ import annotations

import re
from datetime import date, datetime

from scraper.models import (
    JobEvidenceItem,
    JobExamDate,
    JobField,
    JobType,
    QualificationLevel,
)
from scraper.pipeline.extractor import (
    ExtractedEvidenceField,
    ExtractedFeeItem,
    ExtractedGate,
    ExtractedPost,
    ExtractedRelaxationItem,
)

MONTH_MAP: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

DATE_TOKEN_RE = re.compile(
    r"\b("
    r"\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}[./-]\d{1,2}[./-]\d{4}"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}"
    r")\b",
    re.IGNORECASE,
)

FIELD_KEYWORD_RULES: tuple[tuple[JobField, tuple[str, ...]], ...] = (
    ("Railways", ("railway", "rrb", "railtel", "irctc", "rites", "concor")),
    ("Banking", ("bank", "rbi", "sbi", "ibps", "nabard", "lic", "insurance")),
    ("SSC", ("staff selection commission", "ssc")),
    ("UPSC", ("union public service commission", "upsc")),
    ("Defence", ("indian army", "indian navy", "air force", "coast guard", "drdo", "defence", "shipbuilders")),
    ("Police", ("police", "capf", "cisf", "crpf", "bsf", "itbp", "ssb", "constable")),
    ("Teaching", ("teacher", "professor", "lecturer", "kvs", "nvs", "teaching", "faculty")),
    ("Health", ("medical", "nursing", "nurse", "doctor", "mbbs", "aiims", "pharmacist")),
    ("State PSC", ("state psc", "upsssc", "uppsc", "bpsc", "mppsc", "rpsc", "mpsc")),
    ("PSU", ("maharatna", "navratna", "miniratna", "cpse", "public sector undertaking")),
)

# Deliberately case-sensitive for acronyms like B.E., B.Ed, LLB so words like "be" or "bedded" do not match.
DEGREE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("B.Tech/B.E.", re.compile(r"\b(?:B\.?\s*Tech|B\.E\.?|B\.?\s*E\.|Bachelor of Engineering|Bachelor of Technology)\b")),
    ("MBBS", re.compile(r"\bM\.?\s*B\.?\s*B\.?\s*S\.?\b")),
    ("B.Sc Nursing", re.compile(r"\bB\.?\s*Sc\.?\s*(?:\(?\s*Hons\.?\s*\)?\s*)?Nursing\b", re.I)),
    ("B.Pharm", re.compile(r"\bB\.?\s*Pharm(?:acy)?\b")),
    ("B.Ed", re.compile(r"\bB\.?\s*Ed\.?\b")),
    ("LLB", re.compile(r"\b(?:LL\.?\s*B\.?|Bachelor of Laws)\b")),
)

GATE_PAPER_CODES = {
    "AE", "AG", "AR", "BM", "BT", "CE", "CH", "CS", "CY", "DA",
    "EC", "EE", "ES", "EY", "GE", "GG", "IN", "MA", "ME", "MN",
    "MT", "NM", "PE", "PH", "PI", "ST", "TF", "XE", "XH", "XL",
}


def parse_indian_date_str(raw: str) -> str | None:
    """Convert common Indian notice dates (DD.MM.YYYY, DD/MM/YYYY, Month DD YYYY, ISO) to YYYY-MM-DD."""
    cleaned = re.sub(r"\s+", " ", raw.strip()).rstrip(".,;:")
    if not cleaned:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
        try:
            datetime.strptime(cleaned, "%Y-%m-%d")
            return cleaned
        except ValueError:
            return None

    m_num = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", cleaned)
    if m_num:
        d, m, y = int(m_num.group(1)), int(m_num.group(2)), int(m_num.group(3))
        try:
            return date(y, m, d).isoformat()
        except ValueError:
            return None

    m_dmy = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9}),?\s+(\d{4})", cleaned, re.I)
    if m_dmy:
        d = int(m_dmy.group(1))
        mon = MONTH_MAP.get(m_dmy.group(2).lower())
        y = int(m_dmy.group(3))
        if mon:
            try:
                return date(y, mon, d).isoformat()
            except ValueError:
                return None

    m_mdy = re.fullmatch(r"([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", cleaned, re.I)
    if m_mdy:
        mon = MONTH_MAP.get(m_mdy.group(1).lower())
        d = int(m_mdy.group(2))
        y = int(m_mdy.group(3))
        if mon:
            try:
                return date(y, mon, d).isoformat()
            except ValueError:
                return None
    return None


def _clip_quote(text: str, max_len: int = 180) -> str:
    collapsed = re.sub(r"\s+", " ", text).strip()
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[:max_len].rsplit(" ", 1)[0].strip() or collapsed[:max_len]


def _page_lines(pdf_pages: list[str]) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    for idx, page_text in enumerate(pdf_pages, start=1):
        for line in page_text.splitlines():
            clean = line.strip()
            if clean:
                rows.append((idx, clean))
    return rows


def _extract_dates_and_evidence(
    pdf_pages: list[str],
    evidence: dict[str, JobEvidenceItem],
) -> tuple[str | None, str | None, str | None, str | None]:
    notif_date: str | None = None
    apply_start: str | None = None
    last_date: str | None = None
    fee_last_date: str | None = None

    date_tok = (
        r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{4}"
        r"|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{4}"
        r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})"
    )
    range_pat = re.compile(
        rf"((?:online registration|submission of online application|registration of application|payment of fees?|dates for submission)[^.\n]{{0,100}}?(?:from|:)?\s*"
        rf"({date_tok})\s+(?:to|up\s+to|upto|–|-)\s+({date_tok}))",
        re.IGNORECASE,
    )

    for page_num, page_text in enumerate(pdf_pages, start=1):
        flat = re.sub(r"\s+", " ", page_text)
        for m_range in range_pat.finditer(flat):
            d1 = parse_indian_date_str(m_range.group(2))
            d2 = parse_indian_date_str(m_range.group(3))
            if d1 and not apply_start:
                apply_start = d1
                evidence.setdefault("apply_start", JobEvidenceItem(quote=_clip_quote(m_range.group(1)), page=page_num))
            if d2 and not last_date:
                last_date = d2
                evidence.setdefault("last_date", JobEvidenceItem(quote=_clip_quote(m_range.group(1)), page=page_num))
            if "fee" in m_range.group(1).lower() and d2 and not fee_last_date:
                fee_last_date = d2
                evidence.setdefault("fee_last_date", JobEvidenceItem(quote=_clip_quote(m_range.group(1)), page=page_num))

    rows = _page_lines(pdf_pages)
    for idx, (page_num, line) in enumerate(rows):
        low = line.lower()
        parts = [line]
        for offset in (1, 2):
            if idx + offset < len(rows) and rows[idx + offset][0] == page_num:
                parts.append(rows[idx + offset][1])
        window = " ".join(parts)
        win_low = window.lower()

        if not notif_date and page_num <= 2 and any(k in low for k in ("date:", "dated", "published on", "uploaded on", "दिनांक")) and "cut-off" not in low:
            for tok in DATE_TOKEN_RE.findall(window):
                parsed = parse_indian_date_str(tok)
                if parsed:
                    notif_date = parsed
                    evidence.setdefault("notification", JobEvidenceItem(quote=_clip_quote(window), page=page_num))
                    break

        is_cert_rule = any(w in win_low for w in ("certificate", "issued on or after", "cut-off", "print", "hard copy"))
        if not last_date and not is_cert_rule and any(
            k in low
            for k in (
                "last date",
                "closing date",
                "last day for applying",
                "अंतिम तिथि",
                "अंतिम तारीख",
            )
        ):
            dates_valid = [d for d in (parse_indian_date_str(t) for t in DATE_TOKEN_RE.findall(window)) if d]
            if dates_valid:
                last_date = dates_valid[-1]
                evidence.setdefault("last_date", JobEvidenceItem(quote=_clip_quote(window), page=page_num))

        if not apply_start and not is_cert_rule and any(
            k in low
            for k in (
                "commencement of on-line",
                "commencement of online",
                "opening date",
                "start date",
                "website link opens",
                "application link will be live",
                "आवेदन प्रारंभ",
            )
        ):
            for tok in DATE_TOKEN_RE.findall(window):
                parsed = parse_indian_date_str(tok)
                if parsed:
                    apply_start = parsed
                    evidence.setdefault("apply_start", JobEvidenceItem(quote=_clip_quote(window), page=page_num))
                    break

        if not fee_last_date and not is_cert_rule and "fee" in low and any(k in low for k in ("last date", "last day", "closing", "payment of fee")):
            dates_valid = [d for d in (parse_indian_date_str(t) for t in DATE_TOKEN_RE.findall(window)) if d]
            if dates_valid:
                fee_last_date = dates_valid[-1]
                evidence.setdefault("fee_last_date", JobEvidenceItem(quote=_clip_quote(window), page=page_num))

    if apply_start and last_date and last_date < apply_start:
        last_date = None

    return notif_date, apply_start, last_date, fee_last_date


def _extract_vacancies(
    pdf_pages: list[str],
    evidence: dict[str, JobEvidenceItem],
) -> int | None:
    patterns = (
        re.compile(r"(?:total\s+(?:no\.?\s+of\s+)?(?:vacancies|posts)|total\s+vacancies|कुल\s+पद|रिक्तियां)\s*[:\-–]?\s*(\d{1,5})\b", re.I),
        re.compile(r"\bTotal\s+(\d{2,5})\b"),
        re.compile(r"\b(\d{1,5})\s+(?:vacancies|posts)\b", re.I),
    )
    for page_num, page_text in enumerate(pdf_pages[:4], start=1):
        flat = re.sub(r"\s+", " ", page_text)
        for pat in patterns:
            for m in pat.finditer(flat):
                val = int(m.group(1))
                if 1 <= val <= 150000 and not (2020 <= val <= 2035):
                    snippet = flat[max(0, m.start() - 30) : min(len(flat), m.end() + 40)]
                    evidence.setdefault("vacancies", JobEvidenceItem(quote=_clip_quote(snippet), page=page_num))
                    return val
    return None


def _extract_age_rules(
    pdf_pages: list[str],
    evidence: dict[str, JobEvidenceItem],
) -> tuple[int | None, int | None, str | None, str | None, str | None, list[ExtractedRelaxationItem]]:
    age_min: int | None = None
    age_max: int | None = None
    age_as_on: str | None = None
    born_from: str | None = None
    born_to: str | None = None
    relax_map: dict[str, int] = {}

    for page_num, page_text in enumerate(pdf_pages, start=1):
        flat = re.sub(r"\s+", " ", page_text)

        if born_from is None or born_to is None:
            m_born = re.search(
                r"born\s+not\s+earlier\s+than\s+([0-9./A-Za-z,\s-]+?)\s+and\s+not\s+later\s+than\s+([0-9./A-Za-z,\s-]+?)(?:\.|\)|$)",
                flat,
                re.I,
            )
            if m_born:
                bf = parse_indian_date_str(m_born.group(1))
                bt = parse_indian_date_str(m_born.group(2))
                if bf and bt:
                    born_from, born_to = bf, bt
                    evidence.setdefault("age", JobEvidenceItem(quote=_clip_quote(m_born.group(0)), page=page_num))

        if age_min is None and age_max is None:
            m_range = re.search(
                r"(?:not\s+below\s+(\d{2})\s+years?\s+and\s+not\s+above\s+(\d{2})\s+years?|"
                r"(?:age(?:\s+limit)?|आयु सीमा)\s*[:\-–]?\s*(?:minimum\s*[:\-]?\s*)?(\d{2})(?:\s*years?)?\s*(?:to|-|–|and|maximum\s*[:\-]?\s*)\s*(\d{2})\s*years?)",
                flat,
                re.I,
            )
            if m_range:
                g1 = m_range.group(1) or m_range.group(3)
                g2 = m_range.group(2) or m_range.group(4)
                lo, hi = int(g1), int(g2)
                if 14 <= lo < hi <= 65:
                    age_min, age_max = lo, hi
                    evidence.setdefault("age", JobEvidenceItem(quote=_clip_quote(m_range.group(0)), page=page_num))

        if age_min is None:
            m_min = re.search(
                r"(?:not\s+below|minimum\s+age|min\.?\s*age)\s*[:\-–]?\s*(\d{2})\s*(?:years?|yrs\.?)",
                flat,
                re.I,
            )
            if m_min:
                val = int(m_min.group(1))
                if 14 <= val <= 65:
                    age_min = val
                    evidence.setdefault("age", JobEvidenceItem(quote=_clip_quote(m_min.group(0)), page=page_num))

        if age_max is None:
            m_max = re.search(
                r"(?:not\s+above|upper\s+age(?:\s+limit)?|maximum\s+age|max\.?\s*age|for\s+unreserved(?:\s*/\s*ews)?\s+category)\s*[:\-–]?\s*(\d{2})\s*years?",
                flat,
                re.I,
            )
            if m_max:
                val = int(m_max.group(1))
                if 18 <= val <= 65 and (age_min is None or val > age_min):
                    age_max = val
                    evidence.setdefault("age", JobEvidenceItem(quote=_clip_quote(m_max.group(0)), page=page_num))
            if age_max is None:
                m_max2 = re.search(r"Maximum\s*[:\-–]?\s*(\d{2})\s*(?:years?)?", flat, re.I)
                if m_max2 and "age" in flat[max(0, m_max2.start() - 40) : m_max2.end() + 20].lower():
                    val = int(m_max2.group(1))
                    if 18 <= val <= 65 and (age_min is None or val > age_min):
                        age_max = val
                        evidence.setdefault("age", JobEvidenceItem(quote=_clip_quote(m_max2.group(0)), page=page_num))

        if age_as_on is None:
            m_ason = re.search(
                r"(?:age[^.]{0,60}?(?:as\s+on|cut-?off\s+date)|(?:as\s+on|cut-?off\s+date)\s*\(?)"
                r"[:\-–\s]*(\d{1,2}[./-]\d{1,2}[./-]\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]{3,9},?\s+\d{4})",
                flat,
                re.I,
            )
            if m_ason:
                parsed = parse_indian_date_str(m_ason.group(1))
                if parsed:
                    age_as_on = parsed
                    evidence.setdefault("age_as_on", JobEvidenceItem(quote=_clip_quote(m_ason.group(0)), page=page_num))

        if "relaxation" in flat.lower() or "छूट" in flat:
            for clause in re.split(r"[.;,\n]+", flat):
                c_low = clause.lower()
                if "year" not in c_low:
                    continue
                is_pwbd_clause = "pwbd" in c_low or "pwd" in c_low or "benchmark disabilit" in c_low
                if not is_pwbd_clause:
                    if "OBC" not in relax_map:
                        mo = re.search(r"\bOBC(?:\s*\(NCL\))?[^\d]{0,30}?(\d{1,2})\s*years?", clause, re.I)
                        if mo and 1 <= int(mo.group(1)) <= 10:
                            relax_map["OBC"] = int(mo.group(1))
                    if "SC" not in relax_map:
                        ms = re.search(r"\bSC(?:\s*/\s*ST)?[^\d]{0,30}?(\d{1,2})\s*years?", clause, re.I)
                        if ms and 1 <= int(ms.group(1)) <= 10:
                            relax_map["SC"] = int(ms.group(1))
                    if "ST" not in relax_map:
                        mt = re.search(r"\b(?:SC\s*/\s*)?ST[^\d]{0,30}?(\d{1,2})\s*years?", clause, re.I)
                        if mt and 1 <= int(mt.group(1)) <= 10:
                            relax_map["ST"] = int(mt.group(1))
                elif "PwBD" not in relax_map:
                    mp = re.search(r"\b(\d{1,2})\s*years?", clause, re.I)
                    if mp and 5 <= int(mp.group(1)) <= 15:
                        relax_map["PwBD"] = int(mp.group(1))

    relaxation = [ExtractedRelaxationItem(category=k, years=v) for k, v in relax_map.items()]
    return age_min, age_max, age_as_on, born_from, born_to, relaxation


def _extract_qualification(
    pdf_pages: list[str],
    evidence: dict[str, JobEvidenceItem],
) -> tuple[QualificationLevel | None, list[str], list[str], str | None]:
    qual_rows: list[tuple[int, str]] = []
    for page_num, line in _page_lines(pdf_pages):
        low = line.lower()
        if any(
            k in low
            for k in (
                "qualification",
                "educational",
                "eligibility",
                "matriculation",
                "ssc examination",
                "graduate",
                "bachelor",
                "master",
                "diploma",
                "b.tech",
                "b.e.",
                "mbbs",
                "nursing",
                "ncvt",
                "iti",
                "योग्यता",
                "स्नातक",
            )
        ):
            qual_rows.append((page_num, line))

    block_text = "\n".join(line for _, line in qual_rows[:60])
    degrees: list[str] = []
    for deg_label, pat in DEGREE_RULES:
        if pat.search(block_text):
            degrees.append(deg_label)

    low_block = block_text.lower()
    min_level: QualificationLevel | None = None
    if any(k in low_block for k in ("bachelor", "graduate", "graduation", "degree of a recogni", "b.tech", "b.e.", "mbbs", "llb", "स्नातक")):
        min_level = "graduate"
    elif any(k in low_block for k in ("master’s degree", "master's degree", "masters degree", "post graduate", "postgraduate", "m.tech", "m.e.", "mca", "mba", "pgdm", "स्नातकोत्तर")):
        min_level = "postgraduate"
    elif any(k in low_block for k in ("diploma", "polytechnic", "डिप्लोमा")):
        min_level = "diploma"
    elif any(k in low_block for k in (" iti ", "iti/", "ncvt", "ntc", "nac", "आईटीआई")):
        min_level = "iti"
    elif any(k in low_block for k in ("10+2", "intermediate", "12th", "senior secondary", "higher secondary", "hsc", "12वीं")):
        min_level = "12th"
    elif any(k in low_block for k in ("10th", "matriculation", "matric", "ssc examination passed", "high school", "10वीं")):
        min_level = "10th"

    extra: list[str] = []
    if re.search(r"\bexperience\b|\byears.*service\b|\bapproved service\b", low_block):
        extra.append("Work/service experience required (see notification)")
    if re.search(r"\btyping\b|\bshorthand\b|\bstenograph", low_block):
        extra.append("Typing / shorthand skill test")
    if re.search(r"\bdriving\s+licen[cs]e\b", low_block):
        extra.append("Valid driving licence")

    qual_summary: str | None = None
    for page_num, line in qual_rows:
        if any(
            k in line.lower()
            for k in (
                "degree",
                "bachelor",
                "master",
                "b.tech",
                "b.e",
                "diploma",
                "matriculation",
                "ssc examination",
                "ncvt",
                "graduate",
                "qualification",
                "approved service",
            )
        ) and len(line) >= 18:
            qual_summary = _clip_quote(line, 200)
            evidence.setdefault("qualification", JobEvidenceItem(quote=qual_summary, page=page_num))
            break

    return min_level, degrees, extra, qual_summary


def _extract_fees(
    pdf_pages: list[str],
    evidence: dict[str, JobEvidenceItem],
) -> list[ExtractedFeeItem]:
    fees: dict[str, int] = {}
    fee_pat = re.compile(
        r"(?:application\s+fee(?:s)?(?:\s+and\s+intimation\s+charges)?|examination\s+fee|fee\s+payable|application\s+fees?)"
        r"[^\n]{0,220}",
        re.I,
    )
    for page_num, page_text in enumerate(pdf_pages, start=1):
        flat = re.sub(r"\s+", " ", page_text)
        for m_fee in fee_pat.finditer(flat):
            clause = m_fee.group(0)
            amt_match = re.search(r"(?:Rs\.?|₹|INR)?\s*(\d{2,4})\s*/-", clause, re.I) or re.search(
                r"(?:Rs\.?|₹|INR)\s*(\d{2,4})\b", clause, re.I
            )
            if not amt_match:
                continue
            amt = int(amt_match.group(1))
            if not (10 <= amt <= 5000):
                continue
            c_low = clause.lower()
            if any(k in c_low for k in ("general", "ur", "obc", "ews")):
                fees.setdefault("General", amt)
                if "obc" in c_low:
                    fees.setdefault("OBC", amt)
                if "ews" in c_low:
                    fees.setdefault("EWS", amt)
            else:
                fees.setdefault("General", amt)
            if any(k in c_low for k in ("no fee", "no fees", "nil", "exempted", "not required to pay")):
                for cat in ("SC", "ST", "PwBD"):
                    if cat.lower() in c_low:
                        fees.setdefault(cat, 0)
            evidence.setdefault("fee", JobEvidenceItem(quote=_clip_quote(clause), page=page_num))
            return [ExtractedFeeItem(category=k, amount=v) for k, v in fees.items()]
    return []


def _extract_gate_and_selection(
    pdf_pages: list[str],
    notice_title: str,
) -> tuple[ExtractedGate | None, list[str], JobType | None]:
    # Judge apprentice/contract strictly from the title and top heading, never eligibility/past-training text
    head_lines = "\n".join(pdf_pages[0].splitlines()[:20]) if pdf_pages else ""
    head_low = (notice_title + "\n" + head_lines).lower()

    job_type: JobType | None = None
    if any(k in head_low for k in ("apprentice", "apprenticeship", "अप्रेंटिस")):
        job_type = "apprentice"
    elif any(k in head_low for k in ("fixed term employment", "contractual", "on contract basis", "contract basis")):
        job_type = "contract"
    elif "regular" in head_low:
        job_type = "regular"

    early_pages = "\n".join(pdf_pages[:4])
    gate: ExtractedGate | None = None
    if re.search(r"\bvalid\s+(?:score\s+in\s+)?gate\b|\bthrough\s+gate[- ]?202\d\b", early_pages, re.I):
        years = sorted({int(y) for y in re.findall(r"GATE[- ]?(202[3-7])", early_pages, re.I)})
        paper_candidates = re.findall(r"\b([A-Z]{2})\b", early_pages)
        papers = sorted({p for p in paper_candidates if p in GATE_PAPER_CODES})
        gate = ExtractedGate(required=True, papers=papers, years=years)

    all_text_low = "\n".join(pdf_pages[:16]).lower()
    selection: list[str] = []
    for label, kws in (
        ("Computer Based Examination", ("computer based examination", "computer based test", "cbt")),
        ("Online Written Test", ("online written test", "online test", "written test", "written examination")),
        ("Prelims", ("preliminary examination", "prelims")),
        ("Mains", ("main examination", "mains")),
        ("Skill / Trade Test", ("skill test", "trade test", "practical test", "typing test")),
        ("Group Discussion", ("group discussion",)),
        ("Interview", ("personal interview", "interview")),
        ("Physical Test", ("physical standard", "physical efficiency", "pet/pst")),
    ):
        if any(kw in all_text_low for kw in kws):
            selection.append(label)

    return gate, selection, job_type


def extract_local_from_pages(
    pdf_pages: list[str],
    notice_title: str,
    organization: str,
    default_fields: list[JobField] | None = None,
) -> list[ExtractedPost]:
    """Extract structured recruitment fields locally from PDF pages with zero AI calls."""
    if not pdf_pages:
        return []

    evidence_map: dict[str, JobEvidenceItem] = {}
    notif_date, apply_start, last_date, fee_last_date = _extract_dates_and_evidence(pdf_pages, evidence_map)
    vacancies = _extract_vacancies(pdf_pages, evidence_map)
    age_min, age_max, age_as_on, born_from, born_to, relaxation = _extract_age_rules(pdf_pages, evidence_map)
    min_level, degrees, extra_rules, qual_text = _extract_qualification(pdf_pages, evidence_map)
    fee_items = _extract_fees(pdf_pages, evidence_map)
    gate, selection, job_type = _extract_gate_and_selection(pdf_pages, notice_title)

    combined_low = (notice_title + " " + organization + " " + "\n".join(pdf_pages[:2])).lower()
    detected_fields: list[JobField] = list(default_fields or [])
    for field_name, keywords in FIELD_KEYWORD_RULES:
        if (
            any(re.search(rf"\b{re.escape(kw)}\b", combined_low) for kw in keywords)
            and field_name not in detected_fields
        ):
            detected_fields.append(field_name)
    if not detected_fields:
        detected_fields = ["PSU"]

    pay: str | None = None
    m_pay = re.search(
        r"(?:pay\s+(?:scale|level|matrix)|basic\s+pay)\s*[:\-–]?\s*([^\n]{4,60})",
        "\n".join(pdf_pages[:6]),
        re.I,
    )
    if m_pay:
        pay = _clip_quote(m_pay.group(1), 70)

    exams: list[JobExamDate] = []
    m_exam = re.search(
        r"(?:schedule of|tentative date of|online written test[^.\n]{0,40}?)[^:\n]{0,50}?\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,-]*202\d)",
        "\n".join(pdf_pages[:8]),
        re.I,
    )
    if m_exam:
        exams.append(JobExamDate(name="Exam / Test", when=m_exam.group(1).strip()))

    evidence_list = [
        ExtractedEvidenceField(field_name=k, quote=v.quote, page=v.page)
        for k, v in evidence_map.items()
    ]

    return [
        ExtractedPost(
            title=notice_title.strip(),
            organization=organization.strip(),
            job_type=job_type,
            fields=detected_fields[:4],
            states=["ALL"],
            vacancies=vacancies,
            min_level=min_level,
            degrees=degrees,
            streams=[],
            extra_rules=extra_rules,
            qualification_text=qual_text,
            age_min=age_min,
            age_max=age_max,
            age_as_on=age_as_on,
            born_from=born_from,
            born_to=born_to,
            relaxation=relaxation,
            fee=fee_items,
            pay=pay,
            selection=selection,
            gate=gate,
            notification_date=notif_date,
            apply_start=apply_start,
            last_date=last_date,
            fee_last_date=fee_last_date,
            exams=exams,
            how_to_apply=[],
            evidence=evidence_list,
        )
    ]
