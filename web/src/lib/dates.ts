const MONTHS_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

export type BadgeTone = "red" | "amber" | "green" | "blue" | "muted";

export interface JobDateBadge {
  kind:
    | "closed"
    | "closing_today"
    | "closing_red"
    | "closing_amber"
    | "new"
    | "open"
    | "check";
  label: string;
  tone: BadgeTone;
  daysLeft: number | null;
  isClosed: boolean;
}

export function getTodayIst(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

export function toIstDateString(dateTimeStr: string | null | undefined): string | null {
  if (!dateTimeStr) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(dateTimeStr)) {
    return dateTimeStr;
  }
  const parsed = new Date(dateTimeStr);
  if (Number.isNaN(parsed.getTime())) return null;
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(parsed);
}

export function parseIsoDateToUtcMs(dateStr: string): number | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateStr.trim());
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const utc = Date.UTC(year, month - 1, day);
  const check = new Date(utc);
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }
  return utc;
}

export function diffDays(fromIso: string, toIso: string): number | null {
  const fromMs = parseIsoDateToUtcMs(fromIso);
  const toMs = parseIsoDateToUtcMs(toIso);
  if (fromMs === null || toMs === null) return null;
  return Math.round((toMs - fromMs) / 86_400_000);
}

export function getJobBadge(
  lastDate: string | null,
  publishedAt: string | null,
  todayIst: string
): JobDateBadge {
  if (!lastDate) {
    return {
      kind: "check",
      label: "Check notification",
      tone: "blue",
      daysLeft: null,
      isClosed: false,
    };
  }

  const daysLeft = diffDays(todayIst, lastDate);
  if (daysLeft === null) {
    return {
      kind: "check",
      label: "Check notification",
      tone: "blue",
      daysLeft: null,
      isClosed: false,
    };
  }

  if (daysLeft < 0) {
    return {
      kind: "closed",
      label: "Closed",
      tone: "muted",
      daysLeft,
      isClosed: true,
    };
  }

  if (daysLeft === 0) {
    return {
      kind: "closing_today",
      label: "Closes today",
      tone: "red",
      daysLeft: 0,
      isClosed: false,
    };
  }

  if (daysLeft <= 7) {
    return {
      kind: "closing_red",
      label: daysLeft === 1 ? "Closing in 1 day" : `Closing in ${daysLeft} days`,
      tone: "red",
      daysLeft,
      isClosed: false,
    };
  }

  if (daysLeft <= 20) {
    return {
      kind: "closing_amber",
      label: `Closing in ${daysLeft} days`,
      tone: "amber",
      daysLeft,
      isClosed: false,
    };
  }

  const pubDate = toIstDateString(publishedAt);
  if (pubDate) {
    const ageDays = diffDays(pubDate, todayIst);
    if (ageDays !== null && ageDays >= 0 && ageDays <= 3) {
      return {
        kind: "new",
        label: "New",
        tone: "green",
        daysLeft,
        isClosed: false,
      };
    }
  }

  return {
    kind: "open",
    label: "Open",
    tone: "blue",
    daysLeft,
    isClosed: false,
  };
}

export function formatDisplayDate(isoStr: string | null | undefined): string {
  if (!isoStr) return "See notification";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoStr.trim());
  if (!match) return isoStr;
  const year = Number(match[1]);
  const monthIdx = Number(match[2]) - 1;
  const day = match[3];
  const monthName = MONTHS_SHORT[monthIdx];
  if (!monthName) return isoStr;
  return `${day} ${monthName} ${year}`;
}

export function formatLastCheckedIst(isoStr: string | null | undefined): string {
  if (!isoStr) return "Not yet checked";
  const parsed = new Date(isoStr);
  if (Number.isNaN(parsed.getTime())) return isoStr;
  return (
    new Intl.DateTimeFormat("en-IN", {
      timeZone: "Asia/Kolkata",
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(parsed) + " IST"
  );
}
