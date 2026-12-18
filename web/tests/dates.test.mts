import test from "node:test";
import assert from "node:assert/strict";
import { diffDays, getJobBadge, toIstDateString } from "@/lib/dates";

test("toIstDateString converts UTC timestamps into IST calendar dates", () => {
  // 19:00 UTC on Dec 17 is 00:30 IST on Dec 18
  assert.equal(toIstDateString("2026-12-17T19:00:00Z"), "2026-12-18");
  assert.equal(toIstDateString("2026-12-17T18:29:00Z"), "2026-12-17");
  assert.equal(toIstDateString("2026-12-24"), "2026-12-24");
  assert.equal(toIstDateString(null), null);
});

test("diffDays handles exact day differences across month and year boundaries", () => {
  assert.equal(diffDays("2026-12-31", "2027-01-01"), 1);
  assert.equal(diffDays("2026-12-18", "2026-12-18"), 0);
  assert.equal(diffDays("2026-12-18", "2026-12-17"), -1);
});

test("getJobBadge follows Section 8 rules across all boundaries", () => {
  const today = "2026-12-18";

  // Closed (< 0 days)
  const closed = getJobBadge("2026-12-17", "2026-12-01", today);
  assert.equal(closed.kind, "closed");
  assert.equal(closed.label, "Closed");
  assert.equal(closed.tone, "muted");
  assert.equal(closed.isClosed, true);

  // Closes today (0 days) still counts as open
  const todayBadge = getJobBadge("2026-12-18", "2026-12-01", today);
  assert.equal(todayBadge.kind, "closing_today");
  assert.equal(todayBadge.label, "Closes today");
  assert.equal(todayBadge.tone, "red");
  assert.equal(todayBadge.isClosed, false);

  // 1 to 7 days -> red
  const oneDay = getJobBadge("2026-12-19", "2026-12-01", today);
  assert.equal(oneDay.label, "Closing in 1 day");
  assert.equal(oneDay.tone, "red");

  const sevenDays = getJobBadge("2026-12-25", "2026-12-01", today);
  assert.equal(sevenDays.label, "Closing in 7 days");
  assert.equal(sevenDays.tone, "red");

  // 8 to 20 days -> amber
  const eightDays = getJobBadge("2026-12-26", "2026-12-01", today);
  assert.equal(eightDays.label, "Closing in 8 days");
  assert.equal(eightDays.tone, "amber");

  const twentyDays = getJobBadge("2027-01-07", "2026-12-01", today);
  assert.equal(twentyDays.label, "Closing in 20 days");
  assert.equal(twentyDays.tone, "amber");

  // > 20 days and published within 3 days -> green New
  const newToday = getJobBadge("2027-01-20", "2026-12-18T08:00:00+05:30", today);
  assert.equal(newToday.kind, "new");
  assert.equal(newToday.label, "New");
  assert.equal(newToday.tone, "green");

  const newThreeDays = getJobBadge("2027-01-20", "2026-12-15T10:00:00+05:30", today);
  assert.equal(newThreeDays.kind, "new");
  assert.equal(newThreeDays.tone, "green");

  // > 20 days and published 4 days ago -> plain Open
  const openOld = getJobBadge("2027-01-20", "2026-12-14T10:00:00+05:30", today);
  assert.equal(openOld.kind, "open");
  assert.equal(openOld.label, "Open");
  assert.equal(openOld.tone, "blue");

  // Null last_date -> Check notification
  const nullDate = getJobBadge(null, "2026-12-18", today);
  assert.equal(nullDate.kind, "check");
  assert.equal(nullDate.label, "Check notification");
  assert.equal(nullDate.tone, "blue");
  assert.equal(nullDate.isClosed, false);
});
