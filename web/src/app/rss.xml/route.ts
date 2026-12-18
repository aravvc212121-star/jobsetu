import { getAllJobs } from "@/lib/jobs.server";
import { getSiteUrl } from "@/lib/site";

export const dynamic = "force-static";

const BASE_URL = getSiteUrl();

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

export async function GET() {
  const jobs = getAllJobs();

  const itemsXml = jobs
    .map((job) => {
      const link = `${BASE_URL}/jobs/${job.slug}/`;
      const pubDate = job.published_at
        ? new Date(job.published_at).toUTCString()
        : new Date().toUTCString();
      const title = job.is_sample ? `[Sample] ${job.title}` : job.title;
      const desc = `${job.organization}. ${job.qualification_text ?? ""} ${
        job.dates.last_date ? `Last date: ${job.dates.last_date}.` : ""
      }`.trim();

      return `    <item>
      <title>${escapeXml(title)}</title>
      <link>${escapeXml(link)}</link>
      <guid>${escapeXml(link)}</guid>
      <pubDate>${escapeXml(pubDate)}</pubDate>
      <description>${escapeXml(desc)}</description>
    </item>`;
    })
    .join("\n");

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>JobSetu — Government Jobs</title>
    <link>${escapeXml(BASE_URL)}</link>
    <description>Indian government job openings from tracked official sources.</description>
${itemsXml}
  </channel>
</rss>
`;

  return new Response(xml, {
    headers: {
      "Content-Type": "application/rss+xml; charset=utf-8",
    },
  });
}
