#!/usr/bin/env python3
"""Merge the fact-checked feature lists into both sites' inventory.

Refuses to run if factcheck.py reports problems - the whole point is that
nothing unverified reaches a live listing.
"""
import json
import pathlib
import subprocess
import sys

WB = pathlib.Path("/home/john/wholesale-brokers")
MP = pathlib.Path("/home/john/car-marketplace")

check = subprocess.run([sys.executable, str(WB / "scripts" / "factcheck.py")],
                       capture_output=True, text=True)
print(check.stdout)
if check.returncode != 0:
    sys.exit("factcheck failed - refusing to publish. Fix the problems above first.")

final = json.loads((WB / "data" / "final_features.json").read_text())

for path, key in ((WB / "data" / "inventory.json", None),
                  (MP / "data" / "vehicles.json", None)):
    data = json.loads(path.read_text())
    n = 0
    for v in data:
        f = final.get(v["id"])
        if not f:
            continue
        v["features"] = f["features"]
        v["description"] = f["description"]
        if f.get("verify_in_person"):
            v["_verify_in_person"] = f["verify_in_person"]
        if f.get("notes"):
            v["_source_notes"] = f["notes"]
        n += 1
    path.write_text(json.dumps(data, indent=1))
    print(f"updated {n} vehicles in {path}")

print("\nNow rebuild both sites:")
print("  cd /home/john/wholesale-brokers && python3 scripts/build_site.py")
print("  cd /home/john/car-marketplace   && python3 scripts/build.py")
