import type { JobAgeRules, JobRecord, JobSummary, PsuCategory } from "@/types/job";
import { formatDisplayDate } from "@/lib/dates";

const SOURCE_BADGES: Record<string, string> = {
  ibps: "IBPS",
  ssc: "SSC",
  rrb: "RRB",
  upsc: "UPSC",
  upsssc: "UP",
  ongc: "ONGC",
  bel: "BEL",
  kvs: "KVS",
  sbi: "SBI",
  rbi: "RBI",
  aiims: "AIIMS",
  drdo: "DRDO",
};

const LEVEL_TAG_LABELS: Record<string, string> = {
  "10th": "10th",
  "12th": "12th",
  iti: "ITI",
  diploma: "Diploma",
  graduate: "Graduate",
  postgraduate: "Post Graduate",
};

const PSU_CATEGORY_LABELS: Record<PsuCategory, string> = {
  maharatna: "Maharatna PSU",
  navratna: "Navratna PSU",
  "miniratna-1": "Miniratna I PSU",
  "miniratna-2": "Miniratna II PSU",
  other: "PSU",
};

export function getOrgBadgeCode(job: Pick<JobSummary, "source" | "organization">): string {
  const mapped = SOURCE_BADGES[job.source.toLowerCase()];
  if (mapped) return mapped;
  const words = job.organization
    .replace(/[^A-Za-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter((w) => w.length > 0 && !["of", "and", "the", "for", "in"].includes(w.toLowerCase()));
  if (words.length === 1) {
    return words[0].slice(0, 4).toUpperCase();
  }
  return words
    .slice(0, 4)
    .map((w) => w[0].toUpperCase())
    .join("");
}

export function getLocationLabel(states: string[]): string {
  if (!states || states.length === 0) return "See notification";
  if (states.includes("ALL")) return "All India";
  if (states.length <= 2) return states.join(", ");
  return `${states.slice(0, 2).join(", ")} +${states.length - 2}`;
}

export function getEmployerSubtitle(
  job: Pick<JobSummary, "organization" | "employer_type" | "psu_category" | "states">
): string {
  const location = getLocationLabel(job.states);
  if (job.psu_category && PSU_CATEGORY_LABELS[job.psu_category]) {
    return `${job.organization} · ${PSU_CATEGORY_LABELS[job.psu_category]} · ${location}`;
  }
  return `${job.organization} · ${location}`;
}

export function getQualificationTag(job: Pick<JobSummary, "qualification">): string {
  if (job.qualification.degrees.length > 0) {
    return job.qualification.degrees[0];
  }
  if (job.qualification.min_level) {
    return LEVEL_TAG_LABELS[job.qualification.min_level] ?? job.qualification.min_level;
  }
  return "See notification";
}

export function getShortQualificationLine(
  job: Pick<JobSummary, "qualification" | "qualification_text">
): string {
  if (job.qualification_text) {
    return job.qualification_text.length > 48
      ? `${job.qualification_text.slice(0, 45).trimEnd()}...`
      : job.qualification_text;
  }
  return getQualificationTag(job);
}

export function formatAgeRange(age: JobAgeRules): string {
  if (age.min !== null && age.max !== null) {
    return `${age.min}–${age.max} years`;
  }
  if (age.max !== null) {
    return `Up to ${age.max} years`;
  }
  if (age.min !== null) {
    return `Min ${age.min} years`;
  }
  if (age.born_from && age.born_to) {
    return `Born ${formatDisplayDate(age.born_from)} to ${formatDisplayDate(age.born_to)}`;
  }
  return "See notification";
}

export function formatShortAge(age: JobAgeRules): string {
  if (age.min !== null && age.max !== null) {
    return `Age ${age.min}–${age.max}`;
  }
  if (age.max !== null) {
    return `Age up to ${age.max}`;
  }
  if (age.min !== null) {
    return `Age ${age.min}+`;
  }
  return "Age: see notice";
}

export function formatFeeSummary(fee: Record<string, number> | null): string {
  if (!fee || Object.keys(fee).length === 0) return "See notification";
  const entries = Object.entries(fee);
  const allZero = entries.every(([, val]) => val === 0);
  if (allZero) return "No application fee";
  const grouped = new Map<number, string[]>();
  for (const [category, amount] of entries) {
    const list = grouped.get(amount) ?? [];
    list.push(category);
    grouped.set(amount, list);
  }
  return Array.from(grouped.entries())
    .sort((a, b) => b[0] - a[0])
    .map(([amount, cats]) =>
      amount === 0 ? `Nil (${cats.join("/")})` : `₹${amount} ${cats.join("/")}`
    )
    .join(" · ");
}

export function formatRelaxationSummary(relaxation: Record<string, number>): string {
  const entries = Object.entries(relaxation || {});
  if (entries.length === 0) return "None stated in summary (check official notification)";
  return entries.map(([k, v]) => `${k} ${v} yrs`).join(" · ");
}

export function formatJobTypeLabel(jobType: JobSummary["job_type"]): string {
  if (jobType === "regular") return "Regular";
  if (jobType === "contract") return "Contract";
  return "Apprentice";
}

export function formatPsuCategoryLabel(cat: PsuCategory | null): string | null {
  if (!cat) return null;
  return PSU_CATEGORY_LABELS[cat] ?? null;
}

export function isSafeHttpUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function toJobSummary(job: JobRecord): JobSummary {
  return {
    id: job.id,
    slug: job.slug,
    title: job.title,
    organization: job.organization,
    source: job.source,
    employer_type: job.employer_type,
    psu_category: job.psu_category,
    job_type: job.job_type,
    fields: job.fields,
    states: job.states,
    vacancies: job.vacancies,
    qualification: job.qualification,
    qualification_text: job.qualification_text,
    age: job.age,
    gate: job.gate,
    dates: {
      notification: job.dates.notification,
      apply_start: job.dates.apply_start,
      last_date: job.dates.last_date,
    },
    links: {
      apply: isSafeHttpUrl(job.links.apply) ? job.links.apply : null,
    },
    published_at: job.published_at,
    updated_at: job.updated_at,
    last_checked_at: job.last_checked_at ?? null,
    is_sample: job.is_sample,
  };
}
