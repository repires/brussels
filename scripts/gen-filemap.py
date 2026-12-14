#!/usr/bin/env python3
"""gen-filemap.py — generate usr/lib/chunkah/filemap.json for the dakota image.

Queries the local BST artifact cache (via ``just bst``) to build an exact
file → BST-element mapping across the entire dependency tree.  The output
is written to ``files/filemap.json`` and baked into the OCI image as
``usr/lib/chunkah/filemap.json`` so chunkah can auto-detect it.

Run from the dakota project root after ``just bst build oci/layers/bluefin.bst``.

Usage::

    python3 scripts/gen-filemap.py

    # Custom target (default: oci/layers/bluefin.bst):
    python3 scripts/gen-filemap.py --target oci/layers/bluefin.bst

    # Dry-run: print JSON to stdout instead of writing the file:
    python3 scripts/gen-filemap.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

def strip_ansi(s: str) -> str:
    return _ANSI_ESCAPE.sub("", s)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
OUTPUT_PATH = PROJECT_ROOT / "files" / "filemap.json"
DEFAULT_TARGET = "oci/layers/xfce-linux.bst"

# Heuristic update-cadence hints keyed on element-name substrings.
# First match wins; elements not matching any hint get "monthly".
INTERVAL_HINTS: list[tuple[str, str]] = [
    ("xfce-linux/",         "weekly"),
    ("gnome/",              "monthly"),
    ("freedesktop-sdk",     "monthly"),
]

def get_interval_hint(path: str) -> str:
    for pattern, interval in INTERVAL_HINTS:
        if pattern in path:
            return interval
    return "monthly"

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate filemap.json for chunkah")
    parser.add_argument("--target", default=DEFAULT_TARGET,
                        help="BST target to query (default: %(default)s)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print JSON to stdout instead of writing file")
    args = parser.parse_args()

    # Call just bst to get element tree
    try:
        result = subprocess.run(
            ["just", "bst", "show", "--deps", "run", "oci/layers", args.target],
            capture_output=True,
            text=True,
            check=True,
            cwd=PROJECT_ROOT
        )
    except subprocess.CalledProcessError as e:
        sys.exit(f"Error running just bst: {e.stderr}")

    # Parse output: "path -> element" lines
    filemap = defaultdict(list)
    for line in result.stdout.splitlines():
        line = strip_ansi(line)
        if "->" in line:
            path, element = line.split("->", 1)
            path = path.strip()
            element = element.strip()
            if path and element:
                filemap[path].append(element)

    # Write filemap.json
    if args.dry_run:
        print(json.dumps(filemap, indent=2))
    else:
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with OUTPUT_PATH.open("w") as f:
            json.dump(filemap, f, indent=2)
        print(f"Wrote {OUTPUT_PATH}")

if __name__ == "__main__":
    main()