import type { Metadata } from "next";
import { ContactForm } from "@/components/ContactForm";

export const metadata: Metadata = {
  title: "Contact or report an error",
  description:
    "Report an incorrect date, eligibility rule, broken official link, or suggest a new official recruitment source for JobSetu.",
};

export default function ContactPage() {
  return (
    <div className="jobsetu-container pt-[36px] max-w-[820px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 mb-2">
        Contact or report an error
      </h1>
      <p className="text-[15px] text-[var(--color-muted)] mt-0 mb-6">
        Found a changed date, wrong fee, broken official link, or a missing
        official portal? Prepare an error report below.
      </p>
      <ContactForm />
    </div>
  );
}
