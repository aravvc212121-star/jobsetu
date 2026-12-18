"use client";

import { useState } from "react";

export function ContactForm() {
  const [name, setName] = useState("");
  const [issueType, setIssueType] = useState("wrong-date");
  const [jobTitle, setJobTitle] = useState("");
  const [details, setDetails] = useState("");
  const [officialLink, setOfficialLink] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [formattedReport, setFormattedReport] = useState("");
  const [copied, setCopied] = useState(false);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const nextErrors: string[] = [];
    if (!details.trim() || details.trim().length < 10) {
      nextErrors.push(
        "Please describe what looks wrong or what needs updating (at least 10 characters)."
      );
    }
    if (
      officialLink.trim() &&
      !/^https?:\/\/.+/i.test(officialLink.trim())
    ) {
      nextErrors.push(
        "If you include a reference link, it must start with http:// or https://."
      );
    }

    if (nextErrors.length > 0) {
      setErrors(nextErrors);
      setFormattedReport("");
      return;
    }

    setErrors([]);
    const lines = [
      `Issue type: ${issueType}`,
      jobTitle.trim() ? `Job / Page: ${jobTitle.trim()}` : null,
      officialLink.trim() ? `Official source URL: ${officialLink.trim()}` : null,
      name.trim() ? `Reported by: ${name.trim()}` : null,
      `Details: ${details.trim()}`,
    ]
      .filter(Boolean)
      .join("\n");

    setFormattedReport(lines);
    setCopied(false);
  }

  async function handleCopy() {
    if (!formattedReport) return;
    try {
      await navigator.clipboard.writeText(formattedReport);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="jobsetu-card flex flex-col gap-4">
      {errors.length > 0 && (
        <div
          role="alert"
          className="rounded-[10px] bg-[var(--tag-red-bg)] text-[var(--tag-red-text)] p-3 text-[14px]"
        >
          <ul className="m-0 pl-5">
            {errors.map((err, i) => (
              <li key={i}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <label
          htmlFor="contact-issue-type"
          className="block text-[14px] font-semibold mb-1.5"
        >
          What would you like to report?
        </label>
        <select
          id="contact-issue-type"
          value={issueType}
          onChange={(e) => setIssueType(e.target.value)}
          className="jobsetu-input"
        >
          <option value="wrong-date">Wrong last date / date extended</option>
          <option value="wrong-eligibility">
            Incorrect qualification, age or fee detail
          </option>
          <option value="broken-link">Broken official link or PDF</option>
          <option value="missing-source">Suggest an official source</option>
          <option value="other">Other feedback</option>
        </select>
      </div>

      <div>
        <label
          htmlFor="contact-job"
          className="block text-[14px] font-semibold mb-1.5"
        >
          Job title or page (optional)
        </label>
        <input
          id="contact-job"
          type="text"
          value={jobTitle}
          onChange={(e) => setJobTitle(e.target.value)}
          placeholder="e.g. Clerk (Customer Service Associate)"
          className="jobsetu-input"
        />
      </div>

      <div>
        <label
          htmlFor="contact-url"
          className="block text-[14px] font-semibold mb-1.5"
        >
          Official notification or corrigendum link (optional)
        </label>
        <input
          id="contact-url"
          type="url"
          value={officialLink}
          onChange={(e) => setOfficialLink(e.target.value)}
          placeholder="https://..."
          className="jobsetu-input"
        />
      </div>

      <div>
        <label
          htmlFor="contact-details"
          className="block text-[14px] font-semibold mb-1.5"
        >
          Details *
        </label>
        <textarea
          id="contact-details"
          rows={4}
          value={details}
          onChange={(e) => setDetails(e.target.value)}
          placeholder="Tell us what needs to be corrected..."
          className="w-full rounded-[10px] border border-[var(--color-input-border)] bg-white p-3 text-[15px] text-[var(--color-text)]"
        />
      </div>

      <div>
        <label
          htmlFor="contact-name"
          className="block text-[14px] font-semibold mb-1.5"
        >
          Your name (optional)
        </label>
        <input
          id="contact-name"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="jobsetu-input"
        />
      </div>

      <button type="submit" className="jobsetu-btn jobsetu-btn-navy w-full min-[760px]:w-auto self-start">
        Prepare error report
      </button>

      {formattedReport && (
        <div className="rounded-[10px] bg-[var(--tag-green-bg)] text-[var(--tag-green-text)] p-4">
          <p className="font-semibold m-0 mb-2">
            Report ready! Because JobSetu is a static site with no backend,
            copy this summary to send via your contact email or repository issue:
          </p>
          <pre className="bg-white/90 text-[var(--color-text)] p-3 rounded-[8px] text-[13px] overflow-x-auto whitespace-pre-wrap m-0 mb-3">
            {formattedReport}
          </pre>
          <button
            type="button"
            onClick={handleCopy}
            className="jobsetu-btn-sm jobsetu-btn-navy"
          >
            {copied ? "Copied to clipboard ✓" : "Copy report text"}
          </button>
        </div>
      )}
    </form>
  );
}
