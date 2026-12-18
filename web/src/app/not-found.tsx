import Link from "next/link";

export default function NotFound() {
  return (
    <div className="jobsetu-container pt-[48px] max-w-[680px] text-center">
      <div className="jobsetu-card py-12 px-6">
        <span className="jobsetu-tag jobsetu-tag-blue mb-3">404</span>
        <h1 className="text-[28px] font-bold m-0 mb-2">Page not found</h1>
        <p className="text-[15px] text-[var(--color-muted)] m-0 mb-6">
          That job listing or page could not be found. It may have moved or the
          address may have a typo.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Link href="/" className="jobsetu-btn jobsetu-btn-outline">
            Go to Home
          </Link>
          <Link href="/jobs/" className="jobsetu-btn jobsetu-btn-navy">
            Browse All Jobs
          </Link>
        </div>
      </div>
    </div>
  );
}
