import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { JobDetailActions } from "@/components/JobDetailActions";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDisplayDate, formatLastCheckedIst } from "@/lib/dates";
import {
  formatAgeRange,
  formatFeeSummary,
  formatJobTypeLabel,
  formatPsuCategoryLabel,
  formatRelaxationSummary,
  getEmployerSubtitle,
  getOrgBadgeCode,
  getQualificationTag,
  isSafeHttpUrl,
} from "@/lib/format";
import { getAllJobs, getJobBySlug } from "@/lib/jobs.server";

export async function generateStaticParams() {
  return getAllJobs().map((job) => ({ slug: job.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const job = getJobBySlug(slug);
  if (!job) {
    return { title: "Job not found" };
  }
  const title = `${job.title} — ${job.organization}`;
  const description = `${job.title} recruitment at ${job.organization}. ${
    job.qualification_text ?? "Check eligibility, important dates and official link."
  }`;
  return {
    title,
    description,
    alternates: {
      canonical: `/jobs/${job.slug}/`,
    },
  };
}

function buildJobPostingJsonLd(job: NonNullable<ReturnType<typeof getJobBySlug>>) {
  // Section 11: JobPosting structured data only where all required fields are real (non-sample, real URL, valid dates)
  if (job.is_sample) return null;
  if (!job.dates.notification && !job.published_at) return null;
  if (!job.dates.last_date) return null;
  if (!isSafeHttpUrl(job.links.apply) && !isSafeHttpUrl(job.links.website)) {
    return null;
  }

  return {
    "@context": "https://schema.org",
    "@type": "JobPosting",
    title: job.title,
    description:
      job.qualification_text || `${job.title} at ${job.organization}`,
    datePosted: job.dates.notification || job.published_at,
    validThrough: `${job.dates.last_date}T23:59:59+05:30`,
    hiringOrganization: {
      "@type": "Organization",
      name: job.organization,
      ...(isSafeHttpUrl(job.links.website) ? { sameAs: job.links.website } : {}),
    },
    jobLocationType: job.states.includes("ALL") ? "TELECOMMUTE" : undefined,
    applicantLocationRequirements: {
      "@type": "Country",
      name: "IN",
    },
  };
}

export default async function JobDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const job = getJobBySlug(slug);
  if (!job) notFound();

  const orgCode = getOrgBadgeCode(job);
  const subtitle = getEmployerSubtitle(job);
  const qualTag = getQualificationTag(job);
  const psuTag = formatPsuCategoryLabel(job.psu_category);
  const jsonLd = buildJobPostingJsonLd(job);

  const primaryField = job.fields[0];

  return (
    <div className="jobsetu-container pt-[24px] min-[760px]:pt-[28px] pb-[88px] min-[760px]:pb-0">
      {jsonLd && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
      )}

      {/* Breadcrumb */}
      <nav aria-label="Breadcrumb" className="text-[14px] text-[var(--color-muted)] mb-4 flex flex-wrap items-center gap-1.5">
        <Link href="/" className="no-underline hover:underline">
          Home
        </Link>
        <span aria-hidden="true">/</span>
        <Link href="/jobs/" className="no-underline hover:underline">
          All Jobs
        </Link>
        {primaryField && (
          <>
            <span aria-hidden="true">/</span>
            <Link
              href={`/jobs/?field=${encodeURIComponent(primaryField)}`}
              className="no-underline hover:underline"
            >
              {primaryField}
            </Link>
          </>
        )}
        <span aria-hidden="true">/</span>
        <span className="text-[var(--color-text)] font-medium">{job.title}</span>
      </nav>

      {/* Header card */}
      <section className="jobsetu-card mb-6 flex items-start gap-3 min-[760px]:gap-4">
        <div
          aria-hidden="true"
          className="w-[44px] h-[44px] min-[760px]:w-[48px] min-[760px]:h-[48px] rounded-[12px] bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold text-[13px] min-[760px]:text-[14px] flex items-center justify-center shrink-0"
        >
          {orgCode}
        </div>
        <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-[22px] min-[760px]:text-[26px] font-bold m-0 text-[var(--color-text)]">
              {job.title}
            </h1>
          </div>
          <p className="text-[15px] text-[var(--color-muted)] mt-1 mb-3">
            {subtitle}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <span className="jobsetu-tag jobsetu-tag-blue">{qualTag}</span>
            {job.fields.map((f) => (
              <span key={f} className="jobsetu-tag jobsetu-tag-blue">
                {f}
              </span>
            ))}
            <span className="jobsetu-tag jobsetu-tag-muted">
              {formatJobTypeLabel(job.job_type)}
            </span>
            {psuTag && (
              <span className="jobsetu-tag jobsetu-tag-blue">{psuTag}</span>
            )}
            <StatusBadge
              lastDate={job.dates.last_date}
              publishedAt={job.published_at}
              showIfPlainOpen
            />
            {job.is_sample && (
              <span className="jobsetu-tag jobsetu-tag-amber">
                Sample job (placeholder)
              </span>
            )}
          </div>
          <p className="text-[13px] text-[var(--color-muted)] mt-3 mb-0">
            Last checked: {formatLastCheckedIst(job.last_checked_at)}
          </p>
        </div>
      </section>

      <div className="layout-detail">
        <div className="flex flex-col gap-6 min-w-0 [overflow-wrap:anywhere]">
          {/* At a glance */}
          <section className="jobsetu-card">
            <h2 className="text-[20px] font-bold m-0 mb-4">At a glance</h2>
            <div className="grid-3">
              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Vacancies
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {job.vacancies !== null
                    ? job.vacancies.toLocaleString("en-IN")
                    : "See notification"}
                </div>
              </div>

              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Pay
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {job.pay ?? "See notification"}
                </div>
              </div>

              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Age limit
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatAgeRange(job.age)}
                </div>
              </div>

              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Fee
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatFeeSummary(job.fee)}
                </div>
              </div>

              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Selection
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {job.selection.length > 0
                    ? job.selection.join(", ")
                    : "See notification"}
                </div>
              </div>

              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Last date
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatDisplayDate(job.dates.last_date)}
                </div>
              </div>
            </div>
          </section>

          {/* Eligibility */}
          <section className="jobsetu-card">
            <h2 className="text-[20px] font-bold m-0 mb-3">Eligibility</h2>
            <ul className="m-0 pl-5 flex flex-col gap-2 text-[15px]">
              <li>
                <strong>Education:</strong>{" "}
                {job.qualification_text ?? "See official notification"}
              </li>
              {job.qualification.streams.length > 0 && (
                <li>
                  <strong>Streams / Trades:</strong>{" "}
                  {job.qualification.streams.join(", ")}
                </li>
              )}
              {job.gate?.required && (
                <li>
                  <strong>GATE requirement:</strong> Accepted papers{" "}
                  {job.gate.papers.join(", ")} (Years:{" "}
                  {job.gate.years.join(", ")})
                </li>
              )}
              <li>
                <strong>Age:</strong> {formatAgeRange(job.age)}
                {job.age.as_on ? ` as on ${formatDisplayDate(job.age.as_on)}` : ""}
              </li>
              <li>
                <strong>Relaxation:</strong>{" "}
                {formatRelaxationSummary(job.age.relaxation)}
              </li>
              {job.qualification.extra.map((rule, idx) => (
                <li key={idx}>
                  <strong>Additional requirement:</strong> {rule}
                </li>
              ))}
            </ul>
            <p className="text-[13px] text-[var(--color-muted)] mt-4 mb-0">
              Confirm all eligibility rules, category certificates, and physical
              standards with the official notification before applying.
            </p>
          </section>

          {/* Important dates */}
          <section className="jobsetu-card">
            <h2 className="text-[20px] font-bold m-0 mb-4">Important dates</h2>
            <div className="grid-3">
              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Notification
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatDisplayDate(job.dates.notification)}
                </div>
              </div>
              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Apply from
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatDisplayDate(job.dates.apply_start)}
                </div>
              </div>
              <div>
                <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                  Last date
                </div>
                <div className="text-[15px] font-medium mt-1">
                  {formatDisplayDate(job.dates.last_date)}
                </div>
              </div>
              {job.dates.fee_last_date && (
                <div>
                  <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                    Fee last date
                  </div>
                  <div className="text-[15px] font-medium mt-1">
                    {formatDisplayDate(job.dates.fee_last_date)}
                  </div>
                </div>
              )}
              {job.dates.exams.map((exam) => (
                <div key={exam.name}>
                  <div className="text-[12px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                    {exam.name}
                  </div>
                  <div className="text-[15px] font-medium mt-1">{exam.when}</div>
                </div>
              ))}
            </div>
          </section>

          {/* How to apply */}
          <section className="jobsetu-card">
            <h2 className="text-[20px] font-bold m-0 mb-4">How to apply</h2>
            {job.how_to_apply.length === 0 ? (
              <p className="text-[15px] text-[var(--color-muted)] m-0">
                Follow the step-by-step instructions given in the official
                notification PDF before submitting your application on the
                official website.
              </p>
            ) : (
              <ol className="m-0 p-0 list-none flex flex-col gap-3">
                {job.how_to_apply.map((step, idx) => (
                  <li key={idx} className="flex items-start gap-3">
                    <span className="w-[26px] h-[26px] rounded-full bg-[var(--color-navy)] text-white text-[13px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                      {idx + 1}
                    </span>
                    <span className="text-[15px]">{step}</span>
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>

        <JobDetailActions job={job} />
      </div>
    </div>
  );
}
