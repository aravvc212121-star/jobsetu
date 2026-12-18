export function SampleBanner({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <div
      role="note"
      className="bg-[var(--tag-amber-bg)] text-[var(--tag-amber-text)] border-b border-[#f0d8a8] py-2.5 text-[13px] font-medium"
    >
      <div className="jobsetu-container flex flex-wrap items-center justify-between gap-2">
        <span>
          <strong>Sample preview:</strong> The jobs currently shown are clearly
          labelled sample examples for layout review. Real official recruitments
          will be added after verification.
        </span>
      </div>
    </div>
  );
}
