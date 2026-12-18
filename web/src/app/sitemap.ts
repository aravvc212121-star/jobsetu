import type { MetadataRoute } from "next";
import { getAllJobs } from "@/lib/jobs.server";
import { getSiteUrl } from "@/lib/site";

export const dynamic = "force-static";

const BASE_URL = getSiteUrl();

export default function sitemap(): MetadataRoute.Sitemap {
  const staticRoutes = [
    "",
    "/jobs/",
    "/eligibility/",
    "/saved/",
    "/sources/",
    "/about/",
    "/disclaimer/",
    "/privacy/",
    "/contact/",
  ].map((route) => ({
    url: `${BASE_URL}${route}`,
    lastModified: new Date(),
  }));

  const jobRoutes = getAllJobs().map((job) => ({
    url: `${BASE_URL}/jobs/${job.slug}/`,
    lastModified: job.updated_at ? new Date(job.updated_at) : new Date(),
  }));

  return [...staticRoutes, ...jobRoutes];
}
