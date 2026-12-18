"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { JobSummary } from "@/types/job";
import { TELEGRAM_CHANNEL_URL } from "@/lib/constants";
import { formatDisplayDate, getJobBadge } from "@/lib/dates";
import {
  formatShortAge,
  getEmployerSubtitle,
  getOrgBadgeCode,
  getQualificationTag,
  getShortQualificationLine,
} from "@/lib/format";
import {
  getAppliedJobIds,
  getSavedJobIds,
  removeSavedJobId,
  toggleAppliedJobId,
} from "@/lib/storage";
import { useTodayIst } from "@/lib/useTodayIst";
import { StatusBadge } from "@/components/StatusBadge";

export function SavedClient({ jobs }: { jobs: JobSummary[] }) {
  const todayIst = useTodayIst();
  const [tab, setTab] = useState<"saved" | "applied">("saved");
  const [savedIds, setSavedIds] = useState<string[]>([]);
  const [appliedIds, setAppliedIds] = useState<string[]>([]);
  const [storageBlocked, setStorageBlocked] = useState(false);

  useEffect(() => {
    const saved = getSavedJobIds();
    const applied = getAppliedJobIds();
    setSavedIds(saved.value);
    setAppliedIds(applied.value);
    setStorageBlocked(!saved.available || !applied.available);
  }, []);

  function handleRemoveSaved(jobId: string) {
    const res = removeSavedJobId(jobId);
    setSavedIds(res.value);
    setStorageBlocked(!res.available);
  }

  function handleToggleApplied(jobId: string) {
    const res = toggleAppliedJobId(jobId);
    setAppliedIds(res.value);
    setStorageBlocked(!res.available);
  }

  const savedJobs = jobs.filter((job) => savedIds.includes(job.id));
  const appliedJobs = jobs.filter((job) => appliedIds.includes(job.id));
  const visibleJobs = tab === "saved" ? savedJobs : appliedJobs;

  return (
    <div className="jobsetu-container pt-[36px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 mb-6">
        Saved jobs
      </h1>

      {storageBlocked && (
        <div
          role="alert"
          className="jobsetu-card mb-6 bg-[var(--tag-amber-bg)] border-[#f0d8a8] text-[var(--tag-amber-text)]"
        >
          Browser storage appears to be blocked (for example, in strict private
          browsing). Saved and applied lists stay only on your device and cannot
          be stored until site storage is allowed.
        </div>
      )}

      <div className="layout-detail">
        <section aria-label="Saved and applied jobs">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-[20px] font-bold m-0">
              {tab === "saved"
                ? `Saved jobs (${savedJobs.length})`
                : `Applied jobs (${appliedJobs.length})`}
            </h2>

            <div className="flex items-center gap-2" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={tab === "saved"}
                onClick={() => setTab("saved")}
                className={`jobsetu-chip touch-target-44 ${
                  tab === "saved" ? "jobsetu-chip-active" : ""
                }`}
              >
                Saved ({savedJobs.length})
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "applied"}
                onClick={() => setTab("applied")}
                className={`jobsetu-chip touch-target-44 ${
                  tab === "applied" ? "jobsetu-chip-active" : ""
                }`}
              >
                Applied ({appliedJobs.length})
              </button>
            </div>
          </div>

          {visibleJobs.length === 0 ? (
            <div className="jobsetu-card text-center py-10">
              <h3 className="text-[18px] font-bold m-0 mb-2">
                {tab === "saved"
                  ? "No saved jobs yet"
                  : "No jobs marked as applied"}
              </h3>
              <p className="text-[var(--color-muted)] m-0 mb-4">
                {tab === "saved"
                  ? "Click Save on any job listing to bookmark it on this device."
                  : "Open any job details page and click Mark as applied to track your applications."}
              </p>
              <Link href="/jobs/" className="jobsetu-btn-sm jobsetu-btn-navy">
                Browse all jobs
              </Link>
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {visibleJobs.map((job) => {
                const badge = todayIst
                  ? getJobBadge(job.dates.last_date, job.published_at, todayIst)
                  : null;
                const isClosed = badge?.isClosed ?? false;
                const isApplied = appliedIds.includes(job.id);

                return (
                  <article
                    key={job.id}
                    className="jobsetu-card flex flex-col gap-4 min-[760px]:flex-row min-[760px]:items-center min-[760px]:justify-between"
                  >
                    <div className="flex items-start gap-3 min-[760px]:gap-4 min-w-0 flex-1">
                      <div
                        aria-hidden="true"
                        className="w-[44px] h-[44px] min-[760px]:w-[48px] min-[760px]:h-[48px] rounded-[12px] bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold text-[13px] min-[760px]:text-[14px] flex items-center justify-center shrink-0"
                      >
                        {getOrgBadgeCode(job)}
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
                        <p className="text-[14px] text-[var(--color-muted)] mt-0.5 mb-1.5">
                          {getEmployerSubtitle(job)}
                        </p>
                        <p className="text-[14px] text-[var(--color-menu)] m-0 flex flex-wrap gap-x-3 gap-y-0.5">
                          <span>{getShortQualificationLine(job)}</span>
                          <span>{formatShortAge(job.age)}</span>
                          <span>
                            Last date {formatDisplayDate(job.dates.last_date)}
                          </span>
                        </p>
                        <div className="flex flex-wrap gap-1.5 mt-2.5">
                          <span className="jobsetu-tag jobsetu-tag-blue">
                            {getQualificationTag(job)}
                          </span>
                          {job.fields.map((f) => (
                            <span
                              key={f}
                              className="jobsetu-tag jobsetu-tag-blue"
                            >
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

                    <div className="flex flex-col items-start min-[760px]:items-end gap-2.5 shrink-0 w-full min-[760px]:w-auto">
                      <StatusBadge
                        lastDate={job.dates.last_date}
                        publishedAt={job.published_at}
                        showIfPlainOpen
                      />
                      <div className="flex flex-wrap items-center gap-2">
                        {tab === "saved" ? (
                          <button
                            type="button"
                            onClick={() => handleRemoveSaved(job.id)}
                            className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
                          >
                            Remove
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleToggleApplied(job.id)}
                            className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
                          >
                            Unmark applied
                          </button>
                        )}
                        {tab === "saved" && !isApplied && (
                          <button
                            type="button"
                            onClick={() => handleToggleApplied(job.id)}
                            className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44"
                          >
                            Mark applied
                          </button>
                        )}
                        <Link
                          href={`/jobs/${job.slug}/`}
                          className="jobsetu-btn-sm jobsetu-btn-navy touch-target-44"
                        >
                          {isClosed ? "View details" : "Apply / Details"}
                        </Link>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        <aside className="flex flex-col gap-4">
          <div className="jobsetu-card flex flex-col gap-3">
            <h2 className="text-[18px] font-bold m-0">
              Job alerts via RSS &amp; Telegram
            </h2>
            <p className="text-[14px] text-[var(--color-muted)] m-0">
              Follow new approved postings via the RSS feed below. Telegram
              channel notifications are currently off and can be enabled later
              when you want them.
            </p>
            {TELEGRAM_CHANNEL_URL ? (
              <a
                href={TELEGRAM_CHANNEL_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="jobsetu-btn jobsetu-btn-green w-full"
              >
                Join Telegram channel
              </a>
            ) : (
              <button
                type="button"
                disabled
                className="jobsetu-btn jobsetu-btn-outline w-full"
                title="Telegram alerts are disabled in this version"
              >
                Telegram channel (optional — currently off)
              </button>
            )}
          </div>

          <div className="jobsetu-card flex flex-col gap-3">
            <h2 className="text-[18px] font-bold m-0">RSS Feed</h2>
            <p className="text-[14px] text-[var(--color-muted)] m-0">
              Follow JobSetu updates in any RSS reader app on your phone or
              computer.
            </p>
            <Link
              href="/rss.xml"
              className="jobsetu-btn jobsetu-btn-outline w-full"
            >
              Open RSS feed (/rss.xml)
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
