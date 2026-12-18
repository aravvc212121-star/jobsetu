import test from "node:test";
import assert from "node:assert/strict";
import { assessEligibility, calculateCompletedYears } from "@/lib/eligibility";
import type { JobSummary, UserProfile } from "@/types/job";

function makeJob(overrides: Partial<JobSummary> = {}): JobSummary {
  return {
    id: "test-job-1",
    slug: "test-job-1",
    title: "Test Post",
    organization: "Test Commission",
    source: "ssc",
    employer_type: "central",
    psu_category: null,
    job_type: "regular",
    fields: ["SSC"],
    states: ["ALL"],
    vacancies: 100,
    qualification: {
      min_level: "graduate",
      degrees: [],
      streams: [],
      extra: [],
    },
    qualification_text: "Any graduate",
    age: {
      min: 18,
      max: 30,
      as_on: "2027-01-01",
      born_from: null,
      born_to: null,
      relaxation: { OBC: 3, SC: 5, ST: 5, PwBD: 10 },
    },
    gate: null,
    dates: {
      notification: "2026-12-15",
      apply_start: "2026-12-15",
      last_date: "2027-01-15",
    },
    links: { apply: null },
    published_at: "2026-12-15T10:00:00+05:30",
    updated_at: "2026-12-15T10:00:00+05:30",
    is_sample: true,
    ...overrides,
  };
}

function makeProfile(overrides: Partial<UserProfile> = {}): UserProfile {
  return {
    qualificationLevel: "graduate",
    degrees: [],
    stream: "",
    dob: "2000-06-15",
    category: "General",
    domicileState: "Uttar Pradesh",
    pwbd: false,
    exServiceman: false,
    gatePaper: "",
    gateYear: "",
    ...overrides,
  };
}

test("calculateCompletedYears computes exact age on cut-off date including leap birthdays", () => {
  assert.equal(calculateCompletedYears("1997-01-01", "2027-01-01"), 30);
  assert.equal(calculateCompletedYears("1997-01-02", "2027-01-01"), 29);
  assert.equal(calculateCompletedYears("1996-12-31", "2027-01-01"), 30);
  // Leap birthday 29 Feb 2000 on 28 Feb 2027 vs 01 Mar 2027
  assert.equal(calculateCompletedYears("2000-02-29", "2027-02-28"), 26);
  assert.equal(calculateCompletedYears("2000-02-29", "2027-03-01"), 27);
  // Invalid date
  assert.equal(calculateCompletedYears("2001-02-29", "2027-01-01"), null);
});

test("age uses job's as_on cut-off date rather than today", () => {
  const job = makeJob({
    age: {
      min: 18,
      max: 30,
      as_on: "2027-01-01",
      born_from: null,
      born_to: null,
      relaxation: {},
    },
  });
  const today = "2026-12-18";

  // Born 1996-12-25: 29 on today (2026-12-18), but turns 30 on 2026-12-25 -> 30 on 2027-01-01 (eligible)
  const res30 = assessEligibility(job, makeProfile({ dob: "1996-12-25" }), today);
  assert.equal(res30.status, "eligible");

  // Born 1996-12-10: 30 on 2026-12-10, still 30 on 2027-01-01 -> eligible
  // Born 1996-12-31 vs 1997-01-01 vs 1995-12-31:
  const tooOld = assessEligibility(job, makeProfile({ dob: "1995-12-31" }), today);
  assert.equal(tooOld.status, "not_eligible");

  // Turns 18 on 2027-01-01 -> eligible on as_on even though 17 today
  const turns18OnCutOff = assessEligibility(job, makeProfile({ dob: "2009-01-01" }), today);
  assert.equal(turns18OnCutOff.status, "eligible");

  // Turns 18 on 2027-01-02 -> 17 on as_on -> not eligible
  const tooYoung = assessEligibility(job, makeProfile({ dob: "2009-01-02" }), today);
  assert.equal(tooYoung.status, "not_eligible");
});

test("born_from and born_to take precedence and never assume unlisted relaxation", () => {
  const cdsJob = makeJob({
    age: {
      min: 19,
      max: 24,
      as_on: "2028-01-01",
      born_from: "2003-01-02",
      born_to: "2009-01-01",
      relaxation: {},
    },
  });

  assert.equal(
    assessEligibility(cdsJob, makeProfile({ dob: "2003-01-02" }), "2026-12-18").status,
    "eligible"
  );
  assert.equal(
    assessEligibility(cdsJob, makeProfile({ dob: "2009-01-01" }), "2026-12-18").status,
    "eligible"
  );
  // Even for SC, relaxation is {} so no assumed relaxation applies
  assert.equal(
    assessEligibility(
      cdsJob,
      makeProfile({ dob: "2003-01-01", category: "SC" }),
      "2026-12-18"
    ).status,
    "not_eligible"
  );
});

test("relaxation applies only when stated on the job", () => {
  const job = makeJob({
    age: {
      min: 18,
      max: 28,
      as_on: "2027-01-01",
      born_from: null,
      born_to: null,
      relaxation: { OBC: 3, SC: 5 },
    },
  });
  const today = "2026-12-18";

  // Age 31 on 2027-01-01 -> General fails, OBC (28+3=31) passes, ST (unlisted) fails
  assert.equal(
    assessEligibility(job, makeProfile({ dob: "1996-01-01", category: "General" }), today).status,
    "not_eligible"
  );
  assert.equal(
    assessEligibility(job, makeProfile({ dob: "1996-01-01", category: "OBC" }), today).status,
    "eligible"
  );
  assert.equal(
    assessEligibility(job, makeProfile({ dob: "1996-01-01", category: "ST" }), today).status,
    "not_eligible"
  );
  // PwBD unlisted -> fails
  assert.equal(
    assessEligibility(job, makeProfile({ dob: "1996-01-01", pwbd: true }), today).status,
    "not_eligible"
  );
});

test("qualification hierarchy: PG > Graduate > 12th > 10th, and ITI/Diploma cover 10th only", () => {
  const job10th = makeJob({ qualification: { min_level: "10th", degrees: [], streams: [], extra: [] } });
  const job12th = makeJob({ qualification: { min_level: "12th", degrees: [], streams: [], extra: [] } });
  const jobIti = makeJob({ qualification: { min_level: "iti", degrees: [], streams: [], extra: [] } });
  const jobGrad = makeJob({ qualification: { min_level: "graduate", degrees: [], streams: [], extra: [] } });
  const jobPg = makeJob({ qualification: { min_level: "postgraduate", degrees: [], streams: [], extra: [] } });
  const today = "2026-12-18";

  // Postgraduate covers grad, 12th, 10th
  assert.equal(assessEligibility(jobPg, makeProfile({ qualificationLevel: "postgraduate" }), today).status, "eligible");
  assert.equal(assessEligibility(jobGrad, makeProfile({ qualificationLevel: "postgraduate" }), today).status, "eligible");
  assert.equal(assessEligibility(job12th, makeProfile({ qualificationLevel: "postgraduate" }), today).status, "eligible");
  assert.equal(assessEligibility(job10th, makeProfile({ qualificationLevel: "postgraduate" }), today).status, "eligible");

  // ITI & Diploma cover 10th, NOT 12th
  assert.equal(assessEligibility(job10th, makeProfile({ qualificationLevel: "iti" }), today).status, "eligible");
  assert.equal(assessEligibility(job10th, makeProfile({ qualificationLevel: "diploma" }), today).status, "eligible");
  assert.equal(assessEligibility(job12th, makeProfile({ qualificationLevel: "iti" }), today).status, "almost_eligible");
  assert.equal(assessEligibility(job12th, makeProfile({ qualificationLevel: "diploma" }), today).status, "almost_eligible");
  assert.equal(assessEligibility(jobIti, makeProfile({ qualificationLevel: "12th" }), today).status, "almost_eligible");
});

test("specific degrees, streams, GATE, extra rules, and domicile work as specified", () => {
  const ongcJob = makeJob({
    qualification: {
      min_level: "graduate",
      degrees: ["B.Tech/B.E."],
      streams: ["Mechanical", "Civil"],
      extra: ["Minimum 60% marks"],
    },
    gate: { required: true, papers: ["ME", "CE"], years: [2026, 2025] },
  });
  const today = "2026-12-18";

  // Missing B.Tech degree (and no GATE entered) -> almost_eligible
  const noDeg = assessEligibility(ongcJob, makeProfile({ qualificationLevel: "graduate" }), today);
  assert.equal(noDeg.status, "almost_eligible");
  assert.match(noDeg.reasons[0], /B\.Tech\/B\.E\./);

  // Has B.Tech Mechanical, no GATE entered -> check_conditions
  const noGate = assessEligibility(
    ongcJob,
    makeProfile({ degrees: ["B.Tech/B.E."], stream: "Mechanical" }),
    today
  );
  assert.equal(noGate.status, "check_conditions");

  // Has B.Tech Mechanical + GATE ME 2026 -> still check_conditions because of extra rule ("Minimum 60% marks")
  const hasGate = assessEligibility(
    ongcJob,
    makeProfile({
      degrees: ["B.Tech/B.E."],
      stream: "Mechanical",
      gatePaper: "ME",
      gateYear: "2026",
    }),
    today
  );
  assert.equal(hasGate.status, "check_conditions");

  // Wrong stream (Electrical) + wrong GATE -> multiple qualification failures -> not_eligible
  const wrongBoth = assessEligibility(
    ongcJob,
    makeProfile({
      degrees: ["B.Tech/B.E."],
      stream: "Electrical",
      gatePaper: "EE",
      gateYear: "2026",
    }),
    today
  );
  assert.equal(wrongBoth.status, "not_eligible");

  // Domicile failure -> not_eligible
  const stateJob = makeJob({ states: ["Uttar Pradesh"] });
  assert.equal(
    assessEligibility(stateJob, makeProfile({ domicileState: "Maharashtra" }), today).status,
    "not_eligible"
  );
  assert.equal(
    assessEligibility(stateJob, makeProfile({ domicileState: "Uttar Pradesh" }), today).status,
    "eligible"
  );

  // Trade/stream check on ITI job without specific degree
  const itiJob = makeJob({
    qualification: {
      min_level: "iti",
      degrees: [],
      streams: ["Fitter", "Electrician"],
      extra: [],
    },
  });
  assert.equal(
    assessEligibility(itiJob, makeProfile({ qualificationLevel: "iti", stream: "Electrician" }), today).status,
    "eligible"
  );
  assert.equal(
    assessEligibility(itiJob, makeProfile({ qualificationLevel: "iti", stream: "" }), today).status,
    "check_conditions"
  );
  assert.equal(
    assessEligibility(itiJob, makeProfile({ qualificationLevel: "iti", stream: "Plumber" }), today).status,
    "almost_eligible"
  );

  // Ex-serviceman triggers check_conditions even when age/qual pass
  assert.equal(
    assessEligibility(makeJob(), makeProfile({ exServiceman: true }), today).status,
    "check_conditions"
  );

  // Combined OBC (3) + PwBD (10) -> check_conditions if exceeding single max (10) but within combined (13)
  const combinedAgeRes = assessEligibility(
    makeJob({ age: { min: 18, max: 28, as_on: "2027-01-01", born_from: null, born_to: null, relaxation: { OBC: 3, PwBD: 10 } } }),
    makeProfile({ dob: "1986-01-01", category: "OBC", pwbd: true }),
    today
  );
  assert.equal(combinedAgeRes.status, "check_conditions");
});
