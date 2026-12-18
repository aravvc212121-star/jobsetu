import type { Metadata } from "next";
import { EligibilityClient } from "@/components/EligibilityClient";
import { getAllJobSummaries } from "@/lib/jobs.server";

export const metadata: Metadata = {
  title: "Eligibility Checker",
  description:
    "Check which government jobs you qualify for using your education, date of birth, category and domicile state — computed privately in your browser.",
};

export default function EligibilityPage() {
  const jobs = getAllJobSummaries();
  return <EligibilityClient jobs={jobs} />;
}
