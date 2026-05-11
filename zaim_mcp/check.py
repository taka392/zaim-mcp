"""Smoke-test Zaim API access end-to-end.

Reads credentials from environment variables (the same ones the server uses):

    ZAIM_CONSUMER_KEY=... ZAIM_CONSUMER_SECRET=... \\
    ZAIM_ACCESS_TOKEN=... ZAIM_ACCESS_TOKEN_SECRET=... \\
    zaim-mcp-check
"""
from __future__ import annotations

import json
import sys
from datetime import date

from .client import ZaimClient, ZaimError


def _dump(label: str, payload) -> None:
    print(f"\n=== {label} ===")
    print(json.dumps(payload, ensure_ascii=False, indent=2)[:4000])


def main() -> int:
    try:
        client = ZaimClient()
    except ZaimError as exc:
        print(f"Setup error: {exc}", file=sys.stderr)
        return 1

    try:
        _dump("verify", client.verify())
        cats = client.categories()
        _dump("list_categories (head)", cats[:5])
        accs = client.accounts()
        _dump("list_accounts (head)", accs[:5])
        today = date.today()
        summary = client.monthly_summary(today.year, today.month, group_by="category")
        _dump(f"monthly_summary {today.year}-{today.month:02d}", summary)
    except ZaimError as exc:
        print(f"API error: {exc}", file=sys.stderr)
        return 1

    print("\nOK: end-to-end Zaim access works.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
