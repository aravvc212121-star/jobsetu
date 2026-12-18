"use client";

import type { BadgeTone } from "@/lib/dates";
import { getJobBadge } from "@/lib/dates";
import { useTodayIst } from "@/lib/useTodayIst";

const TONE_CLASS: Record<BadgeTone, string> = {
  red: "jobsetu-tag jobsetu-tag-red",
  amber: "jobsetu-tag jobsetu-tag-amber",
  green: "jobsetu-tag jobsetu-tag-green",
  blue: "jobsetu-tag jobsetu-tag-blue",
  muted: "jobsetu-tag jobsetu-tag-muted",
};

export function StatusBadge({
  lastDate,
  publishedAt,
  showIfPlainOpen = false,
}: {
  lastDate: string | null;
  publishedAt: string | null;
  showIfPlainOpen?: boolean;
}) {
  const todayIst = useTodayIst();

  if (!todayIst) {
    if (!lastDate) {
      return <span className={TONE_CLASS.blue}>Check notification</span>;
    }
    return <span className="jobsetu-tag jobsetu-tag-blue opacity-0">Open</span>;
  }

  const badge = getJobBadge(lastDate, publishedAt, todayIst);
  if (badge.kind === "open" && !showIfPlainOpen) {
    return null;
  }

  return <span className={TONE_CLASS[badge.tone]}>{badge.label}</span>;
}
