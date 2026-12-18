"use client";

import type { UserProfile } from "@/types/job";

const SAVED_KEY = "jobsetu_saved_ids_v1";
const APPLIED_KEY = "jobsetu_applied_ids_v1";
const PROFILE_KEY = "jobsetu_eligibility_profile_v1";

export interface StorageReadResult<T> {
  value: T;
  available: boolean;
}

function readJson<T>(key: string, fallback: T): StorageReadResult<T> {
  if (typeof window === "undefined") {
    return { value: fallback, available: true };
  }
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return { value: fallback, available: true };
    return { value: JSON.parse(raw) as T, available: true };
  } catch {
    return { value: fallback, available: false };
  }
}

function writeJson<T>(key: string, value: T): boolean {
  if (typeof window === "undefined") return false;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

export function getSavedJobIds(): StorageReadResult<string[]> {
  const res = readJson<unknown>(SAVED_KEY, []);
  return {
    available: res.available,
    value: Array.isArray(res.value)
      ? res.value.filter((x): x is string => typeof x === "string")
      : [],
  };
}

export function getAppliedJobIds(): StorageReadResult<string[]> {
  const res = readJson<unknown>(APPLIED_KEY, []);
  return {
    available: res.available,
    value: Array.isArray(res.value)
      ? res.value.filter((x): x is string => typeof x === "string")
      : [],
  };
}

export function toggleSavedJobId(jobId: string): StorageReadResult<string[]> {
  const current = getSavedJobIds();
  const next = current.value.includes(jobId)
    ? current.value.filter((id) => id !== jobId)
    : [...current.value, jobId];
  const ok = writeJson(SAVED_KEY, next);
  return { value: next, available: current.available && ok };
}

export function toggleAppliedJobId(jobId: string): StorageReadResult<string[]> {
  const current = getAppliedJobIds();
  const next = current.value.includes(jobId)
    ? current.value.filter((id) => id !== jobId)
    : [...current.value, jobId];
  const ok = writeJson(APPLIED_KEY, next);
  return { value: next, available: current.available && ok };
}

export function removeSavedJobId(jobId: string): StorageReadResult<string[]> {
  const current = getSavedJobIds();
  const next = current.value.filter((id) => id !== jobId);
  const ok = writeJson(SAVED_KEY, next);
  return { value: next, available: current.available && ok };
}

export function getStoredProfile(): StorageReadResult<Partial<UserProfile> | null> {
  return readJson<Partial<UserProfile> | null>(PROFILE_KEY, null);
}

export function saveStoredProfile(profile: UserProfile): boolean {
  return writeJson(PROFILE_KEY, profile);
}
