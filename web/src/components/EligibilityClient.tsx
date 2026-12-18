"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import type {
  CandidateCategory,
  EligibilityStatus,
  JobSummary,
  QualificationLevel,
  UserProfile,
} from "@/types/job";
import {
  CANDIDATE_CATEGORIES,
  INDIAN_STATES_AND_UTS,
  QUALIFICATION_LEVELS,
  SPECIFIC_DEGREES,
} from "@/lib/constants";
import { formatDisplayDate, getJobBadge } from "@/lib/dates";
import { assessEligibility, calculateCompletedYears } from "@/lib/eligibility";
import { getOrgBadgeCode } from "@/lib/format";
import { getStoredProfile, saveStoredProfile } from "@/lib/storage";
import { useTodayIst } from "@/lib/useTodayIst";
import { SaveButton } from "@/components/SaveButton";

const DEFAULT_PROFILE: UserProfile = {
  qualificationLevel: "graduate",
  degrees: [],
  stream: "",
  dob: "2002-03-14",
  category: "General",
  domicileState: "",
  pwbd: false,
  exServiceman: false,
  gatePaper: "",
  gateYear: "",
};

const STATUS_BADGE: Record<
  EligibilityStatus,
  { label: string; className: string }
> = {
  eligible: { label: "Eligible", className: "jobsetu-tag jobsetu-tag-green" },
  check_conditions: {
    label: "Check conditions",
    className: "jobsetu-tag jobsetu-tag-blue",
  },
  almost_eligible: {
    label: "Almost eligible",
    className: "jobsetu-tag jobsetu-tag-amber",
  },
  not_eligible: {
    label: "Not eligible",
    className: "jobsetu-tag jobsetu-tag-muted",
  },
};

export function EligibilityClient({ jobs }: { jobs: JobSummary[] }) {
  const todayIst = useTodayIst();
  const [formProfile, setFormProfile] = useState<UserProfile>(DEFAULT_PROFILE);
  const [appliedProfile, setAppliedProfile] =
    useState<UserProfile>(DEFAULT_PROFILE);
  const [dobError, setDobError] = useState("");
  const [showNotEligible, setShowNotEligible] = useState(false);

  useEffect(() => {
    const stored = getStoredProfile();
    if (stored.value) {
      const merged: UserProfile = {
        ...DEFAULT_PROFILE,
        ...stored.value,
        degrees: Array.isArray(stored.value.degrees) ? stored.value.degrees : [],
      };
      setFormProfile(merged);
      setAppliedProfile(merged);
    }
  }, []);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!formProfile.dob || !/^\d{4}-\d{2}-\d{2}$/.test(formProfile.dob)) {
      setDobError("Please enter a valid date of birth.");
      return;
    }
    if (todayIst && formProfile.dob > todayIst) {
      setDobError("Date of birth cannot be in the future.");
      return;
    }
    setDobError("");
    setAppliedProfile(formProfile);
    saveStoredProfile(formProfile);
  }

  function toggleDegree(deg: string) {
    setFormProfile((prev) => ({
      ...prev,
      degrees: prev.degrees.includes(deg)
        ? prev.degrees.filter((d) => d !== deg)
        : [...prev.degrees, deg],
    }));
  }

  const openJobs = useMemo(() => {
    if (!todayIst) return jobs;
    return jobs.filter(
      (j) => !getJobBadge(j.dates.last_date, j.published_at, todayIst).isClosed
    );
  }, [jobs, todayIst]);

  const evaluated = useMemo(() => {
    const refToday = todayIst ?? "2026-12-18";
    const order: Record<EligibilityStatus, number> = {
      eligible: 0,
      check_conditions: 1,
      almost_eligible: 2,
      not_eligible: 3,
    };

    return openJobs
      .map((job) => ({
        job,
        result: assessEligibility(job, appliedProfile, refToday),
      }))
      .sort((a, b) => order[a.result.status] - order[b.result.status]);
  }, [openJobs, appliedProfile, todayIst]);

  const visibleResults = showNotEligible
    ? evaluated
    : evaluated.filter((item) => item.result.status !== "not_eligible");

  const notEligibleCount = evaluated.filter(
    (item) => item.result.status === "not_eligible"
  ).length;

  const userAgeToday =
    todayIst && appliedProfile.dob
      ? calculateCompletedYears(appliedProfile.dob, todayIst)
      : null;

  const qualLabel =
    QUALIFICATION_LEVELS.find((l) => l.value === appliedProfile.qualificationLevel)
      ?.label ?? appliedProfile.qualificationLevel;

  return (
    <div className="jobsetu-container pt-[36px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0">
        Find jobs you are eligible for
      </h1>
      <p className="text-[15px] text-[var(--color-muted)] mt-2 mb-6 max-w-[740px]">
        Enter your details once. We match them with each notification&apos;s
        education, age and category rules. Your details stay on your device and
        are never sent anywhere.
      </p>

      <div className="layout-eligibility">
        <aside className="jobsetu-card min-w-0">
          <h2 className="text-[18px] font-bold m-0 mb-4">Your details</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div>
              <label
                htmlFor="elig-qual"
                className="block text-[14px] font-semibold mb-1.5"
              >
                Highest qualification
              </label>
              <select
                id="elig-qual"
                value={formProfile.qualificationLevel}
                onChange={(e) =>
                  setFormProfile({
                    ...formProfile,
                    qualificationLevel: e.target.value as QualificationLevel,
                  })
                }
                className="jobsetu-input"
              >
                {QUALIFICATION_LEVELS.map((l) => (
                  <option key={l.value} value={l.value}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="block text-[14px] font-semibold mb-1.5">
                Specific degrees (if applicable)
              </span>
              <div className="flex flex-wrap gap-1.5">
                {SPECIFIC_DEGREES.map((deg) => {
                  const selected = formProfile.degrees.includes(deg);
                  return (
                    <button
                      key={deg}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => toggleDegree(deg)}
                      className={`jobsetu-chip ${
                        selected ? "jobsetu-chip-active" : ""
                      }`}
                    >
                      {deg}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label
                htmlFor="elig-stream"
                className="block text-[14px] font-semibold mb-1.5"
              >
                Stream or subject
              </label>
              <input
                id="elig-stream"
                type="text"
                value={formProfile.stream}
                onChange={(e) =>
                  setFormProfile({ ...formProfile, stream: e.target.value })
                }
                placeholder="e.g. Mechanical, Electrician, Mathematics"
                className="jobsetu-input"
              />
            </div>

            <div>
              <label
                htmlFor="elig-dob"
                className="block text-[14px] font-semibold mb-1.5"
              >
                Date of birth
              </label>
              <input
                id="elig-dob"
                type="date"
                value={formProfile.dob}
                onChange={(e) =>
                  setFormProfile({ ...formProfile, dob: e.target.value })
                }
                className="jobsetu-input"
              />
              {dobError && (
                <p className="text-[13px] text-[var(--tag-red-text)] mt-1 mb-0">
                  {dobError}
                </p>
              )}
            </div>

            <div>
              <span className="block text-[14px] font-semibold mb-1.5">
                Category
              </span>
              <div className="flex flex-wrap gap-2">
                {CANDIDATE_CATEGORIES.map((cat) => {
                  const active = formProfile.category === cat;
                  return (
                    <button
                      key={cat}
                      type="button"
                      aria-pressed={active}
                      onClick={() =>
                        setFormProfile({
                          ...formProfile,
                          category: cat as CandidateCategory,
                        })
                      }
                      className={`jobsetu-chip ${
                        active ? "jobsetu-chip-active" : ""
                      }`}
                    >
                      {cat}
                    </button>
                  );
                })}
              </div>
              {formProfile.category === "OBC" && (
                <p className="text-[12px] text-[var(--color-muted)] mt-2 mb-0">
                  Note: OBC age relaxation normally applies only to the
                  Non-Creamy Layer (OBC-NCL).
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="elig-state"
                className="block text-[14px] font-semibold mb-1.5"
              >
                State of domicile
              </label>
              <select
                id="elig-state"
                value={formProfile.domicileState}
                onChange={(e) =>
                  setFormProfile({
                    ...formProfile,
                    domicileState: e.target.value,
                  })
                }
                className="jobsetu-input"
              >
                <option value="">Select state / UT</option>
                {INDIAN_STATES_AND_UTS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-1 min-[420px]:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="elig-gate-paper"
                  className="block text-[13px] font-semibold mb-1"
                >
                  GATE paper (optional)
                </label>
                <input
                  id="elig-gate-paper"
                  type="text"
                  value={formProfile.gatePaper}
                  onChange={(e) =>
                    setFormProfile({
                      ...formProfile,
                      gatePaper: e.target.value,
                    })
                  }
                  placeholder="e.g. ME, EE, CS"
                  className="jobsetu-input"
                />
              </div>
              <div>
                <label
                  htmlFor="elig-gate-year"
                  className="block text-[13px] font-semibold mb-1"
                >
                  GATE year
                </label>
                <input
                  id="elig-gate-year"
                  type="number"
                  min={2020}
                  max={2030}
                  value={formProfile.gateYear}
                  onChange={(e) =>
                    setFormProfile({
                      ...formProfile,
                      gateYear: e.target.value,
                    })
                  }
                  placeholder="e.g. 2026"
                  className="jobsetu-input"
                />
              </div>
            </div>

            <div className="flex flex-col gap-2 pt-1">
              <label className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]">
                <input
                  type="checkbox"
                  checked={formProfile.pwbd}
                  onChange={(e) =>
                    setFormProfile({ ...formProfile, pwbd: e.target.checked })
                  }
                  className="w-4 h-4 accent-[var(--color-navy)]"
                />
                <span>Person with benchmark disability (PwBD)</span>
              </label>

              <label className="flex items-center gap-2.5 text-[14px] cursor-pointer min-h-[32px]">
                <input
                  type="checkbox"
                  checked={formProfile.exServiceman}
                  onChange={(e) =>
                    setFormProfile({
                      ...formProfile,
                      exServiceman: e.target.checked,
                    })
                  }
                  className="w-4 h-4 accent-[var(--color-navy)]"
                />
                <span>Ex-serviceman</span>
              </label>
            </div>

            <button
              type="submit"
              className="jobsetu-btn jobsetu-btn-green w-full mt-1"
            >
              Show jobs I can apply for
            </button>
          </form>
        </aside>

        <section aria-label="Matching jobs" className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-[20px] font-bold m-0">
              Jobs you can apply for
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <span className="jobsetu-tag jobsetu-tag-blue">{qualLabel}</span>
              {userAgeToday !== null && (
                <span className="jobsetu-tag jobsetu-tag-blue">
                  Age {userAgeToday}
                </span>
              )}
              <span className="jobsetu-tag jobsetu-tag-blue">
                {appliedProfile.category}
              </span>
            </div>
          </div>

          {visibleResults.length === 0 ? (
            <div className="jobsetu-card text-center py-10">
              <h3 className="text-[18px] font-bold m-0 mb-2">
                No matching jobs found for these details
              </h3>
              <p className="text-[var(--color-muted)] m-0 mb-4">
                Try updating your qualification, adding specific degrees, or
                viewing jobs marked Not eligible below to see which rule didn&apos;t
                match.
              </p>
              {notEligibleCount > 0 && (
                <button
                  type="button"
                  onClick={() => setShowNotEligible(true)}
                  className="jobsetu-btn-sm jobsetu-btn-outline"
                >
                  Show {notEligibleCount} not eligible job
                  {notEligibleCount === 1 ? "" : "s"}
                </button>
              )}
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {visibleResults.map(({ job, result }) => {
                const badgeInfo = STATUS_BADGE[result.status];
                const orgCode = getOrgBadgeCode(job);

                return (
                  <article
                    key={job.id}
                    className="jobsetu-card flex flex-col gap-4 min-[760px]:flex-row min-[760px]:items-center min-[760px]:justify-between"
                  >
                    <div className="flex items-start gap-4 min-w-0">
                      <div
                        aria-hidden="true"
                        className="w-[48px] h-[48px] rounded-[12px] bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold text-[14px] flex items-center justify-center shrink-0"
                      >
                        {orgCode}
                      </div>
                      <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
                        <h3 className="jobsetu-card-title m-0">
                          <Link
                            href={`/jobs/${job.slug}/`}
                            className="no-underline hover:underline"
                          >
                            {job.title}
                          </Link>
                        </h3>
                        <p className="text-[14px] text-[var(--color-menu)] mt-1 mb-1 [overflow-wrap:anywhere]">
                          {result.reasons.join(" · ")}
                        </p>
                        <p className="text-[13px] text-[var(--color-muted)] m-0">
                          Last date {formatDisplayDate(job.dates.last_date)} ·
                          Confirm with the official notification
                        </p>
                        <div className="flex flex-wrap gap-1.5 mt-2.5">
                          {job.fields.map((f) => (
                            <span key={f} className="jobsetu-tag jobsetu-tag-blue">
                              {f}
                            </span>
                          ))}
                          {job.is_sample && (
                            <span className="jobsetu-tag jobsetu-tag-amber">
                              Sample
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-col items-start min-[760px]:items-end gap-2.5 shrink-0">
                      <span className={badgeInfo.className}>
                        {badgeInfo.label}
                      </span>
                      <div className="flex items-center gap-2.5 w-full min-[760px]:w-auto">
                        <SaveButton jobId={job.id} />
                        <Link
                          href={`/jobs/${job.slug}/`}
                          className="jobsetu-btn-sm jobsetu-btn-navy touch-target-44 flex-1 min-[760px]:flex-initial"
                        >
                          View details
                        </Link>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}

          {notEligibleCount > 0 && visibleResults.length > 0 && (
            <div className="mt-5 flex justify-center">
              <button
                type="button"
                onClick={() => setShowNotEligible((prev) => !prev)}
                className="jobsetu-btn-sm jobsetu-btn-outline"
              >
                {showNotEligible
                  ? "Hide not eligible jobs"
                  : `Show ${notEligibleCount} not eligible job${
                      notEligibleCount === 1 ? "" : "s"
                    }`}
              </button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
