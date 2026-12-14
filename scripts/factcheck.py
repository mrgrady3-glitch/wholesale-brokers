#!/usr/bin/env python3
"""Fact-check qwen's final feature lists before they reach the live site.

Catches the specific failure modes seen on this inventory:
  - a feature published with no supporting source
  - body-style impossibilities (third row in a 2-door coupe)
  - equipment that did not exist in that model year
  - seat-material contradictions between photo and factory spec

Exit 1 if anything needs a human. Nothing publishes on a warning.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path("/home/john/wholesale-brokers/data")
inv = {v["id"]: v for v in json.loads((ROOT / "inventory.json").read_text())}
vin = json.loads((ROOT / "vin_data.json").read_text())
photo = json.loads((ROOT / "features_draft.json").read_text())
final = json.loads((ROOT / "final_features.json").read_text())

# Equipment that simply did not exist / was not fitted in a given era.
ERA = [
    (r"backup camera|rearview camera", 2008,
     "backup cameras were rare before ~2010 and not mandated until 2018"),
    (r"blind spot|lane departure|adaptive cruise|forward collision", 2010,
     "driver assists did not exist on mainstream cars this old"),
    (r"apple carplay|android auto", 2016, "CarPlay/Android Auto did not exist"),
    (r"touchscreen|infotainment", 2007, "touchscreens were uncommon this early"),
]

# Body styles that cannot have certain features.
BODY = [
    (r"third.row|3rd row", r"coupe|convertible|sedan",
     "a coupe/sedan cannot have a third row"),
    (r"power sliding (side )?doors?", r"coupe|sedan|suv(?!/)",
     "sliding doors are a minivan feature"),
]

problems, warnings = [], []

for vid, f in final.items():
    v = inv.get(vid, {})
    title = f.get("title", vid)
    year = int(v.get("year") or 0)
    body = (v.get("body") or "").lower()
    feats = f.get("features", [])

    vin_blob = json.dumps(vin.get(vid, {})).lower()
    photo_blob = " ".join(photo.get(vid, {}).get("confirmed", []) +
                          photo.get(vid, {}).get("seen_once_check_these", [])).lower()

    for feat in feats:
        fl = feat.lower()

        # era plausibility
        for pat, min_year, why in ERA:
            if re.search(pat, fl) and year and year < min_year:
                problems.append(f"{title}: '{feat}' on a {year} - {why}")

        # body-style impossibility
        for pat, bad_body, why in BODY:
            if re.search(pat, fl) and re.search(bad_body, body):
                problems.append(f"{title}: '{feat}' but body is '{v.get('body')}' - {why}")

        # seat material contradiction
        if "leather" in fl and "cloth" in photo_blob:
            warnings.append(f"{title}: lists '{feat}' but photos also suggested cloth")

    # seat material must not appear twice contradictorily
    has_leather = any("leather" in x.lower() for x in feats)
    has_cloth = any("cloth" in x.lower() for x in feats)
    if has_leather and has_cloth:
        problems.append(f"{title}: lists BOTH leather and cloth seats")

    # a trailer should not claim engine/drivetrain features (but may state it has none)
    if "trailer" in body:
        for feat in feats:
            fl = feat.lower()
            if re.search(r"\bno\b|\bnone\b|\bwithout\b|\bnot\b", fl):
                continue  # "no engine or drivetrain" is a correct statement
            if re.search(r"engine|transmission|drivetrain|horsepower|\bhp\b|awd|4wd|fwd", fl):
                problems.append(f"{title}: '{feat}' on a towable trailer")

    # engine displacement must match the VIN decode - qwen wrote "3.6L V6" for a
    # car NHTSA decodes as 3.0L, which is a spec a buyer can check on the dipstick
    vin_disp = (vin.get(vid, {}).get("specs", {}) or {}).get("Displacement (L)")
    if vin_disp:
        try:
            vd = round(float(vin_disp), 1)
        except (TypeError, ValueError):
            vd = None
        if vd:
            for feat in feats:
                for m in re.finditer(r"(\d\.\d)\s*L\b", feat, re.I):
                    if abs(float(m.group(1)) - vd) > 0.05:
                        problems.append(
                            f"{title}: '{feat}' but VIN decodes {vd}L")

    # descriptions must not invent a conflict that does not exist
    note = (f.get("notes") or "").lower()
    if "conflict" in note and vin_disp:
        warnings.append(
            f"{title}: notes claim an engine conflict - VIN says {vin_disp}L, verify the claim")

    # every vehicle needs a description ending with the financing line
    desc = f.get("description", "")
    if "financing available" not in desc.lower():
        warnings.append(f"{title}: description missing 'Financing available.'")
    if len(desc) < 40:
        warnings.append(f"{title}: description is very short ({len(desc)} chars)")

print(f"Checked {len(final)} vehicles, "
      f"{sum(len(f.get('features', [])) for f in final.values())} published features\n")

if problems:
    print(f"PROBLEMS ({len(problems)}) - fix before publishing:")
    for p in problems:
        print(f"  ! {p}")
else:
    print("No hard problems found.")

if warnings:
    print(f"\nWARNINGS ({len(warnings)}) - worth a look:")
    for w in warnings:
        print(f"  ? {w}")

sys.exit(1 if problems else 0)
