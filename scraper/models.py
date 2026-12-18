from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


QualificationLevel = Literal[
    "10th",
    "12th",
    "iti",
    "diploma",
    "graduate",
    "postgraduate",
]

JobField = Literal[
    "Railways",
    "Banking",
    "SSC",
    "UPSC",
    "Defence",
    "Police",
    "Teaching",
    "PSU",
    "Health",
    "State PSC",
]

EmployerType = Literal["central", "state", "psu", "bank", "other"]

PsuCategory = Literal[
    "maharatna",
    "navratna",
    "miniratna-1",
    "miniratna-2",
    "other",
]

JobType = Literal["regular", "contract", "apprentice"]

FieldStatus = Literal["OK", "Check"]

KNOWN_SPECIFIC_DEGREES = [
    "B.Tech/B.E.",
    "MBBS",
    "B.Sc Nursing",
    "B.Pharm",
    "B.Ed",
    "LLB",
]


class JobQualification(BaseModel):
    min_level: QualificationLevel | None = None
    degrees: list[str] = Field(default_factory=list)
    streams: list[str] = Field(default_factory=list)
    extra: list[str] = Field(default_factory=list)


class JobAgeRules(BaseModel):
    min: int | None = None
    max: int | None = None
    as_on: str | None = None
    born_from: str | None = None
    born_to: str | None = None
    relaxation: dict[str, int] = Field(default_factory=dict)


class JobExamDate(BaseModel):
    name: str
    when: str


class JobDates(BaseModel):
    notification: str | None = None
    apply_start: str | None = None
    last_date: str | None = None
    fee_last_date: str | None = None
    exams: list[JobExamDate] = Field(default_factory=list)


class JobGateRequirement(BaseModel):
    required: bool = False
    papers: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)


class JobLinks(BaseModel):
    apply: str | None = None
    notification_pdf: str | None = None
    website: str | None = None

    @field_validator("apply", "notification_pdf", "website")
    @classmethod
    def check_http_scheme(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        lowered = value.strip().lower()
        if not (lowered.startswith("http://") or lowered.startswith("https://")):
            raise ValueError(f"Only http/https links are allowed, got: {value}")
        return value.strip()


class JobEvidenceItem(BaseModel):
    quote: str = ""
    page: int = 1


class JobRecord(BaseModel):
    id: str
    slug: str
    title: str
    organization: str
    source: str
    employer_type: EmployerType = "central"
    psu_category: PsuCategory | None = None
    job_type: JobType = "regular"
    fields: list[JobField] = Field(default_factory=list)
    states: list[str] = Field(default_factory=lambda: ["ALL"])
    vacancies: int | None = None
    qualification: JobQualification = Field(default_factory=JobQualification)
    qualification_text: str | None = None
    age: JobAgeRules = Field(default_factory=JobAgeRules)
    fee: dict[str, int] | None = None
    pay: str | None = None
    selection: list[str] = Field(default_factory=list)
    gate: JobGateRequirement | None = None
    dates: JobDates = Field(default_factory=JobDates)
    how_to_apply: list[str] = Field(default_factory=list)
    links: JobLinks = Field(default_factory=JobLinks)
    evidence: dict[str, JobEvidenceItem] = Field(default_factory=dict)
    source_hash: str = ""
    published_at: str | None = None
    updated_at: str | None = None
    last_checked_at: str | None = None
    is_sample: bool = False


class RawNotice(BaseModel):
    source_id: str
    title: str
    notice_page_url: str
    pdf_url: str | None = None
    apply_url: str | None = None
    website_url: str | None = None
    notice_date: str | None = None
    last_date_hint: str | None = None
    advertisement_no: str | None = None
    organization: str | None = None
    fields_hint: list[JobField] = Field(default_factory=list)
    is_corrigendum: bool = False


class PendingReviewItem(BaseModel):
    job: JobRecord
    status: Literal["pending", "needs_fixing", "rejected"] = "pending"
    update_type: Literal["new", "update", "corrigendum", "cancellation"] = "new"
    target_job_id: str | None = None
    previous_job: JobRecord | None = None
    advertisement_no: str | None = None
    notice_page_url: str | None = None
    local_pdf_path: str | None = None
    pdf_pages: list[str] = Field(default_factory=list)
    ocr_pages: list[int] = Field(default_factory=list)
    field_status: dict[str, FieldStatus] = Field(default_factory=dict)
    validation_issues: list[str] = Field(default_factory=list)
    review_notes: str = ""
    created_at: str
    updated_at: str


class SourceConfig(BaseModel):
    id: str
    name: str
    category: str
    employer_type: EmployerType = "central"
    psu_category: PsuCategory | None = None
    start_url: str | None = None
    allowed_domains: list[str] = Field(default_factory=list)
    enabled: bool = False
    adapter: str = "careers"
    uses_js: bool = False
    default_fields: list[JobField] = Field(default_factory=list)
    last_checked: str | None = None
    status: str = ""


class SourceRunLog(BaseModel):
    source_id: str
    timestamp: str
    found: int = 0
    new: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    status: Literal["ok", "broken", "error"] = "ok"
    error: str | None = None
