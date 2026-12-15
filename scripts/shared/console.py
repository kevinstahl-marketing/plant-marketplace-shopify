"""Shared catalog command output formatting."""

import re
import sys
from collections import Counter

RECORD_PATTERN = re.compile(
    r"^(UNCHANGED|PLAN|COMPLETE|CREATED|"
    r"CREATE DRAFT|ACTIVATE|ACTIVE|"
    r"ALREADY ACTIVE|EXISTING|EXISTS|UPDATE|UPDATED)\s+"
)


class Console:
    def __init__(self, verbose=False):
        self.verbose = verbose
        self.counts = Counter()
        self.total = 0

    def write(self, line):
        match = RECORD_PATTERN.match(line)

        if match:
            self.counts[match.group(1)] += 1
            self.total += 1

            if self.verbose:
                print(line, end="", flush=True)
            elif self.total % 25 == 0:
                print(
                    f"Progress: {self.total} record operations",
                    flush=True,
                )
            return

        print(line, end="", flush=True)

    def summary(self):
        if self.counts:
            print("\n=== RECORD TOTALS ===")

            for status, count in self.counts.items():
                print(f"{status}: {count}")

        sys.stdout.flush()
