import fs from "node:fs";
import path from "node:path";
import type { JobRecord, JobSummary, SourcesCatalog } from "@/types/job";
import { toJobSummary } from "@/lib/format";

const DATA_ROOT = path.resolve(process.cwd(), "..", "data");
const JOBS_DIR = path.join(DATA_ROOT, "jobs");
const SOURCES_STATUS_PATH = path.join(DATA_ROOT, "sources-status.json");

export function getAllJobs(): JobRecord[] {
  if (!fs.existsSync(JOBS_DIR)) return [];
  const files = fs
    .readdirSync(JOBS_DIR)
    .filter((file) => file.endsWith(".json"))
    .sort();

  const jobs: JobRecord[] = [];
  for (const file of files) {
    const raw = fs.readFileSync(path.join(JOBS_DIR, file), "utf8");
    const parsed = JSON.parse(raw) as JobRecord;
    jobs.push(parsed);
  }

  return jobs.sort((a, b) => {
    const aPub = a.published_at ?? a.dates.notification ?? "";
    const bPub = b.published_at ?? b.dates.notification ?? "";
    return bPub.localeCompare(aPub);
  });
}

export function getAllJobSummaries(): JobSummary[] {
  return getAllJobs().map(toJobSummary);
}

export function getJobBySlug(slug: string): JobRecord | null {
  return getAllJobs().find((job) => job.slug === slug) ?? null;
}

export function hasAnySampleJobs(jobs: Array<{ is_sample: boolean }>): boolean {
  return jobs.some((job) => job.is_sample);
}

export function getSourcesCatalog(): SourcesCatalog {
  if (!fs.existsSync(SOURCES_STATUS_PATH)) {
    return {
      last_updated: null,
      coverage_note: "Sources list will appear once configured.",
      groups: [],
    };
  }
  const raw = fs.readFileSync(SOURCES_STATUS_PATH, "utf8");
  return JSON.parse(raw) as SourcesCatalog;
}
