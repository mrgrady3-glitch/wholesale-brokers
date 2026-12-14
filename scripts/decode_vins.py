#!/usr/bin/env python3
"""Decode each vehicle's VIN against the NHTSA vPIC database.

Why this beats guessing: vPIC is the US government's own vehicle database, built
from manufacturer filings. What it returns for a VIN is factual - drivetrain,
engine, seat count, safety equipment, factory trim. Free, no key, no rate limit
worth worrying about.

IMPORTANT LIMIT: vPIC describes what the MANUFACTURER built for that VIN pattern
and the standard safety equipment. It does NOT know optional extras on this
specific car - no heated seats, no sunroof, no backup camera unless it was
federally mandated (cameras are standard on 2018+ US vehicles by law).
So: vPIC gives verified mechanical facts, photos give visible extras, and John
confirms the rest.

  python3 scripts/decode_vins.py
Writes data/vin_data.json
"""
import json
import pathlib
import sys
import time
import urllib.request

ROOT = pathlib.Path("/home/john/wholesale-brokers")
OUT = ROOT / "data" / "vin_data.json"
API = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVin/{vin}?format=json"

# Fields worth showing a car buyer, mapped to the label we display.
KEEP = {
    "Drive Type": "Drivetrain",
    "Transmission Style": "Transmission",
    "Transmission Speeds": "Transmission speeds",
    "Engine Model": "Engine",
    "Displacement (L)": "Displacement (L)",
    "Engine Number of Cylinders": "Cylinders",
    "Engine Brake (hp) From": "Horsepower",
    "Fuel Type - Primary": "Fuel",
    "Number of Seats": "Seats",
    "Number of Seat Rows": "Seat rows",
    "Doors": "Doors",
    "Body Class": "Body style",
    "Trim": "Factory trim",
    "Series": "Series",
    "Plant City": "Built in",
    "Plant Country": "Built in country",
    "Curb Weight (pounds)": "Curb weight (lb)",
    "Base Price ($)": "Original MSRP",
}

# Safety/convenience equipment vPIC reports as Standard/Optional for the VIN.
EQUIP = {
    "Antilock Braking System (ABS)": "Anti-lock brakes (ABS)",
    "Electronic Stability Control (ESC)": "Electronic stability control",
    "Traction Control": "Traction control",
    "Tire Pressure Monitoring System (TPMS) Type": "Tire pressure monitoring",
    "Backup Camera": "Backup camera",
    "Parking Assist": "Parking assist",
    "Keyless Ignition": "Keyless ignition",
    "Adaptive Cruise Control (ACC)": "Adaptive cruise control",
    "Blind Spot Warning (BSW)": "Blind spot warning",
    "Forward Collision Warning (FCW)": "Forward collision warning",
    "Lane Departure Warning (LDW)": "Lane departure warning",
    "Auto-Reverse System for Windows and Sunroofs": "Auto-reverse windows/sunroof",
    "Daytime Running Light (DRL)": "Daytime running lights",
    "Seat Belt Type": "Seat belts",
}

SKIP_VALUES = {None, "", "Not Applicable", "0", "No"}


def decode(vin):
    url = API.format(vin=vin)
    req = urllib.request.Request(url, headers={"User-Agent": "wholesale-brokers-group/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["Results"]


def main():
    inventory = json.loads((ROOT / "data" / "inventory.json").read_text())
    out = {}

    for v in inventory:
        vin = (v.get("vin") or "").strip()
        title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
        if len(vin) != 17:
            print(f"{title}: VIN is {len(vin)} chars, skipping (trailers often differ)")
            continue

        try:
            res = decode(vin)
        except Exception as e:
            print(f"{title}: decode FAILED - {e}", file=sys.stderr)
            continue

        got = {r["Variable"]: r["Value"] for r in res}
        err = got.get("Error Code", "")
        clean = err.startswith("0")

        specs, equipment = {}, []
        for var, label in KEEP.items():
            val = got.get(var)
            if val not in SKIP_VALUES:
                specs[label] = val
        for var, label in EQUIP.items():
            val = got.get(var)
            if val in SKIP_VALUES:
                continue
            if str(val).lower() in ("standard", "optional", "direct", "indirect", "manual"):
                equipment.append(f"{label}" + ("" if str(val).lower() == "standard"
                                               else f" ({val})"))
            else:
                equipment.append(f"{label}: {val}")

        out[v["id"]] = {
            "title": title,
            "vin": vin,
            "decoded_clean": clean,
            "error": got.get("Error Text", "")[:80],
            "specs": specs,
            "equipment": sorted(equipment),
            "note": got.get("Note", ""),
        }
        flag = "OK " if clean else "WARN"
        print(f"{flag} {title}")
        print(f"      {len(specs)} specs, {len(equipment)} equipment items")
        if specs.get("Drivetrain"):
            print(f"      drivetrain: {specs['Drivetrain']}")
        time.sleep(0.3)   # be polite to a free government API

    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nWrote {OUT} ({len(out)} vehicles decoded)")


if __name__ == "__main__":
    main()
