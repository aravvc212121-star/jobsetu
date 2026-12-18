import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Disclaimer",
  description:
    "Important disclaimer: JobSetu is not an official government website. Always confirm dates, fees and eligibility on the official notification.",
};

export default function DisclaimerPage() {
  return (
    <div className="jobsetu-container pt-[36px] max-w-[820px]">
      <h1 className="text-[28px] min-[760px]:text-[32px] font-bold m-0 mb-4">
        Disclaimer
      </h1>
      <div className="jobsetu-card flex flex-col gap-4 text-[15px]">
        <p className="m-0">
          <strong>Not an official government website:</strong> JobSetu is not
          affiliated with, endorsed by, or connected to any central or state
          government department, commission, board, bank, or public sector
          undertaking.
        </p>
        <p className="m-0">
          <strong>Verify before applying:</strong> While every notification is
          checked against its official document before publishing, official
          recruiters may issue corrigenda, date extensions, or revised rules at
          any time. Always read the full official notification PDF and apply
          only through the official recruitment portal.
        </p>
        <p className="m-0">
          <strong>No applications or payments:</strong> JobSetu never accepts
          application forms, personal documents, or fees.
        </p>
      </div>
    </div>
  );
}
