export type QualificationLevel =
  | "10th"
  | "12th"
  | "iti"
  | "diploma"
  | "graduate"
  | "postgraduate";

export type KnownDegree =
  | "B.Tech/B.E."
  | "MBBS"
  | "B.Sc Nursing"
  | "B.Pharm"
  | "B.Ed"
  | "LLB";

export type JobField =
  | "Railways"
  | "Banking"
  | "SSC"
  | "UPSC"
  | "Defence"
  | "Police"
  | "Teaching"
  | "PSU"
  | "Health"
  | "State PSC";

export type EmployerType = "central" | "state" | "psu" | "bank" | "other";

export type PsuCategory =
  | "maharatna"
  | "navratna"
  | "miniratna-1"
  | "miniratna-2"
  | "other";

export type JobType = "regular" | "contract" | "apprentice";

export interface JobQualification {
  min_level: QualificationLevel | null;
  degrees: string[];
  streams: string[];
  extra: string[];
}

export interface JobAgeRules {
  min: number | null;
  max: number | null;
  as_on: string | null;
  born_from: string | null;
  born_to: string | null;
  relaxation: Record<string, number>;
}

export interface JobExamDate {
  name: string;
  when: string;
}

export interface JobDates {
  notification: string | null;
  apply_start: string | null;
  last_date: string | null;
  fee_last_date: string | null;
  exams: JobExamDate[];
}

export interface JobGateRequirement {
  required: boolean;
  papers: string[];
  years: number[];
}

export interface JobLinks {
  apply: string | null;
  notification_pdf: string | null;
  website: string | null;
}

export interface JobEvidenceItem {
  quote: string;
  page: number;
}

export interface JobRecord {
  id: string;
  slug: string;
  title: string;
  organization: string;
  source: string;
  employer_type: EmployerType;
  psu_category: PsuCategory | null;
  job_type: JobType;
  fields: JobField[];
  states: string[];
  vacancies: number | null;
  qualification: JobQualification;
  qualification_text: string | null;
  age: JobAgeRules;
  fee: Record<string, number> | null;
  pay: string | null;
  selection: string[];
  gate: JobGateRequirement | null;
  dates: JobDates;
  how_to_apply: string[];
  links: JobLinks;
  evidence: Record<string, JobEvidenceItem>;
  source_hash: string;
  published_at: string | null;
  updated_at: string | null;
  last_checked_at?: string | null;
  is_sample: boolean;
}

export interface JobSummary {
  id: string;
  slug: string;
  title: string;
  organization: string;
  source: string;
  employer_type: EmployerType;
  psu_category: PsuCategory | null;
  job_type: JobType;
  fields: JobField[];
  states: string[];
  vacancies: number | null;
  qualification: JobQualification;
  qualification_text: string | null;
  age: JobAgeRules;
  gate: JobGateRequirement | null;
  dates: {
    notification: string | null;
    apply_start: string | null;
    last_date: string | null;
  };
  links: {
    apply: string | null;
  };
  published_at: string | null;
  updated_at: string | null;
  last_checked_at?: string | null;
  is_sample: boolean;
}

export type CandidateCategory = "General" | "OBC" | "SC" | "ST" | "EWS";

export interface UserProfile {
  qualificationLevel: QualificationLevel;
  degrees: string[];
  stream: string;
  dob: string;
  category: CandidateCategory;
  domicileState: string;
  pwbd: boolean;
  exServiceman: boolean;
  gatePaper: string;
  gateYear: string;
}

export type EligibilityStatus =
  | "eligible"
  | "check_conditions"
  | "almost_eligible"
  | "not_eligible";

export interface EligibilityAssessment {
  status: EligibilityStatus;
  reasons: string[];
  missingNote?: string;
}

export interface SourceCatalogItem {
  id: string;
  name: string;
  url: string | null;
  enabled: boolean;
  last_checked: string | null;
  status: string;
}

export interface SourceCatalogGroup {
  category: string;
  description: string;
  sources: SourceCatalogItem[];
}

export interface SourcesCatalog {
  last_updated: string | null;
  coverage_note: string;
  groups: SourceCatalogGroup[];
}
