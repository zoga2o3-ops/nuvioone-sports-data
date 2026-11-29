#!/usr/bin/env python3
"""Fails when the extra-league index lists no leagues.

An index with an empty "leagues" array is not harmless: the app reads it as "no
extra leagues exist" and takes every one of them off the Sports page, while the
per-league files beside it are still fine. That state went unnoticed for days
because the step that builds the index is allowed to fail without failing the
run, so the job stayed green.

Called from the update workflow after the leagues are fetched.
"""
from __future__ import annotations

import json
import os
import sys


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else "sportsdb/index.json"
    count = 0
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            count = len((data or {}).get("leagues") or [])
        except (ValueError, OSError) as error:
            print(f"{path}: could not be read ({error})")
    print(f"Extra leagues in the index: {count}")
    if count == 0:
        print("::error::sportsdb/index.json lists no leagues, so Sports shows none of the extra football leagues")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
