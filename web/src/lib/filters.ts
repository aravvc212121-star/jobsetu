import type {
  JobField,
  JobSummary,
  JobType,
  PsuCategory,
  QualificationLevel,
} from "@/types/job";
import { getJobBadge } from "@/lib/dates";

export type SortOrder = "last_date" | "newest";

export interface JobFilters {
  q: string;
  quals: QualificationLevel[];
  degrees: string[];
  fields: JobField[];
  psuCategories: PsuCategory[];
  jobTypes: JobType[];
  state: string;
  age: number | null;
  sort: SortOrder;
  page: number;
}

export const DEFAULT_FILTERS: JobFilters = {
  q: "",
  quals: [],
  degrees: [],
  fields: [],
  psuCategories: [],
  jobTypes: [],
  state: "",
  age: null,
  sort: "last_date",
  page: 1,
};

function matchesKeyword(job: JobSummary, query: string): boolean {
  const normalized = query.trim().toLowerCase();
  if (!normalized) return true;
  const haystack = [
    job.title,
    job.organization,
    ...job.fields,
    job.qualification_text ?? "",
    ...job.qualification.degrees,
    ...job.qualification.streams,
  ]
    .join(" ")
    .toLowerCase();
  return normalized
    .split(/\s+/)
    .every((term) => haystack.includes(term));
}

function matchesQualificationOrDegree(
  job: JobSummary,
  quals: QualificationLevel[],
  degrees: string[]
): boolean {
  if (quals.length === 0 && degrees.length === 0) return true;

  const qualMatch =
    quals.length > 0 &&
    job.qualification.min_level !== null &&
    quals.includes(job.qualification.min_level);

  const degreeMatch =
    degrees.length > 0 &&
    job.qualification.degrees.some((deg) =>
      degrees.some((wanted) => wanted.toLowerCase() === deg.toLowerCase())
    );

  return qualMatch || degreeMatch;
}

export function filterAndSortJobs(
  jobs: JobSummary[],
  filters: JobFilters,
  todayIst: string | null
): JobSummary[] {
  const filtered = jobs.filter((job) => {
    if (todayIst) {
      const badge = getJobBadge(job.dates.last_date, job.published_at, todayIst);
      if (badge.isClosed) return false;
    }

    if (!matchesKeyword(job, filters.q)) return false;

    if (!matchesQualificationOrDegree(job, filters.quals, filters.degrees)) {
      return false;
    }

    if (
      filters.fields.length > 0 &&
      !job.fields.some((f) => filters.fields.includes(f))
    ) {
      return false;
    }

    if (filters.psuCategories.length > 0) {
      if (!job.psu_category || !filters.psuCategories.includes(job.psu_category)) {
        return false;
      }
    }

    if (
      filters.jobTypes.length > 0 &&
      !filters.jobTypes.includes(job.job_type)
    ) {
      return false;
    }

    if (filters.state && filters.state !== "ALL") {
      const matchesAllIndia = job.states.includes("ALL");
      const matchesState = job.states.some(
        (s) => s.toLowerCase() === filters.state.toLowerCase()
      );
      if (!matchesAllIndia && !matchesState) return false;
    }

    if (filters.age !== null && !Number.isNaN(filters.age)) {
      if (job.age.min !== null && filters.age < job.age.min) return false;
      if (job.age.max !== null && filters.age > job.age.max) return false;
    }

    return true;
  });

  return [...filtered].sort((a, b) => {
    if (filters.sort === "newest") {
      const aDate = a.published_at ?? a.dates.notification ?? "";
      const bDate = b.published_at ?? b.dates.notification ?? "";
      return bDate.localeCompare(aDate);
    }

    const aLast = a.dates.last_date;
    const bLast = b.dates.last_date;
    if (aLast && bLast) return aLast.localeCompare(bLast);
    if (aLast && !bLast) return -1;
    if (!aLast && bLast) return 1;
    return a.title.localeCompare(b.title);
  });
}

export function filtersToSearchParams(filters: JobFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q.trim()) params.set("q", filters.q.trim());
  if (filters.quals.length > 0) params.set("qual", filters.quals.join(","));
  if (filters.degrees.length > 0) params.set("degree", filters.degrees.join(","));
  if (filters.fields.length > 0) params.set("field", filters.fields.join(","));
  if (filters.psuCategories.length > 0) {
    params.set("psu", filters.psuCategories.join(","));
  }
  if (filters.jobTypes.length > 0) params.set("type", filters.jobTypes.join(","));
  if (filters.state && filters.state !== "ALL") params.set("state", filters.state);
  if (filters.age !== null && !Number.isNaN(filters.age)) {
    params.set("age", String(filters.age));
  }
  if (filters.sort !== "last_date") params.set("sort", filters.sort);
  if (filters.page > 1) params.set("page", String(filters.page));
  return params;
}

export function searchParamsToFilters(params: URLSearchParams): JobFilters {
  const splitList = (key: string): string[] => {
    const raw = params.get(key);
    if (!raw) return [];
    return raw
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean);
  };

  const ageRaw = params.get("age")?.trim() ?? "";
  const parsedAge = ageRaw ? Number(ageRaw) : null;
  const validAge =
    parsedAge !== null && Number.isInteger(parsedAge) && parsedAge > 0 && parsedAge <= 100
      ? parsedAge
      : null;
  const pageRaw = params.get("page");
  const parsedPage = pageRaw ? Math.max(1, Number.parseInt(pageRaw, 10) || 1) : 1;
  const sortRaw = params.get("sort");

  return {
    q: params.get("q") ?? "",
    quals: splitList("qual") as QualificationLevel[],
    degrees: splitList("degree"),
    fields: splitList("field") as JobField[],
    psuCategories: splitList("psu") as PsuCategory[],
    jobTypes: splitList("type") as JobType[],
    state: params.get("state") ?? "",
    age: validAge,
    sort: sortRaw === "newest" ? "newest" : "last_date",
    page: parsedPage,
  };
}
