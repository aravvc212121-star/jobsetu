from __future__ import annotations

import argparse
from scraper.sources.leads import collect_all_leads


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Discover open recruitment leads from FreeJobAlert, NCS, and Employment News."
    )
    parser.add_argument("--limit", type=int, default=35, help="Max FreeJobAlert leads to resolve.")
    parser.add_argument("--no-resolve", action="store_true", help="Skip resolving article pages for official URLs.")
    args = parser.parse_args()

    payload = collect_all_leads(
        freejobalert_limit=args.limit,
        resolve_official=not args.no_resolve,
    )
    print("Leads saved to data/state/leads.json:", payload["counts"])


if __name__ == "__main__":
    main()
