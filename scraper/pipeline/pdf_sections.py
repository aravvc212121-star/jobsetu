from __future__ import annotations

from dataclasses import dataclass

SECTION_KEYWORD_GROUPS: dict[str, tuple[str, ...]] = {
    "posts_vacancies": (
        "post",
        "posts",
        "name of post",
        "vacancy",
        "vacancies",
        "number of vacancies",
        "tentative vacancies",
        "pay scale",
        "pay level",
        "pay matrix",
        "पद",
        "पदों",
        "पद का नाम",
        "रिक्ति",
        "रिक्तियां",
        "कुल पद",
        "वेतनमान",
    ),
    "qualification": (
        "educational qualification",
        "essential qualification",
        "qualification",
        "eligibility",
        "degree",
        "diploma",
        "matriculation",
        "10+2",
        "intermediate",
        "iti",
        "gate",
        "शैक्षिक योग्यता",
        "योग्यता",
        "अर्हता",
        "पात्रता",
        "स्नातक",
    ),
    "age_relaxation": (
        "age limit",
        "age limits",
        "upper age",
        "minimum age",
        "born not earlier",
        "born not later",
        "age relaxation",
        "relaxation",
        "ex-servicemen",
        "pwbd",
        "आयु सीमा",
        "आयु",
        "छूट",
        "अधिकतम आयु",
    ),
    "fee": (
        "fee",
        "application fee",
        "examination fee",
        "exempted from payment",
        "शुल्क",
        "आवेदन शुल्क",
        "परीक्षा शुल्क",
    ),
    "dates": (
        "last date",
        "closing date",
        "commencement",
        "important dates",
        "date of examination",
        "submission of applications",
        "अंतिम तिथि",
        "अंतिम तारीख",
        "आवेदन प्रारंभ",
        "परीक्षा तिथि",
    ),
    "selection": (
        "selection",
        "scheme of examination",
        "plan of examination",
        "written test",
        "interview",
        "physical",
        "medical",
        "चयन प्रक्रिया",
        "परीक्षा योजना",
        "साक्षात्कार",
    ),
    "how_to_apply": (
        "how to apply",
        "procedure for applying",
        "online application",
        "आवेदन कैसे करें",
    ),
}


@dataclass
class SelectedSections:
    prompt_text: str
    included_pages: list[int]
    estimated_tokens: int


def estimate_tokens(text: str) -> int:
    """Conservative token estimate (~3.5 chars per token for English + Devanagari PDF text)."""
    if not text:
        return 0
    return max(1, int(len(text) / 3.5))


def score_page_sections(page_text: str) -> tuple[int, list[str]]:
    lowered = page_text.lower()
    score = 0
    matched_groups: list[str] = []
    for group_name, keywords in SECTION_KEYWORD_GROUPS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > 0:
            matched_groups.append(group_name)
            score += 3 + min(hits, 4)
    return score, matched_groups


def _format_page_block(page_num: int, text: str, max_chars: int) -> str:
    body = text.strip()
    if len(body) > max_chars:
        body = body[:max_chars].rstrip() + "\n[...truncated section...]"
    return f"--- PAGE {page_num} ---\n{body}"


def select_pdf_sections(
    pdf_pages: list[str],
    target_input_tokens: int = 4500,
    already_sent_pages: set[int] | None = None,
    additional_sections_only: int = 0,
) -> SelectedSections:
    """Select first 2 pages + keyword-matched sections up to ~4,500 tokens, or 1+ extra unsent sections."""
    if not pdf_pages:
        return SelectedSections(prompt_text="", included_pages=[], estimated_tokens=0)

    already_sent = already_sent_pages or set()
    char_budget = max(2500, int(target_input_tokens * 3.5))

    if additional_sections_only > 0:
        candidates: list[tuple[int, int]] = []
        for idx, text in enumerate(pdf_pages):
            page_num = idx + 1
            if page_num in already_sent or not text.strip():
                continue
            score, _ = score_page_sections(text)
            candidates.append((score, page_num))

        candidates.sort(key=lambda item: (-item[0], item[1]))
        chosen = [page_num for _score, page_num in candidates[:additional_sections_only]]
        blocks = [
            _format_page_block(p, pdf_pages[p - 1], char_budget)
            for p in sorted(chosen)
        ]
        joined = "\n\n".join(blocks)
        return SelectedSections(
            prompt_text=joined,
            included_pages=sorted(chosen),
            estimated_tokens=estimate_tokens(joined),
        )

    selected_nums: list[int] = []
    used_chars = 0

    # Always include the first two pages (if present)
    for page_num in (1, 2):
        if page_num <= len(pdf_pages) and pdf_pages[page_num - 1].strip():
            block = _format_page_block(page_num, pdf_pages[page_num - 1], min(5500, char_budget // 2))
            selected_nums.append(page_num)
            used_chars += len(block) + 2

    # Score all remaining pages by recruitment section keywords
    scored: list[tuple[int, int]] = []
    for idx in range(2, len(pdf_pages)):
        page_num = idx + 1
        text = pdf_pages[idx].strip()
        if not text:
            continue
        score, _groups = score_page_sections(text)
        if score > 0:
            scored.append((score, page_num))

    scored.sort(key=lambda item: (-item[0], item[1]))

    for _score, page_num in scored:
        remaining = char_budget - used_chars
        if remaining < 600:
            break
        block = _format_page_block(page_num, pdf_pages[page_num - 1], min(4200, remaining))
        selected_nums.append(page_num)
        used_chars += len(block) + 2

    selected_sorted = sorted(set(selected_nums))
    final_blocks: list[str] = []
    running_chars = 0
    for p in selected_sorted:
        remaining = max(800, char_budget - running_chars)
        per_page_cap = 5500 if p <= 2 else min(4200, remaining)
        block = _format_page_block(p, pdf_pages[p - 1], per_page_cap)
        final_blocks.append(block)
        running_chars += len(block) + 2

    joined = "\n\n".join(final_blocks)
    return SelectedSections(
        prompt_text=joined,
        included_pages=selected_sorted,
        estimated_tokens=estimate_tokens(joined),
    )
