import type { Metadata } from "next";
import { formatLastCheckedIst } from "@/lib/dates";
import { isSafeHttpUrl } from "@/lib/format";
import { getSourcesCatalog } from "@/lib/jobs.server";

export const metadata: Metadata = {
  title: "Sources we cover",
  description:
    "Official Indian government, defence, banking and PSU recruitment sources tracked by JobSetu and when each source was last checked.",
};

function parseSourceStatus(
  status: string,
  enabled: boolean
): { label: string; note: string | null; badgeClass: string } {
  if (enabled) {
    return {
      label: "Active",
      note: null,
      badgeClass: "jobsetu-tag-green",
    };
  }

  const trimmed = status.trim();
  const parenIndex = trimmed.indexOf(" (");
  if (parenIndex > 0 && trimmed.endsWith(")")) {
    const base = trimmed.slice(0, parenIndex).trim();
    const note = trimmed.slice(parenIndex + 2, -1).trim();
    return {
      label: base,
      note: note || null,
      badgeClass: base.toLowerCase().includes("verify")
        ? "jobsetu-tag-amber"
        : "jobsetu-tag-muted",
    };
  }

  return {
    label: trimmed || "Pending",
    note: null,
    badgeClass: trimmed.toLowerCase().includes("verify")
      ? "jobsetu-tag-amber"
      : "jobsetu-tag-muted",
  };
}

function getDisplayHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "");
  }
}

export default function SourcesPage() {
  const catalog = getSourcesCatalog();
  const allSources = catalog.groups.flatMap((g) => g.sources);
  const activeCount = allSources.filter((s) => s.enabled).length;
  const verifyCount = allSources.length - activeCount;

  return (
    <div className="jobsetu-container pt-[24px] min-[760px]:pt-[36px]">
      <h1 className="text-[26px] min-[760px]:text-[32px] font-bold m-0">
        Sources we cover
      </h1>
      <p className="text-[14px] min-[760px]:text-[15px] text-[var(--color-muted)] mt-2 mb-5 max-w-[780px]">
        {catalog.coverage_note} JobSetu never claims to cover every government
        recruitment in India — only notices from verified sources listed here.
      </p>

      {/* Summary bar */}
      <div className="grid grid-cols-3 gap-2.5 min-[760px]:flex min-[760px]:flex-wrap min-[760px]:items-center min-[760px]:gap-3 mb-6">
        <div className="bg-white border border-[var(--color-border)] rounded-[12px] px-3 py-2.5 min-[760px]:px-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
            Sources
          </div>
          <div className="text-[18px] font-bold text-[var(--color-text)] mt-0.5">
            {allSources.length}
          </div>
        </div>
        <div className="bg-white border border-[var(--color-border)] rounded-[12px] px-3 py-2.5 min-[760px]:px-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
            Active
          </div>
          <div className="text-[18px] font-bold text-[var(--color-green)] mt-0.5">
            {activeCount}
          </div>
        </div>
        <div className="bg-white border border-[var(--color-border)] rounded-[12px] px-3 py-2.5 min-[760px]:px-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
            To verify
          </div>
          <div className="text-[18px] font-bold text-[var(--tag-amber-text)] mt-0.5">
            {verifyCount}
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-5 min-[760px]:gap-6">
        {catalog.groups.map((group) => (
          <section
            key={group.category}
            className="bg-white border border-[var(--color-border)] rounded-[14px] overflow-hidden min-[760px]:p-5"
          >
            <div className="px-4 py-3.5 bg-[#faf9f5] border-b border-[var(--color-border)] min-[760px]:bg-transparent min-[760px]:border-b-0 min-[760px]:p-0 min-[760px]:mb-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[17px] min-[760px]:text-[20px] font-bold m-0 text-[var(--color-text)]">
                  {group.category}
                </h2>
                <span className="jobsetu-tag jobsetu-tag-blue shrink-0">
                  {group.sources.length}
                </span>
              </div>
              <p className="text-[13px] min-[760px]:text-[14px] text-[var(--color-muted)] mt-1 mb-0">
                {group.description}
              </p>
            </div>

            {/* Mobile list (< 760px) */}
            <div className="min-[760px]:hidden divide-y divide-[var(--color-border)]">
              {group.sources.map((src) => {
                const statusInfo = parseSourceStatus(src.status, src.enabled);
                const checkedText = src.last_checked
                  ? formatLastCheckedIst(src.last_checked)
                  : "Not checked yet";

                return (
                  <div
                    key={src.id}
                    className="px-4 py-3.5 flex flex-col gap-1.5"
                  >
                    <div className="text-[14px] font-semibold text-[var(--color-text)] leading-snug [overflow-wrap:anywhere]">
                      {src.name}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                      <span className={`jobsetu-tag ${statusInfo.badgeClass}`}>
                        {statusInfo.label}
                      </span>
                      <span className="text-[12px] text-[var(--color-muted)]">
                        {checkedText}
                      </span>
                    </div>

                    {statusInfo.note && (
                      <p className="text-[12px] text-[var(--color-muted)] m-0">
                        {statusInfo.note}
                      </p>
                    )}

                    <div>
                      {isSafeHttpUrl(src.url) ? (
                        <a
                          href={src.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={`Open official portal for ${src.name}`}
                          className="inline-flex items-center gap-1 text-[13px] font-medium text-[var(--color-navy)] no-underline hover:underline"
                        >
                          <span>{getDisplayHost(src.url)}</span>
                          <span aria-hidden="true">↗</span>
                        </a>
                      ) : (
                        <span className="text-[12px] text-[var(--color-muted)]">
                          Portal URL to be confirmed
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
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
                  {group.sources.map((src) => {
                    const statusInfo = parseSourceStatus(src.status, src.enabled);
                    return (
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
                          <div className="flex flex-col items-start gap-1">
                            <span className={`jobsetu-tag ${statusInfo.badgeClass}`}>
                              {statusInfo.label}
                            </span>
                            {statusInfo.note && (
                              <span className="text-[12px] text-[var(--color-muted)]">
                                {statusInfo.note}
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
