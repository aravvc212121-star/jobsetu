import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { assessEligibility } from "@/lib/eligibility";
import { DEFAULT_FILTERS, filterAndSortJobs } from "@/lib/filters";
import { formatDisplayDate } from "@/lib/dates";
import { toJobSummary } from "@/lib/format";
import type { JobRecord, UserProfile } from "@/types/job";

const JOBS_DIR = path.resolve(import.meta.dirname, "..", "..", "data", "jobs");

function loadJobs(): JobRecord[] {
  return fs
    .readdirSync(JOBS_DIR)
    .filter((name) => name.endsWith(".json"))
    .map((name) =>
      JSON.parse(fs.readFileSync(path.join(JOBS_DIR, name), "utf8")) as JobRecord
    );
}

test("all job JSON files in data/jobs/ conform to allowed fields and unique slugs", () => {
  const jobs = loadJobs();
  assert.ok(jobs.length >= 10);

  const allowedLevels = new Set([
    "10th",
    "12th",
    "iti",
    "diploma",
    "graduate",
    "postgraduate",
  ]);
  const allowedFields = new Set([
    "Railways",
    "Banking",
    "SSC",
    "UPSC",
    "Defence",
    "Police",
    "Teaching",
    "PSU",
    "Health",
    "State PSC",
  ]);

  const slugs = new Set<string>();
  for (const job of jobs) {
    assert.ok(job.id);
    assert.ok(job.slug);
    assert.equal(job.is_sample, false, `Sample flag must be false in data/jobs/: ${job.id}`);
    assert.equal(slugs.has(job.slug), false, `Duplicate slug ${job.slug}`);
    slugs.add(job.slug);
    assert.ok(job.fields.length > 0);
    for (const f of job.fields) {
      assert.equal(allowedFields.has(f), true, `Invalid field ${f}`);
    }
    if (job.qualification.min_level) {
      assert.equal(allowedLevels.has(job.qualification.min_level), true);
    }
    if (job.dates.last_date) {
      assert.notEqual(formatDisplayDate(job.dates.last_date), job.dates.last_date);
    }
  }
});

test("real approved jobs dataset filters open jobs and evaluates eligibility accurately", () => {
  const summaries = loadJobs().map(toJobSummary);
  const today = "2026-12-18";

  const open = filterAndSortJobs(summaries, DEFAULT_FILTERS, today);
  assert.ok(open.length >= 10);

  const gradProfile: UserProfile = {
    qualificationLevel: "graduate",
    degrees: [],
    stream: "General",
    dob: "2002-03-14",
    category: "OBC",
    domicileState: "Maharashtra",
    pwbd: false,
    exServiceman: false,
    gatePaper: "",
    gateYear: "",
  };

  const sbiRajbhasha = summaries.find((j) => j.id === "sbi-rajbhasha-adhikari-2026");
  assert.ok(sbiRajbhasha);
  // Graduate checking Postgraduate job -> almost_eligible (level short)
  assert.equal(assessEligibility(sbiRajbhasha, gradProfile, today).status, "almost_eligible");

  const rcfAttendant = summaries.find((j) => j.id === "rcf-equipment-attendant-gr2-2026");
  assert.ok(rcfAttendant);
  // Graduate satisfies 10th level & age 24 <= 30, extra HMV licence rule -> check_conditions
  assert.equal(assessEligibility(rcfAttendant, gradProfile, today).status, "check_conditions");

  const nhpcCivil = summaries.find((j) => j.id === "nhpc-te-civil-2026");
  assert.ok(nhpcCivil);
  assert.equal(Boolean(nhpcCivil.gate?.required), true);

  assert.ok(open.length >= 55, `Expected >= 55 real open jobs, found ${open.length}`);
});
