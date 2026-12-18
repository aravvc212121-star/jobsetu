from __future__ import annotations

import json
import os
import re
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scraper.pipeline.config import STATE_DIR

IST = timezone(timedelta(hours=5, minutes=30))


class QuotaExhaustedError(RuntimeError):
    """Raised when daily or immediate rate limits prevent a Groq request right now."""


@dataclass
class GroqRateConfig:
    max_rpm: int = 10
    max_rpd: int = 100
    max_tpm: int = 8000
    max_tpd: int = 200000
    max_wait_seconds: float = 90.0

    @classmethod
    def from_env(cls) -> "GroqRateConfig":
        return cls(
            max_rpm=int(os.environ.get("GROQ_MAX_RPM", "10")),
            max_rpd=int(os.environ.get("GROQ_MAX_RPD", "100")),
            max_tpm=int(os.environ.get("GROQ_MAX_TPM", "8000")),
            max_tpd=int(os.environ.get("GROQ_MAX_TPD", "200000")),
            max_wait_seconds=float(os.environ.get("GROQ_MAX_WAIT_SECONDS", "90")),
        )


def parse_retry_after_seconds(value: str | None) -> float | None:
    """Parse numeric Retry-After or Groq reset durations like '7.66s' or '2m10s'."""
    if not value:
        return None
    raw = value.strip().lower()
    if raw.isdigit():
        return float(raw)
    try:
        return float(raw)
    except ValueError:
        pass
    total = 0.0
    matched = False
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h)", raw):
        matched = True
        val = float(num)
        if unit == "ms":
            total += val / 1000.0
        elif unit == "s":
            total += val
        elif unit == "m":
            total += val * 60.0
        elif unit == "h":
            total += val * 3600.0
    return total if matched else None


class GroqRateLimiter:
    """Tracks RPM, RPD, TPM, and TPD budgets for Groq API calls and persists daily totals."""

    def __init__(
        self,
        config: GroqRateConfig | None = None,
        state_dir: Path = STATE_DIR,
        sleep_fn=time.sleep,
        monotonic_fn=time.monotonic,
    ) -> None:
        self.config = config or GroqRateConfig.from_env()
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.quota_path = self.state_dir / "groq_quota.json"
        self.sleep_fn = sleep_fn
        self.monotonic_fn = monotonic_fn
        self._minute_events: deque[tuple[float, int]] = deque()
        self.daily = self._load_daily()

    @staticmethod
    def _today_key() -> str:
        return datetime.now(IST).date().isoformat()

    def _load_daily(self) -> dict[str, Any]:
        today = self._today_key()
        default = {"date": today, "requests": 0, "tokens": 0}
        if not self.quota_path.exists():
            return default
        try:
            data = json.loads(self.quota_path.read_text(encoding="utf-8"))
            if data.get("date") != today:
                return default
            return {
                "date": today,
                "requests": int(data.get("requests", 0)),
                "tokens": int(data.get("tokens", 0)),
            }
        except Exception:
            return default

    def _save_daily(self) -> None:
        self.quota_path.write_text(
            json.dumps(self.daily, indent=2) + "\n",
            encoding="utf-8",
        )

    def _roll_day_if_needed(self) -> None:
        today = self._today_key()
        if self.daily.get("date") != today:
            self.daily = {"date": today, "requests": 0, "tokens": 0}

    def _prune_minute_window(self, now: float) -> None:
        while self._minute_events and (now - self._minute_events[0][0]) >= 60.0:
            self._minute_events.popleft()

    def _minute_usage(self, now: float) -> tuple[int, int]:
        self._prune_minute_window(now)
        reqs = len(self._minute_events)
        toks = sum(t for _ts, t in self._minute_events)
        return reqs, toks

    def acquire(self, estimated_tokens: int) -> None:
        """Reserve quota before a Groq call; sleep for short minute waits, raise on daily exhaustion."""
        self._roll_day_if_needed()

        if self.daily["requests"] + 1 > self.config.max_rpd:
            raise QuotaExhaustedError(
                f"Daily Groq request limit reached ({self.daily['requests']}/{self.config.max_rpd})."
            )
        if self.daily["tokens"] + estimated_tokens > self.config.max_tpd:
            raise QuotaExhaustedError(
                f"Daily Groq token limit reached ({self.daily['tokens']}/{self.config.max_tpd})."
            )

        if estimated_tokens > self.config.max_tpm:
            raise QuotaExhaustedError(
                f"Request estimated at {estimated_tokens} tokens exceeds TPM limit {self.config.max_tpm}."
            )

        waited_total = 0.0
        while True:
            now = self.monotonic_fn()
            reqs, toks = self._minute_usage(now)
            if (reqs + 1) <= self.config.max_rpm and (toks + estimated_tokens) <= self.config.max_tpm:
                self._minute_events.append((now, estimated_tokens))
                return

            if not self._minute_events:
                return

            oldest_ts = self._minute_events[0][0]
            wait_secs = max(0.5, 60.2 - (now - oldest_ts))
            if waited_total + wait_secs > self.config.max_wait_seconds:
                raise QuotaExhaustedError(
                    f"Minute rate-limit wait ({wait_secs:.1f}s) exceeds max wait budget."
                )
            self.sleep_fn(wait_secs)
            waited_total += wait_secs

    def record_actual_usage(self, prompt_tokens: int, completion_tokens: int, estimated_tokens: int) -> None:
        self._roll_day_if_needed()
        actual_total = max(1, int(prompt_tokens) + int(completion_tokens))
        self.daily["requests"] = int(self.daily.get("requests", 0)) + 1
        self.daily["tokens"] = int(self.daily.get("tokens", 0)) + actual_total

        # Adjust the latest minute window entry to reflect actual tokens rather than estimate
        if self._minute_events:
            last_ts, _est = self._minute_events.pop()
            self._minute_events.append((last_ts, actual_total))
        else:
            self._minute_events.append((self.monotonic_fn(), actual_total))

        self._save_daily()

    def handle_retry_after(self, retry_after_header: str | None, reset_header: str | None = None) -> float:
        wait = (
            parse_retry_after_seconds(retry_after_header)
            or parse_retry_after_seconds(reset_header)
            or 10.0
        )
        wait = max(1.0, wait)
        if wait > self.config.max_wait_seconds:
            raise QuotaExhaustedError(
                f"Groq Retry-After ({wait:.1f}s) exceeds wait budget; carrying notice to next run."
            )
        self.sleep_fn(wait)
        return wait
