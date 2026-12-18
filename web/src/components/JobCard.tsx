"use client";

import Link from "next/link";
import type { JobSummary } from "@/types/job";
import { formatDisplayDate } from "@/lib/dates";
import {
  formatJobTypeLabel,
  formatPsuCategoryLabel,
  formatShortAge,
  getEmployerSubtitle,
  getOrgBadgeCode,
  getQualificationTag,
  getShortQualificationLine,
} from "@/lib/format";
import { StatusBadge } from "@/components/StatusBadge";
import { SaveButton } from "@/components/SaveButton";

export function JobCard({
  job,
  mobileLayout = "stack",
}: {
  job: JobSummary;
  mobileLayout?: "stack" | "grid2";
}) {
  const orgCode = getOrgBadgeCode(job);
  const subtitle = getEmployerSubtitle(job);
  const qualLine = getShortQualificationLine(job);
  const ageLine = formatShortAge(job.age);
  const lastDateLine = job.dates.last_date
    ? `Last date ${formatDisplayDate(job.dates.last_date)}`
    : "Last date: Check notification";
  const shortLastDate = job.dates.last_date
    ? formatDisplayDate(job.dates.last_date)
    : "Check notice";
  const qualTag = getQualificationTag(job);
  const psuTag = formatPsuCategoryLabel(job.psu_category);

  const desktopAndStackCard = (
    <article
      className={`jobsetu-card flex-col gap-4 min-[760px]:flex-row min-[760px]:items-center min-[760px]:justify-between ${
        mobileLayout === "grid2" ? "hidden min-[760px]:flex" : "flex"
      }`}
    >
      <div className="flex items-start gap-3 min-[760px]:gap-4 min-w-0 flex-1">
        <div
          aria-hidden="true"
          className="w-[44px] h-[44px] min-[760px]:w-[48px] min-[760px]:h-[48px] rounded-[12px] bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold text-[13px] min-[760px]:text-[14px] flex items-center justify-center shrink-0"
        >
          {orgCode}
        </div>

        <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="jobsetu-card-title m-0">
              <Link
                href={`/jobs/${job.slug}/`}
                className="no-underline hover:underline text-[var(--color-text)]"
              >
                {job.title}
              </Link>
            </h3>
          </div>

          <p className="text-[14px] text-[var(--color-muted)] mt-0.5 mb-1.5">
            {subtitle}
          </p>

          <p className="text-[14px] text-[var(--color-menu)] m-0 flex flex-wrap gap-x-3 gap-y-0.5">
            <span>{qualLine}</span>
            <span>{ageLine}</span>
            <span>{lastDateLine}</span>
          </p>

          <div className="flex flex-wrap items-center gap-1.5 mt-2.5">
            <span className="jobsetu-tag jobsetu-tag-blue">{qualTag}</span>
            {job.fields.map((field) => (
              <span key={field} className="jobsetu-tag jobsetu-tag-blue">
                {field}
              </span>
            ))}
            <span className="jobsetu-tag jobsetu-tag-muted">
              {formatJobTypeLabel(job.job_type)}
            </span>
            {psuTag && (
              <span className="jobsetu-tag jobsetu-tag-blue">{psuTag}</span>
            )}
            {job.gate?.required && (
              <span className="jobsetu-tag jobsetu-tag-amber">GATE required</span>
            )}
            {job.is_sample && (
              <span className="jobsetu-tag jobsetu-tag-amber">Sample</span>
            )}
          </div>
        </div>
      </div>

      <div className="flex flex-col items-start min-[760px]:items-end gap-2.5 shrink-0 w-full min-[760px]:w-auto">
        <StatusBadge
          lastDate={job.dates.last_date}
          publishedAt={job.published_at}
        />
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

  if (mobileLayout !== "grid2") {
    return desktopAndStackCard;
  }

  return (
    <>
      <article className="min-[760px]:hidden jobsetu-card !p-3 flex flex-col justify-between gap-2.5 h-full min-w-0">
        <div className="min-w-0 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-1.5 min-w-0">
            <div
              aria-hidden="true"
              className="w-[32px] h-[32px] rounded-[8px] bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold text-[11px] flex items-center justify-center shrink-0"
            >
              {orgCode}
            </div>
            <div className="min-w-0 truncate [&>.jobsetu-tag]:text-[10px] [&>.jobsetu-tag]:px-1.5 [&>.jobsetu-tag]:py-0.5">
              <StatusBadge
                lastDate={job.dates.last_date}
                publishedAt={job.published_at}
              />
            </div>
          </div>

          <h3 className="text-[13px] leading-[1.3] font-bold m-0 text-[var(--color-text)] line-clamp-3 [overflow-wrap:anywhere]">
            <Link
              href={`/jobs/${job.slug}/`}
              className="no-underline hover:underline text-[var(--color-text)]"
            >
              {job.title}
            </Link>
          </h3>

          <p className="text-[11px] text-[var(--color-muted)] m-0 line-clamp-1">
            {job.organization}
          </p>

          <div className="flex flex-wrap items-center gap-1">
            <span className="jobsetu-tag jobsetu-tag-blue !text-[10px] !px-1.5 !py-0.5">
              {qualTag}
            </span>
            {job.fields[0] && (
              <span className="jobsetu-tag jobsetu-tag-muted !text-[10px] !px-1.5 !py-0.5">
                {job.fields[0]}
              </span>
            )}
          </div>

          <p className="text-[11px] font-medium text-[var(--color-menu)] m-0">
            Last date: {shortLastDate}
          </p>
        </div>

        <div className="flex items-center gap-1.5 pt-1">
          <SaveButton
            jobId={job.id}
            className="!min-h-[34px] !px-2.5 !text-[12px] !rounded-[8px]"
          />
          <Link
            href={`/jobs/${job.slug}/`}
            className="jobsetu-btn-sm jobsetu-btn-navy !min-h-[34px] !px-2 !text-[12px] !rounded-[8px] flex-1"
          >
            View
          </Link>
        </div>
      </article>

      {desktopAndStackCard}
    </>
  );
}
