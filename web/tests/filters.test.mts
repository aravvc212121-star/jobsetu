import test from "node:test";
import assert from "node:assert/strict";
import {
  DEFAULT_FILTERS,
  filterAndSortJobs,
  filtersToSearchParams,
  searchParamsToFilters,
} from "@/lib/filters";
import type { JobSummary } from "@/types/job";

function jobFixture(id: string, overrides: Partial<JobSummary> = {}): JobSummary {
  return {
    id,
    slug: id,
    title: `Job ${id}`,
    organization: "Test Org",
    source: "test",
    employer_type: "central",
    psu_category: null,
    job_type: "regular",
    fields: ["SSC"],
    states: ["ALL"],
    vacancies: 50,
    qualification: { min_level: "graduate", degrees: [], streams: [], extra: [] },
    qualification_text: "Any graduate",
    age: { min: 18, max: 30, as_on: "2027-01-01", born_from: null, born_to: null, relaxation: {} },
    gate: null,
    dates: { notification: "2026-12-10", apply_start: "2026-12-10", last_date: "2027-01-10" },
    links: { apply: null },
    published_at: "2026-12-10T10:00:00+05:30",
    updated_at: "2026-12-10T10:00:00+05:30",
    is_sample: true,
    ...overrides,
  };
}

test("filterAndSortJobs combines within-group with OR and across groups with AND", () => {
  const jobs: JobSummary[] = [
    jobFixture("bank-grad", { fields: ["Banking"], qualification: { min_level: "graduate", degrees: [], streams: [], extra: [] } }),
    jobFixture("ssc-10th", { fields: ["SSC"], qualification: { min_level: "10th", degrees: [], streams: [], extra: [] } }),
    jobFixture("rail-iti", { fields: ["Railways"], qualification: { min_level: "iti", degrees: [], streams: [], extra: [] } }),
  ];

  // OR within fields: Banking OR SSC
  const orFields = filterAndSortJobs(
    jobs,
    { ...DEFAULT_FILTERS, fields: ["Banking", "SSC"] },
    "2026-12-18"
  );
  assert.deepEqual(orFields.map((j) => j.id), ["bank-grad", "ssc-10th"]);

  // AND across groups: (Banking OR SSC) AND graduate
  const andQual = filterAndSortJobs(
    jobs,
    { ...DEFAULT_FILTERS, fields: ["Banking", "SSC"], quals: ["graduate"] },
    "2026-12-18"
  );
  assert.deepEqual(andQual.map((j) => j.id), ["bank-grad"]);
});

test("filterAndSortJobs hides closed jobs, keeps today & null dates, and handles ALL states", () => {
  const today = "2026-12-18";
  const jobs: JobSummary[] = [
    jobFixture("closed", { dates: { notification: "2026-11-01", apply_start: "2026-11-01", last_date: "2026-12-17" } }),
    jobFixture("closes-today", { states: ["ALL"], dates: { notification: "2026-12-01", apply_start: "2026-12-01", last_date: "2026-12-18" } }),
    jobFixture("up-only", { states: ["Uttar Pradesh"], dates: { notification: "2026-12-15", apply_start: "2026-12-15", last_date: "2027-01-05" } }),
    jobFixture("null-date", { states: ["Delhi"], dates: { notification: "2026-12-17", apply_start: null, last_date: null } }),
  ];

  const maharashtra = filterAndSortJobs(
    jobs,
    { ...DEFAULT_FILTERS, state: "Maharashtra" },
    today
  );
  assert.deepEqual(maharashtra.map((j) => j.id), ["closes-today"]);

  const up = filterAndSortJobs(
    jobs,
    { ...DEFAULT_FILTERS, state: "Uttar Pradesh" },
    today
  );
  assert.deepEqual(up.map((j) => j.id), ["closes-today", "up-only"]);

  const allOpen = filterAndSortJobs(jobs, DEFAULT_FILTERS, today);
  assert.deepEqual(allOpen.map((j) => j.id), ["closes-today", "up-only", "null-date"]);
});

test("filterAndSortJobs supports PSU category, job type, age check, and sorting", () => {
  const jobs: JobSummary[] = [
    jobFixture("ongc", {
      psu_category: "maharatna",
      job_type: "regular",
      age: { min: 18, max: 30, as_on: null, born_from: null, born_to: null, relaxation: {} },
      dates: { notification: "2026-12-17", apply_start: "2026-12-18", last_date: "2027-01-25" },
      published_at: "2026-12-18T00:00:00+05:30",
    }),
    jobFixture("bel", {
      psu_category: "navratna",
      job_type: "apprentice",
      age: { min: 18, max: 25, as_on: null, born_from: null, born_to: null, relaxation: {} },
      dates: { notification: "2026-12-16", apply_start: "2026-12-16", last_date: "2027-01-10" },
      published_at: "2026-12-16T10:00:00+05:30",
    }),
  ];

  // Quick age 28 drops BEL (max 25)
  const age28 = filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, age: 28 }, "2026-12-18");
  assert.deepEqual(age28.map((j) => j.id), ["ongc"]);

  // PSU filter + job type filter
  const navratna = filterAndSortJobs(
    jobs,
    { ...DEFAULT_FILTERS, psuCategories: ["navratna"], jobTypes: ["apprentice"] },
    "2026-12-18"
  );
  assert.deepEqual(navratna.map((j) => j.id), ["bel"]);

  // Sort by last_date puts BEL (Jan 10) first; sort by newest puts ONGC (Dec 18) first
  assert.deepEqual(
    filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, sort: "last_date" }, "2026-12-18").map((j) => j.id),
    ["bel", "ongc"]
  );
  assert.deepEqual(
    filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, sort: "newest" }, "2026-12-18").map((j) => j.id),
    ["ongc", "bel"]
  );
});

test("URL search params round-trip filters cleanly and ignore invalid values", () => {
  const input = {
    ...DEFAULT_FILTERS,
    q: "clerk",
    quals: ["graduate" as const],
    fields: ["Banking" as const, "SSC" as const],
    psuCategories: ["maharatna" as const],
    jobTypes: ["regular" as const],
    state: "Delhi",
    age: 24,
    sort: "newest" as const,
    page: 2,
  };

  const qs = filtersToSearchParams(input);
  const parsed = searchParamsToFilters(qs);
  assert.deepEqual(parsed, input);

  const badParams = new URLSearchParams("age=notanumber&page=0&sort=weird");
  const safe = searchParamsToFilters(badParams);
  assert.equal(safe.age, null);
  assert.equal(safe.page, 1);
  assert.equal(safe.sort, "last_date");
});

test("keyword search matches title, organization, field, and qualification text", () => {
  const jobs: JobSummary[] = [
    jobFixture("ibps", {
      title: "Clerk (CSA)",
      organization: "Institute of Banking Personnel Selection",
      fields: ["Banking"],
      qualification_text: "Bachelor's degree with local language proficiency",
    }),
    jobFixture("rrb", {
      title: "Assistant Loco Pilot",
      organization: "Railway Recruitment Boards",
      fields: ["Railways"],
      qualification_text: "10th Pass with ITI",
    }),
  ];

  assert.deepEqual(
    filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, q: "Personnel" }, "2026-12-18").map((j) => j.id),
    ["ibps"]
  );
  assert.deepEqual(
    filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, q: "local language" }, "2026-12-18").map((j) => j.id),
    ["ibps"]
  );
  assert.deepEqual(
    filterAndSortJobs(jobs, { ...DEFAULT_FILTERS, q: "Railways ITI" }, "2026-12-18").map((j) => j.id),
    ["rrb"]
  );
});
