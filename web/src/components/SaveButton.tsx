"use client";

import { useEffect, useState } from "react";
import { getSavedJobIds, toggleSavedJobId } from "@/lib/storage";

export function SaveButton({
  jobId,
  variant = "compact",
  labelUnsaved = "Save",
  labelSaved = "Saved",
  className = "",
}: {
  jobId: string;
  variant?: "compact" | "full";
  labelUnsaved?: string;
  labelSaved?: string;
  className?: string;
}) {
  const [saved, setSaved] = useState(false);
  const [storageBlocked, setStorageBlocked] = useState(false);

  useEffect(() => {
    const res = getSavedJobIds();
    setSaved(res.value.includes(jobId));
    setStorageBlocked(!res.available);
  }, [jobId]);

  function handleClick() {
    const res = toggleSavedJobId(jobId);
    setSaved(res.value.includes(jobId));
    setStorageBlocked(!res.available);
  }

  const sizeClass = variant === "full" ? "jobsetu-btn w-full" : "jobsetu-btn-sm touch-target-44";

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-pressed={saved}
      title={
        storageBlocked
          ? "Browser storage is blocked in this mode"
          : saved
          ? "Remove from saved jobs"
          : "Save job on this device"
      }
      className={`${sizeClass} ${
        saved
          ? "jobsetu-btn-navy"
          : "jobsetu-btn-outline"
      } ${className}`}
    >
      {saved ? labelSaved : labelUnsaved}
    </button>
  );
}
