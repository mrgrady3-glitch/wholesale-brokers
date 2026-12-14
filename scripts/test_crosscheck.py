#!/usr/bin/env python3
"""Regression test for crosscheck.hit() negation handling.

The real failure this guards against: qwen correctly wrote "Cloth upholstery -
leather not standard on this trim" for a base Highlander, and a substring match
reported the vehicle as HAVING leather. Publishing that would be a false claim
on a dealer listing.
"""
import re
import sys

sys.path.insert(0, "/home/john/wholesale-brokers/scripts")
from crosscheck import hit, KEY  # noqa: E402

CASES = [
    # (feature key, list of trim strings, expected)
    ("leather",
     ["Cloth (fabric) seat upholstery — vinyl/leather not standard on this trim"],
     False),
    ("leather",
     ["Leather-trimmed seating surfaces"],
     True),
    ("leather",
     ["Leather seating surfaces", "Cloth not available"],
     True),
    ("third row",
     ["Third-row seating, 7-passenger cabin with 50/50 split-folding third row"],
     True),
    ("third row",
     ["Two-row, five passenger seating; no third row available"],
     False),
    ("sunroof/moonroof",
     ["One-touch power moonroof with tilt feature"],
     True),
    ("sunroof/moonroof",
     ["Sunroof was not offered on this trim"],
     False),
    ("heated seats",
     ["Heated front seats"],
     True),
    ("heated seats",
     ["Heated front seats were optional, not standard"],
     False),
    ("backup camera",
     ["Rearview backup camera"],
     True),
    ("alloy wheels",
     ["Steel wheels with covers; alloy wheels not standard"],
     False),
    # mixed sentence: one clause asserts, another denies something else
    ("touchscreen",
     ["Uconnect touchscreen radio; navigation not included"],
     True),
]

if __name__ == "__main__":
    bad = 0
    for key, items, expect in CASES:
        got = hit(KEY[key], items)
        ok = got == expect
        bad += not ok
        mark = "OK  " if ok else "FAIL"
        print(f"  {mark} {key:18} expect={str(expect):5} got={str(got):5}  {items[0][:62]!r}")
    print(f"\n{len(CASES)-bad}/{len(CASES)} passed")
    sys.exit(1 if bad else 0)
