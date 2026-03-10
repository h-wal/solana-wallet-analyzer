#!/usr/bin/env python3
"""Utility to repair a truncated cache/transactions.json file."""

import json
import sys
from pathlib import Path

CACHE_FILE = Path("cache/transactions.json")
CHUNK_SIZE = 20 * 1024 * 1024  # 20 MB to search from end


def repair():
    if not CACHE_FILE.exists():
        print(f"Cache file not found: {CACHE_FILE}")
        sys.exit(1)

    size = CACHE_FILE.stat().st_size
    print(f"File size: {size:,} bytes ({size / 1024 / 1024:.1f} MB)")

    # Read last chunk to find the last complete transaction boundary
    with open(CACHE_FILE, "rb") as f:
        f.seek(max(0, size - CHUNK_SIZE))
        chunk = f.read().decode("utf-8", errors="ignore")

    # Find last top-level transaction boundary. Nested objects also use "}, {" so we need
    # a pattern unique to top-level: Helius tx objects start with "description" or "type"
    for pattern in ['}, {"description"', '}, {"type"', '}, {"source"']:
        pos = chunk.rfind(pattern)
        if pos != -1:
            break
    else:
        # Fallback: last "}, {" (may truncate inside nested object)
        pos = chunk.rfind("}, {")

    if pos == -1:
        print("Could not find transaction boundary in last chunk. File may be too corrupted.")
        sys.exit(1)

    # Truncate point: keep up to and including the } that closes the last complete tx
    truncate_at = (size - len(chunk)) + pos + 1  # +1 to include the }
    print(f"Truncating at byte {truncate_at:,} (keeping last complete tx boundary)")

    # Read the good part and write back
    with open(CACHE_FILE, "rb") as f:
        good_data = f.read(truncate_at).decode("utf-8")

    # Ensure it ends with ] to close the array
    with open(CACHE_FILE, "w") as f:
        f.write(good_data)
        if not good_data.rstrip().endswith("]"):
            f.write("]")

    # Validate
    print("Validating repaired JSON...")
    with open(CACHE_FILE) as f:
        data = json.load(f)
    print(f"Repaired: {len(data):,} transactions")
    return len(data)


if __name__ == "__main__":
    count = repair()
    print(f"\nDone. Run: python main.py")
