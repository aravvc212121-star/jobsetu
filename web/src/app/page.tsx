import Link from "next/link";
import { HomeJobSections } from "@/components/HomeJobSections";
import { HomeSearchBox } from "@/components/HomeSearchBox";
import {
  JOB_FIELDS,
  POPULAR_FIELDS,
  QUALIFICATION_TILES,
} from "@/lib/constants";
import { getAllJobSummaries } from "@/lib/jobs.server";

export default function HomePage() {
  const jobs = getAllJobSummaries();

  return (
    <div>
      {/* White hero band matching the design */}
      <section className="bg-white border-b border-[var(--color-border)] pt-[28px] pb-[28px] min-[760px]:pt-[48px] min-[760px]:pb-[40px]">
        <div className="jobsetu-container">
          <h1 className="jobsetu-hero-title m-0">
            Government jobs, sorted by your degree.
          </h1>
          <p className="text-[17px] text-[var(--color-muted)] mt-3 mb-0 max-w-[660px]">
            Openings from tracked official sources, eligibility explained in plain
            words, and a direct link to the official application form.
          </p>

          <HomeSearchBox />

          <div className="flex flex-wrap items-center gap-2 mt-4">
            <span className="text-[14px] text-[var(--color-muted)] mr-1">
              Popular:
            </span>
            {POPULAR_FIELDS.map((field) => (
              <Link
                key={field}
                href={`/jobs/?field=${encodeURIComponent(field)}`}
                className="jobsetu-chip"
              >
                {field}
              </Link>
            ))}
          </div>
        </div>
      </section>

      <div className="jobsetu-container">
        <section className="pt-[32px] min-[760px]:pt-[48px]">
          <h2 className="jobsetu-section-title m-0 mb-5">
            Browse by qualification
          </h2>
          <div className="grid-4">
            {QUALIFICATION_TILES.map((tile) => (
              <Link
                key={tile.id}
                href={`/jobs/?${tile.queryString}`}
                className="jobsetu-card !p-3.5 min-[760px]:!p-5 no-underline hover:border-[var(--color-navy)] transition-colors flex flex-col justify-between h-full"
              >
                <div className="text-[15px] min-[760px]:text-[17px] leading-[1.3] font-bold text-[var(--color-text)]">
                  {tile.title}
                </div>
                <div className="text-[12px] min-[760px]:text-[14px] text-[var(--color-muted)] mt-1">
                  {tile.subtitle}
                </div>
              </Link>
            ))}
          </div>
        </section>

        <section className="pt-[32px] min-[760px]:pt-[48px]">
          <h2 className="jobsetu-section-title m-0 mb-5">Browse by field</h2>
          <div className="flex flex-wrap gap-2.5">
            {JOB_FIELDS.map((field) => (
              <Link
                key={field}
                href={`/jobs/?field=${encodeURIComponent(field)}`}
                className="jobsetu-chip"
              >
                {field}
              </Link>
            ))}
          </div>
        </section>

        <HomeJobSections jobs={jobs} />
      </div>
    </div>
  );
}
