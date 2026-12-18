import { diffDays, getTodayIst, parseIsoDateToUtcMs } from "@/lib/dates";

function addDaysToIso(isoDate: string, deltaDays: number): string {
  const utc = parseIsoDateToUtcMs(isoDate);
  if (utc === null) return isoDate;
  const shifted = new Date(utc + deltaDays * 86_400_000);
  const y = shifted.getUTCFullYear();
  const m = String(shifted.getUTCMonth() + 1).padStart(2, "0");
  const d = String(shifted.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function toIcsDate(isoDate: string): string {
  return isoDate.replace(/-/g, "");
}

function escapeIcsText(text: string): string {
  return text
    .replace(/\\/g, "\\\\")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,")
    .replace(/\r?\n/g, "\\n");
}

export function buildReminderIcs(params: {
  slug: string;
  title: string;
  organization: string;
  lastDate: string;
  pageUrl: string;
  todayIst?: string;
}): string {
  const todayIst = params.todayIst ?? getTodayIst();
  const daysLeft = diffDays(todayIst, params.lastDate);
  const reminderIso =
    daysLeft !== null && daysLeft < 3
      ? todayIst
      : addDaysToIso(params.lastDate, -3);
  const endIso = addDaysToIso(reminderIso, 1);

  const summary = `Apply reminder: ${params.title} (${params.organization})`;
  const description = `Last date to apply: ${params.lastDate}. Check official notification and apply via ${params.pageUrl}`;
  const dtStamp = new Date()
    .toISOString()
    .replace(/[-:]/g, "")
    .replace(/\.\d{3}Z$/, "Z");

  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//JobSetu//Application Reminder//EN",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    `UID:${params.slug}-${toIcsDate(reminderIso)}@jobsetu`,
    `DTSTAMP:${dtStamp}`,
    `DTSTART;VALUE=DATE:${toIcsDate(reminderIso)}`,
    `DTEND;VALUE=DATE:${toIcsDate(endIso)}`,
    `SUMMARY:${escapeIcsText(summary)}`,
    `DESCRIPTION:${escapeIcsText(description)}`,
    "END:VEVENT",
    "END:VCALENDAR",
  ].join("\r\n");
}

export function downloadReminderIcs(params: {
  slug: string;
  title: string;
  organization: string;
  lastDate: string;
  pageUrl: string;
}): void {
  const content = buildReminderIcs(params);
  const blob = new Blob([content], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${params.slug}-reminder.ics`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
