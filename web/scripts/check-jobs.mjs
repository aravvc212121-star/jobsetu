import fs from "node:fs";
import path from "node:path";

const allowSample =
  process.argv.includes("--allow-sample") ||
  process.env.ALLOW_SAMPLE_JOBS === "true";

const jobsDir = path.resolve(process.cwd(), "..", "data", "jobs");

if (!fs.existsSync(jobsDir)) {
  console.error(`Error: data/jobs directory not found at ${jobsDir}`);
  process.exit(1);
}

const files = fs
  .readdirSync(jobsDir)
  .filter((name) => name.endsWith(".json"));

if (files.length === 0) {
  console.error("Error: No job JSON files found in data/jobs/.");
  process.exit(1);
}

const sampleFiles = [];
const seenSlugs = new Set();

for (const file of files) {
  const fullPath = path.join(jobsDir, file);
  let parsed;
  try {
    parsed = JSON.parse(fs.readFileSync(fullPath, "utf8"));
  } catch (err) {
    console.error(`Error: Invalid JSON in ${file}: ${err.message}`);
    process.exit(1);
  }

  if (!parsed.slug || typeof parsed.slug !== "string") {
    console.error(`Error: Missing slug in ${file}`);
    process.exit(1);
  }

  if (seenSlugs.has(parsed.slug)) {
    console.error(`Error: Duplicate slug "${parsed.slug}" in ${file}`);
    process.exit(1);
  }
  seenSlugs.add(parsed.slug);

  if (parsed.is_sample === true) {
    sampleFiles.push(file);
  }
}

if (sampleFiles.length > 0 && !allowSample) {
  console.error(
    `\nProduction build blocked: found ${sampleFiles.length} sample job(s) with "is_sample": true in data/jobs/:\n` +
      sampleFiles.map((f) => `  - ${f}`).join("\n") +
      `\n\nRemove sample jobs and publish approved jobs before running a production build.` +
      `\nTo preview locally with sample data, run: npm run build:preview\n`
  );
  process.exit(1);
}

console.log(
  `Verified ${files.length} job file(s) in data/jobs/${
    sampleFiles.length > 0 ? ` (${sampleFiles.length} sample)` : ""
  }.`
);
