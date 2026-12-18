import type { Metadata } from "next";
import { formatLastCheckedIst } from "@/lib/dates";
import { isSafeHttpUrl } from "@/lib/format";
import { getSourcesCatalog } from "@/lib/jobs.server";

export const metadata: Metadata = {
  title: "Sources we cover",
  description:
    "Official Indian government, defence, banking and PSU recruitment sources tracked by JobSetu and when each source was last checked.",
};

export default function SourcesPage() {
  const catalog = getSourcesCatalog();

  return (
    <div className="jobsetu-container pt-[36px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0">
        Sources we cover
      </h1>
      <p className="text-[15px] text-[var(--color-muted)] mt-2 mb-6 max-w-[780px]">
        {catalog.coverage_note} JobSetu never claims to cover every government
        recruitment in India — only notices from verified sources listed here.
      </p>

      <div className="flex flex-col gap-6">
        {catalog.groups.map((group) => (
          <section key={group.category} className="jobsetu-card">
            <div className="mb-4">
              <h2 className="text-[20px] font-bold m-0">{group.category}</h2>
              <p className="text-[14px] text-[var(--color-muted)] mt-1 mb-0">
                {group.description}
              </p>
            </div>

            {/* Mobile cards (< 760px) */}
            <div className="min-[760px]:hidden flex flex-col gap-3">
              {group.sources.map((src) => (
                <div
                  key={src.id}
                  className="rounded-[10px] border border-[var(--color-border)] p-3 flex flex-col gap-1.5 text-[14px]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-semibold text-[var(--color-text)] min-w-0 [overflow-wrap:anywhere]">
                      {src.name}
                    </span>
                    <span
                      className={`jobsetu-tag shrink-0 ${
                        src.enabled ? "jobsetu-tag-green" : "jobsetu-tag-muted"
                      }`}
                    >
                      {src.enabled ? "Active" : src.status}
                    </span>
                  </div>
                  <div>
                    {isSafeHttpUrl(src.url) ? (
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[var(--color-navy)] underline break-all text-[13px]"
                      >
                        {src.url.replace(/^https?:\/\//, "")}
                      </a>
                    ) : (
                      <span className="text-[var(--color-muted)] text-[13px]">
                        To be confirmed on official site
                      </span>
                    )}
                  </div>
                  <div className="text-[12px] text-[var(--color-muted)]">
                    Last checked: {formatLastCheckedIst(src.last_checked)}
                  </div>
                </div>
              ))}
            </div>

            {/* Desktop table (>= 760px) */}
            <div className="hidden min-[760px]:block overflow-x-auto">
              <table className="w-full border-collapse text-left text-[14px]">
                <thead>
                  <tr className="border-b border-[var(--color-border)] text-[var(--color-muted)]">
                    <th className="py-2.5 pr-4 font-semibold">Recruiter</th>
                    <th className="py-2.5 pr-4 font-semibold">Official URL</th>
                    <th className="py-2.5 pr-4 font-semibold">Last checked</th>
                    <th className="py-2.5 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {group.sources.map((src) => (
                    <tr
                      key={src.id}
                      className="border-b border-[var(--color-border)] last:border-b-0"
                    >
                      <td className="py-3 pr-4 font-medium">{src.name}</td>
                      <td className="py-3 pr-4">
                        {isSafeHttpUrl(src.url) ? (
                          <a
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[var(--color-navy)] underline break-all"
                          >
                            {src.url.replace(/^https?:\/\//, "")}
                          </a>
                        ) : (
                          <span className="text-[var(--color-muted)]">
                            To be confirmed on official site
                          </span>
                        )}
                      </td>
                      <td className="py-3 pr-4 text-[var(--color-muted)] whitespace-nowrap">
                        {formatLastCheckedIst(src.last_checked)}
                      </td>
                      <td className="py-3">
                        <span
                          className={`jobsetu-tag ${
                            src.enabled
                              ? "jobsetu-tag-green"
                              : "jobsetu-tag-muted"
                          }`}
                        >
                          {src.enabled ? "Active" : src.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
