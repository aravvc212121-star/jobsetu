"use client";

import Link from "next/link";
import type { JobSummary } from "@/types/job";
import { getJobBadge } from "@/lib/dates";
import { getEmployerSubtitle } from "@/lib/format";
import { useTodayIst } from "@/lib/useTodayIst";
import { JobCard } from "@/components/JobCard";
import { StatusBadge } from "@/components/StatusBadge";

export function HomeJobSections({ jobs }: { jobs: JobSummary[] }) {
  const todayIst = useTodayIst();

  const openJobs = todayIst
    ? jobs.filter(
        (job) => !getJobBadge(job.dates.last_date, job.published_at, todayIst).isClosed
      )
    : jobs;

  const latestJobs = [...openJobs]
    .sort((a, b) => {
      const aDate = a.published_at ?? a.dates.notification ?? "";
      const bDate = b.published_at ?? b.dates.notification ?? "";
      return bDate.localeCompare(aDate);
    })
    .slice(0, 65);

  const closingSoonJobs = todayIst
    ? openJobs
        .map((job) => ({
          job,
          badge: getJobBadge(job.dates.last_date, job.published_at, todayIst),
        }))
        .filter(
          (item) =>
            item.badge.daysLeft !== null &&
            item.badge.daysLeft >= 0 &&
            item.badge.daysLeft <= 20
        )
        .sort((a, b) => (a.badge.daysLeft ?? 999) - (b.badge.daysLeft ?? 999))
        .slice(0, 6)
    : [];

  return (
    <>
      <section className="pt-[32px] min-[760px]:pt-[48px]">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <h2 className="jobsetu-section-title m-0">
            Latest openings{todayIst ? ` (${openJobs.length})` : ""}
          </h2>
          <Link href="/jobs/?sort=newest" className="jobsetu-btn-sm jobsetu-btn-outline shrink-0">
            View all jobs
          </Link>
        </div>

        {latestJobs.length === 0 ? (
          <div className="jobsetu-card text-center py-8">
            <p className="text-[var(--color-muted)] m-0">
              No active openings right now. Check back soon or explore{" "}
              <Link href="/sources/" className="underline text-[var(--color-navy)]">
                tracked sources
              </Link>
              .
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2.5 min-[760px]:flex min-[760px]:flex-col min-[760px]:gap-4">
            {latestJobs.map((job) => (
              <JobCard key={job.id} job={job} mobileLayout="grid2" />
            ))}
          </div>
        )}
      </section>

      <section className="pt-[32px] mt-[32px] min-[760px]:pt-[48px] min-[760px]:mt-[48px] border-t border-[var(--color-border)]">
        <h2 className="jobsetu-section-title m-0 mb-5">Closing soon</h2>

        {!todayIst ? (
          <div className="grid grid-cols-2 gap-2.5 min-[760px]:grid-cols-3 min-[760px]:gap-4">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="jobsetu-card !p-3 min-[760px]:!p-5 min-h-[140px] animate-pulse" />
            ))}
          </div>
        ) : closingSoonJobs.length === 0 ? (
          <div className="jobsetu-card">
            <p className="text-[var(--color-muted)] m-0">
              No listed jobs are closing within the next 20 days.{" "}
              <Link href="/jobs/" className="underline text-[var(--color-navy)]">
                Browse all open jobs
              </Link>
              .
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2.5 min-[760px]:grid-cols-3 min-[760px]:gap-4">
            {closingSoonJobs.map(({ job }) => (
              <article
                key={job.id}
                className="jobsetu-card !p-3 min-[760px]:!p-5 flex flex-col justify-between gap-2.5 min-[760px]:gap-4 h-full min-w-0"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5 min-[760px]:gap-2 mb-2 min-[760px]:mb-3 [&>.jobsetu-tag]:text-[10px] min-[760px]:[&>.jobsetu-tag]:text-[12px]">
                    <StatusBadge
                      lastDate={job.dates.last_date}
                      publishedAt={job.published_at}
                    />
                    {job.is_sample && (
                      <span className="jobsetu-tag jobsetu-tag-amber">Sample</span>
                    )}
                  </div>
                  <h3 className="text-[13px] min-[760px]:text-[17px] leading-[1.3] min-[760px]:leading-[1.35] font-bold text-[var(--color-text)] m-0 mb-1.5 line-clamp-3 min-[760px]:line-clamp-none [overflow-wrap:anywhere]">
                    <Link
                      href={`/jobs/${job.slug}/`}
                      className="no-underline hover:underline"
                    >
                      {job.title}
                    </Link>
                  </h3>
                  <p className="text-[11px] min-[760px]:text-[14px] text-[var(--color-muted)] m-0 line-clamp-1 min-[760px]:line-clamp-none">
                    {getEmployerSubtitle(job)}
                  </p>
                </div>

                <Link
                  href={`/jobs/${job.slug}/`}
                  className="jobsetu-btn-sm jobsetu-btn-outline w-full !min-h-[34px] min-[760px]:!min-h-[36px] !text-[12px] min-[760px]:!text-[14px] !rounded-[8px] min-[760px]:!rounded-[10px]"
                >
                  View details
                </Link>
              </article>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
