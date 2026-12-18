"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { JobRecord } from "@/types/job";
import { formatDisplayDate, getJobBadge } from "@/lib/dates";
import { isSafeHttpUrl } from "@/lib/format";
import { downloadReminderIcs } from "@/lib/ics";
import {
  getAppliedJobIds,
  toggleAppliedJobId,
} from "@/lib/storage";
import { useTodayIst } from "@/lib/useTodayIst";
import { SaveButton } from "@/components/SaveButton";

export function JobDetailActions({ job }: { job: JobRecord }) {
  const todayIst = useTodayIst();
  const [applied, setApplied] = useState(false);
  const [shareNote, setShareNote] = useState("");
  const [reminderNote, setReminderNote] = useState("");

  useEffect(() => {
    const res = getAppliedJobIds();
    setApplied(res.value.includes(job.id));
  }, [job.id]);

  const badge = todayIst
    ? getJobBadge(job.dates.last_date, job.published_at, todayIst)
    : null;
  const isClosed = badge?.isClosed ?? false;
  const badgeClass =
    badge?.tone === "muted"
      ? "jobsetu-tag jobsetu-tag-muted"
      : badge?.tone === "amber"
      ? "jobsetu-tag jobsetu-tag-amber"
      : badge?.tone === "green"
      ? "jobsetu-tag jobsetu-tag-green"
      : badge?.tone === "red"
      ? "jobsetu-tag jobsetu-tag-red"
      : "jobsetu-tag jobsetu-tag-blue";

  const safeApply = isSafeHttpUrl(job.links.apply) ? job.links.apply : null;
  const safePdf = isSafeHttpUrl(job.links.notification_pdf)
    ? job.links.notification_pdf
    : null;
  const safeWebsite = isSafeHttpUrl(job.links.website)
    ? job.links.website
    : null;

  function handleToggleApplied() {
    const res = toggleAppliedJobId(job.id);
    setApplied(res.value.includes(job.id));
  }

  async function handleShare() {
    const url = window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({
          title: `${job.title} — ${job.organization}`,
          text: `Check eligibility and dates for ${job.title} on JobSetu`,
          url,
        });
        return;
      } catch {
        // Fallback to clipboard if user cancels or share fails
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setShareNote("Link copied");
      window.setTimeout(() => setShareNote(""), 2500);
    } catch {
      setShareNote("Copy URL from address bar");
      window.setTimeout(() => setShareNote(""), 3000);
    }
  }

  function handleRemindMe() {
    if (!job.dates.last_date) {
      setReminderNote("No fixed last date available for a calendar reminder.");
      window.setTimeout(() => setReminderNote(""), 3000);
      return;
    }
    downloadReminderIcs({
      slug: job.slug,
      title: job.title,
      organization: job.organization,
      lastDate: job.dates.last_date,
      pageUrl: window.location.href,
    });
    setReminderNote("Calendar reminder (.ics) downloaded");
    window.setTimeout(() => setReminderNote(""), 3000);
  }

  return (
    <>
      <aside className="jobsetu-card flex flex-col gap-3 min-w-0">
        <div>
          {job.dates.last_date ? (
            <span className={badgeClass}>
              Last date {formatDisplayDate(job.dates.last_date)}
            </span>
          ) : (
            <span className="jobsetu-tag jobsetu-tag-blue">
              Last date: See notification
            </span>
          )}
        </div>

        <h2 className="text-[18px] font-bold m-0">
          {isClosed ? "Applications closed" : "Ready to apply?"}
        </h2>

        {isClosed && (
          <div
            role="status"
            className="rounded-[10px] bg-[var(--tag-red-bg)] text-[var(--tag-red-text)] p-3 text-[13px] font-medium"
          >
            This recruitment&apos;s last date ({formatDisplayDate(job.dates.last_date)})
            has passed. Online applications are disabled.
          </div>
        )}

        {isClosed || !safeApply ? (
          <button
            type="button"
            disabled
            className="jobsetu-btn jobsetu-btn-green w-full"
            title={
              isClosed
                ? "Application window has closed"
                : "Official apply link will be added once verified"
            }
          >
            {isClosed
              ? "Application window closed"
              : "Official apply link not yet added"}
          </button>
        ) : (
          <a
            href={safeApply}
            target="_blank"
            rel="noopener noreferrer"
            className="jobsetu-btn jobsetu-btn-green w-full"
          >
            Apply online on official site
          </a>
        )}

        {safePdf ? (
          <a
            href={safePdf}
            target="_blank"
            rel="noopener noreferrer"
            className="jobsetu-btn jobsetu-btn-outline w-full"
          >
            Official notification (PDF)
          </a>
        ) : (
          <button
            type="button"
            disabled
            className="jobsetu-btn jobsetu-btn-outline w-full"
            title="Notification PDF link will be added from the verified official source"
          >
            Official notification (PDF) — Sample / Not linked
          </button>
        )}

        {safeWebsite ? (
          <a
            href={safeWebsite}
            target="_blank"
            rel="noopener noreferrer"
            className="jobsetu-btn jobsetu-btn-outline w-full"
          >
            Official website
          </a>
        ) : (
          <button
            type="button"
            disabled
            className="jobsetu-btn jobsetu-btn-outline w-full"
            title="Official website link will be added from the verified source"
          >
            Official website — Sample / Not linked
          </button>
        )}

        <div className="grid grid-cols-1 min-[380px]:grid-cols-3 gap-2 pt-1">
          <SaveButton
            jobId={job.id}
            variant="full"
            labelUnsaved="Save job"
            labelSaved="Saved"
          />
          <button
            type="button"
            onClick={handleShare}
            className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44 w-full"
          >
            Share
          </button>
          <button
            type="button"
            onClick={handleRemindMe}
            disabled={!job.dates.last_date || isClosed}
            className="jobsetu-btn-sm jobsetu-btn-outline touch-target-44 w-full"
          >
            Remind me
          </button>
        </div>

        {(shareNote || reminderNote) && (
          <p className="text-[12px] text-[var(--color-green)] font-medium m-0">
            {shareNote || reminderNote}
          </p>
        )}

        <Link
          href="/eligibility/"
          className="jobsetu-btn jobsetu-btn-navy w-full"
        >
          Check if I am eligible
        </Link>

        <button
          type="button"
          onClick={handleToggleApplied}
          aria-pressed={applied}
          className={`jobsetu-btn-sm w-full touch-target-44 ${
            applied ? "jobsetu-btn-navy" : "jobsetu-btn-outline"
          }`}
        >
          {applied ? "Marked as applied ✓" : "Mark as applied"}
        </button>

        <p className="text-[13px] text-[var(--color-muted)] m-0 pt-1">
          You will be taken to the official recruitment website. JobSetu never
          accepts applications or fees. Always verify details in the official
          notification before applying.
        </p>
      </aside>

      {/* Sticky bottom Apply bar on phones (< 760px) */}
      <div className="min-[760px]:hidden fixed bottom-0 inset-x-0 z-30 bg-white border-t border-[var(--color-border)] px-4 pt-3 pb-[max(12px,env(safe-area-inset-bottom))] shadow-lg flex items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[12px] text-[var(--color-muted)]">Last date</div>
          <div className="text-[14px] font-semibold truncate">
            {formatDisplayDate(job.dates.last_date)}
          </div>
        </div>
        {isClosed || !safeApply ? (
          <button
            type="button"
            disabled
            className="jobsetu-btn jobsetu-btn-green shrink-0"
          >
            {isClosed ? "Closed" : "Sample / No link"}
          </button>
        ) : (
          <a
            href={safeApply}
            target="_blank"
            rel="noopener noreferrer"
            className="jobsetu-btn jobsetu-btn-green shrink-0"
          >
            Apply online
          </a>
        )}
      </div>
    </>
  );
}
