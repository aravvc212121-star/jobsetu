from __future__ import annotations

import argparse
import sys

from scraper.pipeline.runner import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run JobSetu recruitment scraper pipeline."
    )
    parser.add_argument(
        "--source",
        help="Run a single source ID (e.g. upsc). Defaults to all enabled sources.",
        default=None,
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Skip Groq AI and use fast offline PDF rule extraction (zero API/rate limits).",
    )
    args = parser.parse_args()

    logs = run_pipeline(source_filter=args.source, use_ai=not args.no_ai)
    if not logs:
        print("No enabled sources matched.")
        return 0

    exit_code = 0
    for log in logs:
        print(
            f"[{log.source_id}] status={log.status} found={log.found} "
            f"new={log.new} updated={log.updated} skipped={log.skipped} failed={log.failed}"
            + (f" error={log.error}" if log.error else "")
        )
        if log.status == "error":
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
