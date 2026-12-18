import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "About JobSetu",
  description:
    "How JobSetu collects Indian government job notifications from tracked official sources and presents plain-language eligibility details.",
};

export default function AboutPage() {
  return (
    <div className="jobsetu-container pt-[36px] max-w-[820px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 mb-4">
        About JobSetu
      </h1>
      <div className="jobsetu-card flex flex-col gap-4 text-[15px]">
        <p className="m-0">
          JobSetu organizes Indian government, banking, defence, railway, and PSU
          recruitment notifications by qualification and field, explains
          eligibility in plain words, and sends you directly to the official
          recruitment website.
        </p>
        <p className="m-0">
          <strong>How listings are prepared:</strong> Notices are collected only
          from official websites listed on our{" "}
          <Link href="/sources/" className="underline text-[var(--color-navy)]">
            Sources we cover
          </Link>{" "}
          page, and every published entry is manually reviewed against the
          source notification before going live.
        </p>
        <p className="m-0">
          <strong>What JobSetu does not do:</strong> JobSetu is an independent
          informational directory. We never accept job applications, never
          collect fees, and never ask you to create an account.
        </p>
      </div>
    </div>
  );
}
