#!/usr/bin/env python3
"""Merge VIN facts + photo findings into one review sheet for John.

Three confidence levels, kept separate on purpose:
  VIN      - NHTSA government data, factual
  PHOTO    - qwen saw it in 2+ photos, needs a sanity check
  CHECK    - seen in only one photo, or ambiguous; John decides
"""
import json
import pathlib

R = pathlib.Path("/home/john/wholesale-brokers/data")
inv = json.loads((R / "inventory.json").read_text())
vin = json.loads((R / "vin_data.json").read_text())
feat = json.loads((R / "features_draft.json").read_text())

NOISE = ("Seat belts", "Tire pressure", "Daytime running", "Auto-reverse")

for v in inv:
    vid = v["id"]
    f = feat.get(vid, {})
    n = vin.get(vid, {})
    s = n.get("specs", {})

    title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
    print("=" * 70)
    print(f"{title}   ${v['price']:,}")

    hard = [f"{k}: {s[k]}" for k in
            ("Drivetrain", "Horsepower", "Seats", "Transmission speeds", "Engine")
            if s.get(k)]
    print("  VIN FACTS    :", "; ".join(hard) or "-")

    eq = [e for e in n.get("equipment", []) if not any(x in e for x in NOISE)]
    if eq:
        print("  VIN EQUIPMENT:", "; ".join(eq))

    print("  PHOTO (sure) :", ", ".join(f.get("confirmed", [])) or "-")
    print("  PHOTO (check):", ", ".join(f.get("seen_once_check_these", [])) or "-")
    print("  ON SITE NOW  :", ", ".join(v.get("features", [])) or "-")
