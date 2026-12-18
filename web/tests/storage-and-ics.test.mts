import test from "node:test";
import assert from "node:assert/strict";
import { buildReminderIcs } from "@/lib/ics";
import {
  getAppliedJobIds,
  getSavedJobIds,
  removeSavedJobId,
  toggleAppliedJobId,
  toggleSavedJobId,
} from "@/lib/storage";

function installMockLocalStorage(opts: { blocked?: boolean; initial?: Record<string, string> } = {}) {
  const store = new Map<string, string>(Object.entries(opts.initial ?? {}));
  const mockStorage = {
    getItem(key: string) {
      if (opts.blocked) throw new Error("SecurityError: storage blocked");
      return store.has(key) ? store.get(key)! : null;
    },
    setItem(key: string, val: string) {
      if (opts.blocked) throw new Error("SecurityError: storage blocked");
      store.set(key, val);
    },
    removeItem(key: string) {
      if (opts.blocked) throw new Error("SecurityError: storage blocked");
      store.delete(key);
    },
  };
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { localStorage: mockStorage },
  });
}

function clearMockWindow() {
  // @ts-expect-error test cleanup
  delete globalThis.window;
}

test("localStorage saves, toggles, removes, and tracks applied jobs safely", () => {
  installMockLocalStorage();
  try {
    assert.deepEqual(getSavedJobIds(), { value: [], available: true });
    assert.deepEqual(toggleSavedJobId("job-1"), { value: ["job-1"], available: true });
    assert.deepEqual(toggleSavedJobId("job-2"), { value: ["job-1", "job-2"], available: true });
    assert.deepEqual(removeSavedJobId("job-1"), { value: ["job-2"], available: true });
    assert.deepEqual(toggleAppliedJobId("job-2"), { value: ["job-2"], available: true });
    assert.deepEqual(getAppliedJobIds(), { value: ["job-2"], available: true });
    assert.deepEqual(toggleAppliedJobId("job-2"), { value: [], available: true });
  } finally {
    clearMockWindow();
  }
});

test("blocked or corrupted localStorage fails gracefully without throwing", () => {
  installMockLocalStorage({ blocked: true });
  try {
    const saved = getSavedJobIds();
    assert.deepEqual(saved, { value: [], available: false });
    const toggled = toggleSavedJobId("job-1");
    assert.equal(toggled.available, false);
  } finally {
    clearMockWindow();
  }

  installMockLocalStorage({ initial: { jobsetu_saved_ids_v1: "{not-json" } });
  try {
    const saved = getSavedJobIds();
    assert.deepEqual(saved, { value: [], available: false });
  } finally {
    clearMockWindow();
  }
});

test("buildReminderIcs schedules 3 days before last_date, or today if fewer than 3 days remain", () => {
  // 10 days before last_date -> reminder on 2026-12-21
  const tenDaysIcs = buildReminderIcs({
    slug: "ibps-clerk-2026",
    title: "Clerk (CSA)",
    organization: "IBPS",
    lastDate: "2026-12-24",
    pageUrl: "https://jobsetu.pages.dev/jobs/ibps-clerk-2026/",
    todayIst: "2026-12-14",
  });
  assert.match(tenDaysIcs, /BEGIN:VCALENDAR/);
  assert.match(tenDaysIcs, /DTSTART;VALUE=DATE:20261221/);
  assert.match(tenDaysIcs, /DTEND;VALUE=DATE:20261222/);
  assert.match(tenDaysIcs, /SUMMARY:Apply reminder: Clerk \(CSA\) \(IBPS\)/);

  // Only 2 days remaining -> reminder set for today (2026-12-22)
  const twoDaysIcs = buildReminderIcs({
    slug: "ibps-clerk-2026",
    title: "Clerk (CSA)",
    organization: "IBPS",
    lastDate: "2026-12-24",
    pageUrl: "https://jobsetu.pages.dev/jobs/ibps-clerk-2026/",
    todayIst: "2026-12-22",
  });
  assert.match(twoDaysIcs, /DTSTART;VALUE=DATE:20261222/);
  assert.match(twoDaysIcs, /DTEND;VALUE=DATE:20261223/);

  // 0 days remaining (last date today) -> reminder set for today (2026-12-24)
  const zeroDaysIcs = buildReminderIcs({
    slug: "ibps-clerk-2026",
    title: "Clerk (CSA)",
    organization: "IBPS",
    lastDate: "2026-12-24",
    pageUrl: "https://jobsetu.pages.dev/jobs/ibps-clerk-2026/",
    todayIst: "2026-12-24",
  });
  assert.match(zeroDaysIcs, /DTSTART;VALUE=DATE:20261224/);
});
