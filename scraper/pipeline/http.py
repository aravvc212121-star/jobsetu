from __future__ import annotations

import hashlib
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

from scraper.pipeline.config import get_user_agent


class BlockedError(RuntimeError):
    """Raised when a target blocks access via CAPTCHA, login wall, or robots.txt."""


_CAPTCHA_OR_LOGIN_MARKERS = (
    "g-recaptcha",
    "h-captcha",
    "cf-turnstile",
    "verify you are human",
    "please enable cookies",
    "captcha",
)


class PoliteHttpClient:
    """HTTP client that obeys robots.txt, waits >= 3s per host, retries 3 times, and sends contact User-Agent."""

    def __init__(
        self,
        min_delay_seconds: float = 3.0,
        timeout_seconds: tuple[float, float] = (10.0, 30.0),
        max_retries: int = 3,
        user_agent: str | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.min_delay_seconds = max(3.0, float(min_delay_seconds))
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.user_agent = user_agent or get_user_agent()
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": self.user_agent})
        self._last_request_by_host: dict[str, float] = {}
        self._robots_cache: dict[str, RobotFileParser | None] = {}

    def _wait_for_host(self, host: str) -> None:
        last_ts = self._last_request_by_host.get(host)
        if last_ts is not None:
            elapsed = time.monotonic() - last_ts
            remaining = self.min_delay_seconds - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_by_host[host] = time.monotonic()

    def _get_robot_parser(self, url: str) -> RobotFileParser | None:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in self._robots_cache:
            return self._robots_cache[origin]

        robots_url = f"{origin}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        try:
            self._wait_for_host(parsed.netloc.lower())
            resp = self.session.get(robots_url, timeout=self.timeout_seconds)
            # Only treat plain text robots.txt responses as directives; 404/HTML means allow-all per RFC 9309.
            content_type = resp.headers.get("Content-Type", "").lower()
            if resp.status_code == 200 and "html" not in content_type:
                rp.parse(resp.text.splitlines())
                self._robots_cache[origin] = rp
                return rp
        except requests.RequestException:
            pass

        self._robots_cache[origin] = None
        return None

    def can_fetch(self, url: str) -> bool:
        rp = self._get_robot_parser(url)
        if rp is None:
            return True
        return rp.can_fetch(self.user_agent, url)

    def fetch(self, url: str, check_robots: bool = True) -> requests.Response:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"Unsafe URL scheme for {url}")
        if check_robots and not self.can_fetch(url):
            raise BlockedError(f"Disallowed by robots.txt: {url}")

        host = parsed.netloc.lower()
        last_exc: Exception | None = None

        for attempt in range(self.max_retries):
            if attempt > 0:
                backoff = 2 ** attempt
                time.sleep(backoff)

            self._wait_for_host(host)
            try:
                resp = self.session.get(
                    url,
                    timeout=self.timeout_seconds,
                    allow_redirects=True,
                )
            except requests.RequestException as exc:
                last_exc = exc
                continue

            if resp.status_code in (401, 403):
                body_lower = resp.text[:4000].lower()
                if any(marker in body_lower for marker in _CAPTCHA_OR_LOGIN_MARKERS):
                    raise BlockedError(f"Blocked by login/CAPTCHA ({resp.status_code}) at {url}")
                if attempt == self.max_retries - 1:
                    raise BlockedError(f"Access denied ({resp.status_code}) at {url}")
                continue

            if resp.status_code == 429 or resp.status_code >= 500:
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    time.sleep(min(int(retry_after), 60))
                last_exc = requests.HTTPError(f"HTTP {resp.status_code} for {url}", response=resp)
                continue

            resp.raise_for_status()

            content_type = resp.headers.get("Content-Type", "").lower()
            if "text/html" in content_type:
                snippet = resp.text[:6000].lower()
                if "<title>attention required! | cloudflare" in snippet or (
                    "captcha" in snippet and "recaptcha" in snippet
                ):
                    raise BlockedError(f"CAPTCHA gate detected at {url}")

            return resp

        if last_exc:
            raise last_exc
        raise RuntimeError(f"Failed to fetch {url}")

    def fetch_text(self, url: str) -> str:
        resp = self.fetch(url)
        return resp.text

    def post_json(
        self,
        url: str,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
        check_robots: bool = True,
    ) -> dict:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"Unsafe URL scheme for {url}")
        if check_robots and not self.can_fetch(url):
            raise BlockedError(f"Disallowed by robots.txt: {url}")

        host = parsed.netloc.lower()
        req_headers = {"Content-Type": "application/json; charset=utf-8"}
        if headers:
            req_headers.update(headers)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            if attempt > 0:
                time.sleep(2 ** attempt)
            self._wait_for_host(host)
            try:
                resp = self.session.post(
                    url,
                    json=payload if payload is not None else {},
                    headers=req_headers,
                    timeout=self.timeout_seconds,
                    allow_redirects=True,
                )
            except requests.RequestException as exc:
                last_exc = exc
                continue
            if resp.status_code in (401, 403):
                if attempt == self.max_retries - 1:
                    raise BlockedError(f"Access denied ({resp.status_code}) at {url}")
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                last_exc = requests.HTTPError(f"HTTP {resp.status_code} for {url}", response=resp)
                continue
            resp.raise_for_status()
            return resp.json()
        if last_exc:
            raise last_exc
        raise RuntimeError(f"Failed to POST {url}")

    def fetch_bytes(self, url: str) -> tuple[bytes, str]:
        resp = self.fetch(url)
        content = resp.content
        digest = hashlib.sha256(content).hexdigest()
        return content, digest
