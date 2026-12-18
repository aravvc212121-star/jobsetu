"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import type {
  JobField,
  JobSummary,
  JobType,
  PsuCategory,
  QualificationLevel,
} from "@/types/job";
import {
  INDIAN_STATES_AND_UTS,
  ITEMS_PER_PAGE,
  JOB_FIELDS,
  JOB_TYPES,
  PSU_CATEGORIES,
  QUALIFICATION_LEVELS,
  SPECIFIC_DEGREES,
} from "@/lib/constants";
import {
  DEFAULT_FILTERS,
  filterAndSortJobs,
  filtersToSearchParams,
  searchParamsToFilters,
  type JobFilters,
  type SortOrder,
} from "@/lib/filters";
import { useTodayIst } from "@/lib/useTodayIst";
import { JobCard } from "@/components/JobCard";

function toggleArrayItem<T>(list: T[], item: T): T[] {
  return list.includes(item)
    ? list.filter((x) => x !== item)
    : [...list, item];
}

function AllJobsClientInner({ jobs }: { jobs: JobSummary[] }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const todayIst = useTodayIst();

  const urlFilters = useMemo(
    () => searchParamsToFilters(new URLSearchParams(searchParams.toString())),
    [searchParams]
  );

  const [draft, setDraft] = useState<JobFilters>(urlFilters);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setDraft(urlFilters);
  }, [urlFilters]);

  const matchingJobs = useMemo(
    () => filterAndSortJobs(jobs, urlFilters, todayIst),
    [jobs, urlFilters, todayIst]
  );

  const totalPages = Math.max(1, Math.ceil(matchingJobs.length / ITEMS_PER_PAGE));
  const safePage = Math.min(urlFilters.page, totalPages);
  const paginatedJobs = matchingJobs.slice(
    (safePage - 1) * ITEMS_PER_PAGE,
    safePage * ITEMS_PER_PAGE
  );

  function pushFilters(next: JobFilters) {
    const qs = filtersToSearchParams(next).toString();
    router.push(qs ? `/jobs/?${qs}` : "/jobs/");
  }

  function handleApplyDraft(e: React.FormEvent) {
    e.preventDefault();
    pushFilters({ ...draft, page: 1 });
    setDrawerOpen(false);
  }

  function handleReset() {
    setDraft(DEFAULT_FILTERS);
    router.push("/jobs/");
    setDrawerOpen(false);
  }

  function handleSortChange(sort: SortOrder) {
    pushFilters({ ...urlFilters, sort, page: 1 });
  }

  function handlePageChange(page: number) {
    pushFilters({ ...urlFilters, page });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const activeChips: Array<{ key: string; label: string; onRemove: () => void }> = [];
  if (urlFilters.q.trim()) {
    activeChips.push({
      key: `q-${urlFilters.q}`,
      label: `Search: "${urlFilters.q.trim()}"`,
      onRemove: () => pushFilters({ ...urlFilters, q: "", page: 1 }),
    });
  }
  for (const qual of urlFilters.quals) {
    const label =
      QUALIFICATION_LEVELS.find((l) => l.value === qual)?.label ?? qual;
    activeChips.push({
      key: `qual-${qual}`,
      label,
      onRemove: () =>
        pushFilters({
          ...urlFilters,
          quals: urlFilters.quals.filter((q) => q !== qual),
          page: 1,
        }),
    });
  }
  for (const degree of urlFilters.degrees) {
    activeChips.push({
      key: `deg-${degree}`,
      label: degree,
      onRemove: () =>
        pushFilters({
          ...urlFilters,
          degrees: urlFilters.degrees.filter((d) => d !== degree),
          page: 1,
        }),
    });
  }
  for (const field of urlFilters.fields) {
    activeChips.push({
      key: `field-${field}`,
      label: field,
      onRemove: () =>
        pushFilters({
          ...urlFilters,
          fields: urlFilters.fields.filter((f) => f !== field),
          page: 1,
        }),
    });
  }
  for (const psu of urlFilters.psuCategories) {
    const label = PSU_CATEGORIES.find((p) => p.value === psu)?.label ?? psu;
    activeChips.push({
      key: `psu-${psu}`,
      label,
      onRemove: () =>
        pushFilters({
          ...urlFilters,
          psuCategories: urlFilters.psuCategories.filter((p) => p !== psu),
          page: 1,
        }),
    });
  }
  for (const type of urlFilters.jobTypes) {
    const label = JOB_TYPES.find((t) => t.value === type)?.label ?? type;
    activeChips.push({
      key: `type-${type}`,
      label,
      onRemove: () =>
        pushFilters({
          ...urlFilters,
          jobTypes: urlFilters.jobTypes.filter((t) => t !== type),
          page: 1,
        }),
    });
  }
  if (urlFilters.state) {
    activeChips.push({
      key: `state-${urlFilters.state}`,
      label: urlFilters.state,
      onRemove: () => pushFilters({ ...urlFilters, state: "", page: 1 }),
    });
  }
  if (urlFilters.age !== null) {
    activeChips.push({
      key: `age-${urlFilters.age}`,
      label: `Age ${urlFilters.age}`,
      onRemove: () => pushFilters({ ...urlFilters, age: null, page: 1 }),
    });
  }

  const filterForm = (
    <form onSubmit={handleApplyDraft} className="flex flex-col gap-5">
      <div>
        <label
          htmlFor="filter-keyword"
          className="block text-[14px] font-semibold text-[var(--color-text)] mb-1.5"
        >
          Keyword
        </label>
        <input
          id="filter-keyword"
          type="text"
          value={draft.q}
          onChange={(e) => setDraft({ ...draft, q: e.target.value })}
          placeholder="Title, org, qualification..."
          className="jobsetu-input"
        />
      </div>

      <fieldset className="border-0 p-0 m-0">
        <legend className="text-[14px] font-semibold text-[var(--color-text)] mb-2">
          Qualification
        </legend>
        <div className="flex flex-col gap-1.5">
          {QUALIFICATION_LEVELS.map((level) => (
            <label
              key={level.value}
              className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]"
            >
              <input
                type="checkbox"
                checked={draft.quals.includes(level.value)}
                onChange={() =>
                  setDraft({
                    ...draft,
                    quals: toggleArrayItem<QualificationLevel>(
                      draft.quals,
                      level.value
                    ),
                  })
                }
                className="w-4 h-4 accent-[var(--color-navy)]"
              />
              <span>{level.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="border-0 p-0 m-0">
        <legend className="text-[14px] font-semibold text-[var(--color-text)] mb-2">
          Specific degree
        </legend>
        <div className="flex flex-col gap-1.5">
          {SPECIFIC_DEGREES.map((degree) => (
            <label
              key={degree}
              className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]"
            >
              <input
                type="checkbox"
                checked={draft.degrees.includes(degree)}
                onChange={() =>
                  setDraft({
                    ...draft,
                    degrees: toggleArrayItem(draft.degrees, degree),
                  })
                }
                className="w-4 h-4 accent-[var(--color-navy)]"
              />
              <span>{degree}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="border-0 p-0 m-0">
        <legend className="text-[14px] font-semibold text-[var(--color-text)] mb-2">
          Field
        </legend>
        <div className="flex flex-col gap-1.5">
          {JOB_FIELDS.map((field) => (
            <label
              key={field}
              className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]"
            >
              <input
                type="checkbox"
                checked={draft.fields.includes(field)}
                onChange={() =>
                  setDraft({
                    ...draft,
                    fields: toggleArrayItem<JobField>(draft.fields, field),
                  })
                }
                className="w-4 h-4 accent-[var(--color-navy)]"
              />
              <span>{field}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="border-0 p-0 m-0">
        <legend className="text-[14px] font-semibold text-[var(--color-text)] mb-2">
          Job type
        </legend>
        <div className="flex flex-col gap-1.5">
          {JOB_TYPES.map((jt) => (
            <label
              key={jt.value}
              className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]"
            >
              <input
                type="checkbox"
                checked={draft.jobTypes.includes(jt.value)}
                onChange={() =>
                  setDraft({
                    ...draft,
                    jobTypes: toggleArrayItem<JobType>(draft.jobTypes, jt.value),
                  })
                }
                className="w-4 h-4 accent-[var(--color-navy)]"
              />
              <span>{jt.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="border-0 p-0 m-0">
        <legend className="text-[14px] font-semibold text-[var(--color-text)] mb-2">
          PSU category
        </legend>
        <div className="flex flex-col gap-1.5">
          {PSU_CATEGORIES.map((cat) => (
            <label
              key={cat.value}
              className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]"
            >
              <input
                type="checkbox"
                checked={draft.psuCategories.includes(cat.value)}
                onChange={() =>
                  setDraft({
                    ...draft,
                    psuCategories: toggleArrayItem<PsuCategory>(
                      draft.psuCategories,
                      cat.value
                    ),
                  })
                }
                className="w-4 h-4 accent-[var(--color-navy)]"
              />
              <span>{cat.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <label
          htmlFor="filter-state"
          className="block text-[14px] font-semibold text-[var(--color-text)] mb-1.5"
        >
          State
        </label>
        <select
          id="filter-state"
          value={draft.state}
          onChange={(e) => setDraft({ ...draft, state: e.target.value })}
          className="jobsetu-input"
        >
          <option value="">All India</option>
          {INDIAN_STATES_AND_UTS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label
          htmlFor="filter-age"
          className="block text-[14px] font-semibold text-[var(--color-text)] mb-1.5"
        >
          Your age
        </label>
        <input
          id="filter-age"
          type="number"
          min={14}
          max={65}
          value={draft.age ?? ""}
          onChange={(e) => {
            const val = e.target.value.trim();
            setDraft({
              ...draft,
              age: val === "" ? null : Number.parseInt(val, 10),
            });
          }}
          placeholder="e.g. 24"
          className="jobsetu-input"
        />
        <p className="text-[12px] text-[var(--color-muted)] mt-1.5 mb-0">
          Quick check without category relaxation. Use Eligibility Checker for
          relaxed limits.
        </p>
      </div>

      <div className="flex flex-col gap-2.5 pt-1">
        <button type="submit" className="jobsetu-btn jobsetu-btn-green w-full">
          Apply filters
        </button>
        <button
          type="button"
          onClick={handleReset}
          className="jobsetu-btn jobsetu-btn-outline w-full"
        >
          Reset
        </button>
      </div>
    </form>
  );

  return (
    <div className="jobsetu-container pt-[36px]">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 text-[var(--color-text)]">
          All government jobs
        </h1>
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          className="min-[760px]:hidden jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
        >
          Filters {activeChips.length > 0 ? `(${activeChips.length})` : ""}
        </button>
      </div>

      {/* Mobile Filter Drawer */}
      {drawerOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Job filters"
          className="fixed inset-0 z-50 min-[760px]:hidden flex"
        >
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="relative z-10 w-[88%] max-w-[340px] bg-white h-full overflow-y-auto overscroll-contain p-5 shadow-xl">
            <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--color-border)]">
              <h2 className="text-[18px] font-bold m-0">Filters</h2>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
              >
                Close
              </button>
            </div>
            {filterForm}
          </div>
        </div>
      )}

      <div className="layout-jobs">
        {/* Desktop Sidebar */}
        <aside className="hidden min-[760px]:block jobsetu-card">
          <h2 className="text-[18px] font-bold m-0 mb-4">Filters</h2>
          {filterForm}
        </aside>

        <section aria-label="Job listings" className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex flex-wrap items-center gap-2">
              {activeChips.length === 0 ? (
                <span className="text-[14px] text-[var(--color-muted)]">
                  Showing {matchingJobs.length} open job
                  {matchingJobs.length === 1 ? "" : "s"}
                </span>
              ) : (
                activeChips.map((chip) => (
                  <button
                    key={chip.key}
                    type="button"
                    onClick={chip.onRemove}
                    className="jobsetu-chip jobsetu-chip-active touch-target-44"
                    title="Remove filter"
                  >
                    <span>{chip.label}</span>
                    <span aria-hidden="true" className="ml-2 font-normal">
                      ×
                    </span>
                  </button>
                ))
              )}
            </div>

            <div className="flex items-center justify-between min-[760px]:justify-end gap-2 w-full min-[760px]:w-auto min-[760px]:ml-auto">
              <label
                htmlFor="sort-select"
                className="text-[13px] text-[var(--color-muted)] whitespace-nowrap"
              >
                Sort by
              </label>
              <select
                id="sort-select"
                value={urlFilters.sort}
                onChange={(e) => handleSortChange(e.target.value as SortOrder)}
                className="jobsetu-input flex-1 min-[760px]:flex-initial min-[760px]:!w-auto min-[760px]:min-w-[180px]"
              >
                <option value="last_date">Last date (soonest)</option>
                <option value="newest">Newest first</option>
              </select>
            </div>
          </div>

          {paginatedJobs.length === 0 ? (
            <div className="jobsetu-card text-center py-10">
              <h2 className="text-[18px] font-bold m-0 mb-2">
                No jobs match these filters
              </h2>
              <p className="text-[var(--color-muted)] m-0 mb-4">
                Try removing one or more filters, or clear your search to see
                all open notifications.
              </p>
              <button
                type="button"
                onClick={handleReset}
                className="jobsetu-btn-sm jobsetu-btn-navy"
              >
                Clear all filters
              </button>
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {paginatedJobs.map((job) => (
                <JobCard key={job.id} job={job} />
              ))}
            </div>
          )}

          {totalPages > 1 && (
            <nav
              aria-label="Pagination"
              className="flex flex-wrap items-center justify-center gap-2 mt-6"
            >
              {safePage > 1 && (
                <button
                  type="button"
                  onClick={() => handlePageChange(safePage - 1)}
                  className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
                >
                  Previous
                </button>
              )}
              {Array.from({ length: totalPages }, (_, idx) => idx + 1).map(
                (p) => (
                  <button
                    key={p}
                    type="button"
                    aria-current={p === safePage ? "page" : undefined}
                    onClick={() => handlePageChange(p)}
                    className={`w-[38px] h-[38px] rounded-full text-[14px] font-semibold cursor-pointer touch-target-44 ${
                      p === safePage
                        ? "bg-[var(--color-navy)] text-white border border-[var(--color-navy)]"
                        : "bg-white text-[var(--color-text)] border border-[var(--color-input-border)] hover:border-[var(--color-navy)]"
                    }`}
                  >
                    {p}
                  </button>
                )
              )}
              {safePage < totalPages && (
                <button
                  type="button"
                  onClick={() => handlePageChange(safePage + 1)}
                  className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
                >
                  Next
                </button>
              )}
            </nav>
          )}
        </section>
      </div>
    </div>
  );
}

export function AllJobsClient({ jobs }: { jobs: JobSummary[] }) {
  return (
    <Suspense
      fallback={
        <div className="jobsetu-container pt-[36px]">
          <p className="text-[var(--color-muted)]">Loading jobs...</p>
        </div>
      }
    >
      <AllJobsClientInner jobs={jobs} />
    </Suspense>
  );
}
