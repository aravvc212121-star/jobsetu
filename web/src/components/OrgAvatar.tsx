"use client";

import { useState } from "react";
import type { JobSummary } from "@/types/job";
import { getOrgBadgeCode } from "@/lib/format";

const ORG_LOGO_PATHS: Record<string, string> = {
  barc: "/logos/barc.png",
  bob: "/logos/bob.png",
  bom: "/logos/bom.png",
  drdo: "/logos/drdo.png",
  eximbank: "/logos/eximbank.png",
  gridindia: "/logos/gridindia.png",
  gssc: "/logos/gssc.png",
  ipa: "/logos/ipa.png",
  ircon: "/logos/ircon.png",
  isi: "/logos/isi.png",
  joinindiannavy: "/logos/joinindiannavy.png",
  mdl: "/logos/mdl.svg",
  midhani: "/logos/midhani.png",
  nhpc: "/logos/nhpc.png",
  rbi: "/logos/rbi.png",
  rcf: "/logos/rcf.png",
  rrcer: "/logos/rrcer.png",
  sbi: "/logos/sbi.png",
  ssc: "/logos/ssc.png",
  upsc: "/logos/upsc.png",
  wapcos: "/logos/wapcos.png",
};

export function OrgAvatar({
  job,
  size = "md",
}: {
  job: Pick<JobSummary, "source" | "organization">;
  size?: "sm" | "md";
}) {
  const [imgFailed, setImgFailed] = useState(false);
  const logoSrc = ORG_LOGO_PATHS[job.source.toLowerCase()];
  const orgCode = getOrgBadgeCode(job);

  const boxClass =
    size === "sm"
      ? "w-[32px] h-[32px] rounded-[8px] text-[11px]"
      : "w-[44px] h-[44px] min-[760px]:w-[48px] min-[760px]:h-[48px] rounded-[12px] text-[13px] min-[760px]:text-[14px]";

  if (logoSrc && !imgFailed) {
    return (
      <div
        aria-hidden="true"
        className={`${boxClass} bg-white border border-[var(--color-border)] overflow-hidden flex items-center justify-center shrink-0 p-1`}
      >
        {/* Static export uses unoptimized images; local logos load directly from public/logos */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={logoSrc}
          alt=""
          loading="lazy"
          decoding="async"
          onError={() => setImgFailed(true)}
          className="w-full h-full object-contain"
        />
      </div>
    );
  }

  return (
    <div
      aria-hidden="true"
      className={`${boxClass} bg-[var(--tag-blue-bg)] text-[var(--color-navy)] font-bold flex items-center justify-center shrink-0`}
    >
      {orgCode}
    </div>
  );
}
