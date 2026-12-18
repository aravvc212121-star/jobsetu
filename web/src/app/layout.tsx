import type { Metadata, Viewport } from "next";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "./globals.css";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { SampleBanner } from "@/components/SampleBanner";
import { getAllJobs, hasAnySampleJobs } from "@/lib/jobs.server";
import { getSiteUrl } from "@/lib/site";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
};

export const metadata: Metadata = {
  metadataBase: new URL(getSiteUrl()),
  alternates: {
    canonical: "./",
  },
  title: {
    default: "JobSetu — Government jobs, sorted by your degree",
    template: "%s | JobSetu",
  },
  description:
    "Government jobs from tracked official sources, sorted by qualification and field, with plain-language eligibility details and links to official portals.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const jobs = getAllJobs();
  const hasSample = hasAnySampleJobs(jobs);

  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col">
        <SampleBanner show={hasSample} />
        <Navbar />
        <main className="flex-1">{children}</main>
        <Footer hasSampleData={hasSample} />
      </body>
    </html>
  );
}
