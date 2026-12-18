import type {
  EligibilityAssessment,
  JobSummary,
  QualificationLevel,
  UserProfile,
} from "@/types/job";
import { formatDisplayDate, parseIsoDateToUtcMs } from "@/lib/dates";

const LEVEL_COVERAGE: Record<QualificationLevel, QualificationLevel[]> = {
  "10th": ["10th"],
  "12th": ["12th", "10th"],
  iti: ["iti", "10th"],
  diploma: ["diploma", "10th"],
  graduate: ["graduate", "12th", "10th"],
  postgraduate: ["postgraduate", "graduate", "12th", "10th"],
};

const LEVEL_LABELS: Record<QualificationLevel, string> = {
  "10th": "10th Pass",
  "12th": "12th Pass",
  iti: "ITI",
  diploma: "Diploma",
  graduate: "Graduate",
  postgraduate: "Post Graduate",
};

export function calculateCompletedYears(dobIso: string, onDateIso: string): number | null {
  const dobMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dobIso.trim());
  const refMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(onDateIso.trim());
  if (!dobMatch || !refMatch) return null;

  if (parseIsoDateToUtcMs(dobIso) === null || parseIsoDateToUtcMs(onDateIso) === null) {
    return null;
  }

  const dobYear = Number(dobMatch[1]);
  const dobMonth = Number(dobMatch[2]);
  const dobDay = Number(dobMatch[3]);
  const refYear = Number(refMatch[1]);
  const refMonth = Number(refMatch[2]);
  const refDay = Number(refMatch[3]);

  let age = refYear - dobYear;
  if (refMonth < dobMonth || (refMonth === dobMonth && refDay < dobDay)) {
    age -= 1;
  }
  return age;
}

function shiftIsoYears(isoDate: string, deltaYears: number): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim());
  if (!match) return isoDate;
  const year = Number(match[1]) + deltaYears;
  const month = Number(match[2]);
  const day = Number(match[3]);
  const clampedDay = month === 2 && day === 29 && !(year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0))
    ? 28
    : day;
  return `${String(year).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(clampedDay).padStart(2, "0")}`;
}

function getJobRelaxation(job: JobSummary, profile: UserProfile): {
  categoryYears: number;
  pwbdYears: number;
  exYears: number;
  maxSingleYears: number;
  combinedYears: number;
} {
  const rel = job.age.relaxation || {};
  const categoryYears = profile.category !== "General" ? (rel[profile.category] ?? 0) : 0;
  const pwbdYears = profile.pwbd ? (rel["PwBD"] ?? 0) : 0;
  const exYears = profile.exServiceman ? (rel["Ex-Serviceman"] ?? 0) : 0;
  const maxSingleYears = Math.max(categoryYears, pwbdYears, exYears);
  const combinedYears = categoryYears + pwbdYears + exYears;
  return { categoryYears, pwbdYears, exYears, maxSingleYears, combinedYears };
}

export function assessEligibility(
  job: JobSummary,
  profile: UserProfile,
  todayIst: string
): EligibilityAssessment {
  const reasons: string[] = [];
  const failReasons: string[] = [];
  const condReasons: string[] = [];
  let qualMissingCount = 0;
  let nonQualFailed = false;
  let missingQualLabel = "";

  // 1. Qualification check
  const userCovers = LEVEL_COVERAGE[profile.qualificationLevel] ?? [];
  const requiredDegrees = job.qualification.degrees ?? [];
  const requiredStreams = job.qualification.streams ?? [];

  if (requiredDegrees.length > 0) {
    const userHasDegree = requiredDegrees.some((deg) =>
      profile.degrees.some((u) => u.toLowerCase() === deg.toLowerCase())
    );
    if (!userHasDegree) {
      qualMissingCount += 1;
      missingQualLabel = `${requiredDegrees.join(" or ")} degree`;
      failReasons.push(`Missing: ${missingQualLabel}`);
    } else if (requiredStreams.length > 0) {
      const streamInput = profile.stream.trim().toLowerCase();
      if (!streamInput) {
        condReasons.push(`Requires stream: ${requiredStreams.join(", ")}`);
      } else {
        const matchedStream = requiredStreams.some((s) =>
          streamInput.includes(s.toLowerCase())
        );
        if (!matchedStream) {
          qualMissingCount += 1;
          missingQualLabel = `stream in ${requiredStreams.join(" / ")}`;
          failReasons.push(`Missing: ${missingQualLabel}`);
        } else {
          reasons.push(`${requiredDegrees.join("/")} (${profile.stream.trim()}) matches`);
        }
      }
    } else {
      reasons.push(`${requiredDegrees.join("/")} degree matches`);
    }
  } else if (job.qualification.min_level) {
    if (!userCovers.includes(job.qualification.min_level)) {
      qualMissingCount += 1;
      missingQualLabel = `${LEVEL_LABELS[job.qualification.min_level]} qualification`;
      failReasons.push(`Missing: ${missingQualLabel}`);
    } else if (requiredStreams.length > 0) {
      const streamInput = profile.stream.trim().toLowerCase();
      if (!streamInput) {
        reasons.push(`${LEVEL_LABELS[job.qualification.min_level]} met`);
        condReasons.push(`Requires trade/stream: ${requiredStreams.join(", ")}`);
      } else {
        const matchedStream = requiredStreams.some((s) =>
          streamInput.includes(s.toLowerCase())
        );
        if (!matchedStream) {
          qualMissingCount += 1;
          missingQualLabel = `trade/stream in ${requiredStreams.join(" / ")}`;
          failReasons.push(`Missing: ${missingQualLabel}`);
        } else {
          reasons.push(
            `${LEVEL_LABELS[job.qualification.min_level]} (${profile.stream.trim()}) met`
          );
        }
      }
    } else {
      reasons.push(
        job.qualification.min_level === "graduate"
          ? "any graduate"
          : `${LEVEL_LABELS[job.qualification.min_level]} met`
      );
    }
  } else {
    condReasons.push("education rules not fully specified — check notification");
  }

  // 2. Domicile / state check
  if (job.states.includes("ALL")) {
    reasons.push("open to all states");
  } else if (!profile.domicileState) {
    condReasons.push(`state specific (${job.states.join(", ")})`);
  } else if (
    job.states.some((s) => s.toLowerCase() === profile.domicileState.toLowerCase())
  ) {
    reasons.push(`${profile.domicileState} vacancies open`);
  } else {
    nonQualFailed = true;
    failReasons.push(`restricted to ${job.states.join(", ")}`);
  }

  // 3. Age check
  const relax = getJobRelaxation(job, profile);
  if (job.age.born_from || job.age.born_to) {
    const effectiveBornFrom =
      job.age.born_from && relax.maxSingleYears > 0
        ? shiftIsoYears(job.age.born_from, -relax.maxSingleYears)
        : job.age.born_from;
    const afterFrom = !effectiveBornFrom || profile.dob >= effectiveBornFrom;
    const beforeTo = !job.age.born_to || profile.dob <= job.age.born_to;

    if (afterFrom && beforeTo) {
      reasons.push(
        relax.maxSingleYears > 0
          ? `DOB within window with ${relax.maxSingleYears} yr relaxation`
          : "DOB within window"
      );
    } else {
      nonQualFailed = true;
      if (effectiveBornFrom && job.age.born_to) {
        failReasons.push(
          `DOB must be between ${formatDisplayDate(effectiveBornFrom)} and ${formatDisplayDate(job.age.born_to)}`
        );
      } else if (effectiveBornFrom) {
        failReasons.push(
          `DOB must be on or after ${formatDisplayDate(effectiveBornFrom)}`
        );
      } else if (job.age.born_to) {
        failReasons.push(
          `DOB must be on or before ${formatDisplayDate(job.age.born_to)}`
        );
      }
    }
  } else if (job.age.min !== null || job.age.max !== null) {
    const refDate = job.age.as_on ?? job.dates.last_date ?? todayIst;
    const ageYears = calculateCompletedYears(profile.dob, refDate);
    if (ageYears === null) {
      nonQualFailed = true;
      failReasons.push("invalid date of birth");
    } else {
      const minOk = job.age.min === null || ageYears >= job.age.min;
      const baseMax = job.age.max;
      if (!minOk) {
        nonQualFailed = true;
        failReasons.push(`age ${ageYears} is below minimum ${job.age.min}`);
      } else if (baseMax !== null) {
        const singleLimit = baseMax + relax.maxSingleYears;
        const combinedLimit = baseMax + relax.combinedYears;
        if (ageYears <= singleLimit) {
          reasons.push(
            relax.maxSingleYears > 0 && ageYears > baseMax
              ? `age ${ageYears} fits with +${relax.maxSingleYears} yr relaxation (limit ${singleLimit})`
              : `age ${ageYears} is within ${job.age.min ?? 18}–${baseMax}`
          );
        } else if (relax.combinedYears > relax.maxSingleYears && ageYears <= combinedLimit) {
          condReasons.push(
            `age ${ageYears} may qualify if category and PwBD/Ex-Serviceman relaxations combine`
          );
        } else {
          nonQualFailed = true;
          failReasons.push(
            relax.maxSingleYears > 0
              ? `age ${ageYears} exceeds relaxed limit ${singleLimit}`
              : `age ${ageYears} exceeds upper limit ${baseMax}`
          );
        }
      } else {
        reasons.push(`age ${ageYears} meets minimum ${job.age.min}`);
      }
      if (!job.age.as_on) {
        condReasons.push("age cut-off date not stated in summary");
      }
    }
  } else {
    condReasons.push("age limit missing — check notification");
  }

  // 4. GATE requirement (Section 13)
  if (job.gate?.required) {
    const paper = profile.gatePaper.trim().toUpperCase();
    const yearNum = Number(profile.gateYear.trim());
    if (!paper || !profile.gateYear.trim()) {
      condReasons.push(
        `requires GATE (${job.gate.papers.join("/")} ${job.gate.years.join("/")})`
      );
    } else {
      const paperOk = job.gate.papers.some((p) => p.toUpperCase() === paper);
      const yearOk = job.gate.years.includes(yearNum);
      if (!paperOk || !yearOk) {
        qualMissingCount += 1;
        const gateMissing = `GATE score in ${job.gate.papers.join("/")} (${job.gate.years.join("/")})`;
        missingQualLabel = missingQualLabel
          ? `${missingQualLabel} and ${gateMissing}`
          : gateMissing;
        failReasons.push(`Missing: ${gateMissing}`);
      } else {
        reasons.push(`GATE ${paper} ${yearNum} accepted`);
      }
    }
  }

  // 5. Extra rules & Ex-Serviceman notice
  if (job.qualification.extra.length > 0) {
    condReasons.push(job.qualification.extra[0]);
  }
  if (profile.exServiceman) {
    condReasons.push("verify ex-serviceman service/relaxation terms");
  }

  // Final classification (Section 8)
  if (nonQualFailed || qualMissingCount >= 2) {
    return {
      status: "not_eligible",
      reasons: [...failReasons, ...reasons],
    };
  }

  if (qualMissingCount === 1) {
    return {
      status: "almost_eligible",
      reasons: [
        `Missing: ${missingQualLabel}`,
        ...reasons.filter((r) => r.includes("age") || r.includes("open") || r.includes("DOB")),
      ],
      missingNote: missingQualLabel,
    };
  }

  if (condReasons.length > 0) {
    return {
      status: "check_conditions",
      reasons: [...reasons, ...condReasons],
    };
  }

  return {
    status: "eligible",
    reasons,
  };
}
