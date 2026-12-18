"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  INDIAN_STATES_AND_UTS,
  QUALIFICATION_LEVELS,
} from "@/lib/constants";

export function HomeSearchBox() {
  const router = useRouter();
  const [keyword, setKeyword] = useState("");
  const [qualification, setQualification] = useState("");
  const [state, setState] = useState("");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const params = new URLSearchParams();
    if (keyword.trim()) params.set("q", keyword.trim());
    if (qualification) params.set("qual", qualification);
    if (state) params.set("state", state);
    const qs = params.toString();
    router.push(qs ? `/jobs/?${qs}` : "/jobs/");
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="bg-[var(--color-page)] border border-[var(--color-border)] rounded-[14px] p-4 mt-7 grid grid-cols-1 gap-3 min-[760px]:grid-cols-[1.2fr_1fr_1fr_auto] min-[760px]:items-end"
    >
      <div>
        <label
          htmlFor="home-keyword"
          className="block text-[13px] font-medium text-[var(--color-muted)] mb-1.5"
        >
          Keyword
        </label>
        <input
          id="home-keyword"
          type="text"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          placeholder="Post, exam, or organization"
          className="jobsetu-input"
        />
      </div>

      <div>
        <label
          htmlFor="home-qual"
          className="block text-[13px] font-medium text-[var(--color-muted)] mb-1.5"
        >
          Qualification
        </label>
        <select
          id="home-qual"
          value={qualification}
          onChange={(e) => setQualification(e.target.value)}
          className="jobsetu-input"
        >
          <option value="">Any qualification</option>
          {QUALIFICATION_LEVELS.map((level) => (
            <option key={level.value} value={level.value}>
              {level.label}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label
          htmlFor="home-state"
          className="block text-[13px] font-medium text-[var(--color-muted)] mb-1.5"
        >
          State
        </label>
        <select
          id="home-state"
          value={state}
          onChange={(e) => setState(e.target.value)}
          className="jobsetu-input"
        >
          <option value="">All India</option>
          {INDIAN_STATES_AND_UTS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      <button type="submit" className="jobsetu-btn jobsetu-btn-green w-full min-[760px]:w-auto">
        Search jobs
      </button>
    </form>
  );
}
