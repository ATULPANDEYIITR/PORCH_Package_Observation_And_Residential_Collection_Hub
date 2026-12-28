#!/usr/bin/env python3
"""Generate a high-entropy PORCH API key without writing it to disk."""
from __future__ import annotations

import argparse
import json
import secrets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("admin", "concierge", "collector"), default="admin")
    parser.add_argument("--mapping", action="store_true", help="Print a PORCH_API_KEYS_JSON-compatible object")
    args = parser.parse_args()
    key = secrets.token_urlsafe(48)
    print(json.dumps({key: args.role}, separators=(",", ":")) if args.mapping else key)


if __name__ == "__main__":
    main()
