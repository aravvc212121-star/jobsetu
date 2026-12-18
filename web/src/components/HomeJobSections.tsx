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
          <div className="flex flex-col gap-4">
            {latestJobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
        )}
      </section>

      <section className="pt-[32px] mt-[32px] min-[760px]:pt-[48px] min-[760px]:mt-[48px] border-t border-[var(--color-border)]">
        <h2 className="jobsetu-section-title m-0 mb-5">Closing soon</h2>

        {!todayIst ? (
          <div className="grid-3">
            {[0, 1, 2].map((i) => (
              <div key={i} className="jobsetu-card min-h-[150px] animate-pulse" />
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
          <div className="grid-3">
            {closingSoonJobs.map(({ job }) => (
              <article
                key={job.id}
                className="jobsetu-card flex flex-col justify-between gap-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-3">
                    <StatusBadge
                      lastDate={job.dates.last_date}
                      publishedAt={job.published_at}
                    />
                    {job.is_sample && (
                      <span className="jobsetu-tag jobsetu-tag-amber">Sample</span>
                    )}
                  </div>
                  <h3 className="jobsetu-card-title m-0 mb-1.5">
                    <Link
                      href={`/jobs/${job.slug}/`}
                      className="no-underline hover:underline"
                    >
                      {job.title}
                    </Link>
                  </h3>
                  <p className="text-[14px] text-[var(--color-muted)] m-0">
                    {getEmployerSubtitle(job)}
                  </p>
                </div>

                <Link
                  href={`/jobs/${job.slug}/`}
                  className="jobsetu-btn-sm jobsetu-btn-outline w-full touch-target-44"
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
