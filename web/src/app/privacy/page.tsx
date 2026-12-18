import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy",
  description:
    "JobSetu collects no user accounts and keeps your Eligibility Checker profile, saved jobs and applied jobs privately on your own device.",
};

export default function PrivacyPage() {
  return (
    <div className="jobsetu-container pt-[36px] max-w-[820px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 mb-4">
        Privacy
      </h1>
      <div className="jobsetu-card flex flex-col gap-4 text-[15px]">
        <p className="m-0">
          <strong>No accounts or tracking profiles:</strong> JobSetu has no user
          accounts, login forms, or server-side user database.
        </p>
        <p className="m-0">
          <strong>Your details stay on your device:</strong> Information you
          enter in the Eligibility Checker (qualification, date of birth,
          category, domicile state, GATE paper) as well as your Saved and Applied
          job lists are processed in your browser and stored only in your
          browser&apos;s localStorage. They are never uploaded or sent to any server.
        </p>
        <p className="m-0">
          <strong>External official links:</strong> When you click an official
          apply link or notification PDF, you leave JobSetu and visit the
          recruiter&apos;s official website, which is governed by that organization&apos;s
          own privacy policy.
        </p>
      </div>
    </div>
  );
}
