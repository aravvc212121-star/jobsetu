"use client";

import { useEffect, useState } from "react";
import { getTodayIst } from "@/lib/dates";

export function useTodayIst(): string | null {
  const [todayIst, setTodayIst] = useState<string | null>(null);

  useEffect(() => {
    setTodayIst(getTodayIst());
  }, []);

  return todayIst;
}
