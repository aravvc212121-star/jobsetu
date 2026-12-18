import type { Metadata } from "next";
import { SavedClient } from "@/components/SavedClient";
import { getAllJobSummaries } from "@/lib/jobs.server";

export const metadata: Metadata = {
  title: "Saved jobs",
  description:
    "View your saved and applied government jobs stored privately on your device.",
};

export default function SavedPage() {
  const jobs = getAllJobSummaries();
  return <SavedClient jobs={jobs} />;
}
