import type { Metadata } from "next";
import { AllJobsClient } from "@/components/AllJobsClient";
import { getAllJobSummaries } from "@/lib/jobs.server";

export const metadata: Metadata = {
  title: "All government jobs",
  description:
    "Filter Indian government job notifications by qualification, degree, field, PSU category, job type, state and age.",
};

export default function AllJobsPage() {
  const jobs = getAllJobSummaries();
  return <AllJobsClient jobs={jobs} />;
}
