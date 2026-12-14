#!/usr/bin/env python3
"""qwen writes the final, publishable feature list for each vehicle.

It is given every verified source at once - VIN facts from NHTSA, factory trim
specs, what the photos actually show, and manufacturer specs I researched - and
must produce a buyer-facing list where every entry is backed by at least one
source. Anything it cannot support goes in "verify_in_person" instead, which
never reaches the live site.

  python3 scripts/finalize_features.py
Writes data/final_features.json
"""
import json
import pathlib
import re
import sys
import urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-a3b-abliterated"
ROOT = pathlib.Path("/home/john/wholesale-brokers")
OUT = ROOT / "data" / "final_features.json"

# Manufacturer specs confirmed against published sources (Honda/Hyundai
# brochures, Edmunds spec tables, Stellantis press kit, MB equipment list).
RESEARCHED = {
    "wb-2005-hyundai-santa-fe": (
        "VIN pattern KM8SC13D decodes to the GLS trim (17vin.com, VinAssessment). "
        "Hyundai GLS spec sheet: 2.7L V6, 4-speed automatic with Shiftronic, "
        "16-inch aluminium alloy wheels, ABS, traction control, 4-wheel disc "
        "brakes, cruise control, premium cloth seats, 8-way manual driver seat "
        "with lumbar, power windows and locks, keyless entry, security system."),
    "wb-2009-toyota-highlander": (
        "Edmunds: 2009 Highlander Base with the 2.7L 4-cylinder FWD is a "
        "5-seat configuration, cloth upholstery, 187 hp, 5-speed automatic. "
        "Leather was NOT offered on Base. Driver assists did not exist on this year."),
    "wb-2011-cadillac-srx": (
        "Edmunds spec table for SRX Luxury Collection: panoramic sunroof standard "
        "on all but the base SRX, leather seats, heated front seats, power driver "
        "and passenger seats, driver and passenger lumbar, seat memory."),
    "wb-2013-honda-pilot": (
        "Honda 2013 brochure, EX-L adds over EX: one-touch power moonroof with "
        "tilt, leather-trimmed seating, power tailgate, leather-wrapped steering "
        "wheel, auto-dimming rearview mirror. Honda press release: ALL 2013 Pilots "
        "gained standard rearview camera, Bluetooth HandsFreeLink, Bluetooth audio, "
        "USB, 8-inch i-MID display, tri-zone automatic climate control. "
        "VIN confirms 8 seats, 250 hp, 5-speed automatic, 4x2."),
    "wb-2008-mercedes-clk350": (
        "Edmunds/Auto123 for CLK350 coupe: premium leather standard, power glass "
        "sunroof, 10-way power driver and passenger seats, height adjustable seats, "
        "heated seats listed as standard on that spec sheet, 7-speed automatic, "
        "3.5L V6. Bluetooth NOT standard. It is a 4-seat coupe - no third row."),
    "wb-2017-lincoln-mkc": (
        "KBB/Edmunds for MKC Select: heated front seats standard, 4-way power "
        "passenger seat, luxury soft-touch bucket seats. Standard across MKC: "
        "rearview camera, stability control, ABS, MyKey. "
        "VIN confirms 4WD, 275 hp 2.3L EcoBoost, 6-speed auto, 5 seats, 18-inch "
        "wheels, keyless ignition, blind spot warning was optional."),
    "wb-2013-mercedes-e350": (
        "Mercedes-Benz 2013 E350 Coupe equipment list: COMAND system with AM/FM, "
        "in-dash DVD/CD, Bluetooth hands-free, 8 speakers, SD card reader, aux "
        "input. Power tilt/slide PANORAMA sunroof with one-touch. Edmunds: leather "
        "standard, sport front seats standard. 3.5L V6, 2-door coupe, 4 seats."),
    "wb-2019-dodge-grand-caravan": (
        "Stellantis 2019 Grand Caravan press kit: Super Stow 'n Go seating is the "
        "signature feature, 7-passenger. SXT is the mid trim above SE. Edmunds: "
        "Bluetooth, USB, third-row Stow 'n Go standard. VIN confirms 283 hp 3.6L, "
        "FWD. NOTE: the photos clearly show LEATHER seats but Dodge listed cloth "
        "for SXT - treat seat material as unverified, possibly aftermarket."),
    "wb-2018-passport-trailer": (
        "Keystone Passport ROV is a towable travel trailer - no engine, no "
        "drivetrain, trailer title. Known equipment from the existing listing: "
        "two-burner stove, sink, bathroom with shower and toilet, awning."),
}

PROMPT = """You are writing the final equipment list for a used vehicle listing
at a licensed Florida dealership. A feature listed that the vehicle does not
have is misrepresentation, so accuracy outranks completeness.

VEHICLE: {title}  -  ${price:,}

SOURCE 1 - VIN decode (NHTSA government data, FACTUAL):
{vin}

SOURCE 2 - Manufacturer specs researched from published sources (RELIABLE):
{researched}

SOURCE 3 - Seen in the actual photos of THIS car (GROUND TRUTH for this vehicle):
  confirmed in 2+ photos: {photo_sure}
  seen in only one photo: {photo_maybe}

SOURCE 4 - Factory trim specs (model knowledge, less reliable):
  standard: {trim_std}

Write the listing feature list.

RULES:
- Include a feature in "features" ONLY if Source 1, 2, or 3 supports it.
- Source 4 alone is NOT enough. If only Source 4 claims it, put it in
  "verify_in_person".
- If a source explicitly DENIES something, never list it.
- Where the photos contradict the manufacturer spec, trust the photos for this
  specific car but say so in "notes".
- Use short buyer-facing phrases: "Leather seats", "Power moonroof",
  "Backup camera", "Third-row seating". No marketing copy, no sentences.
- 8 to 16 features. Put the ones buyers care about first: seating material,
  roof, camera, infotainment, drivetrain, seating capacity.
- "description" = 2 plain sentences a buyer would read. No hype. End with
  "Financing available."

Reply with ONLY this JSON:
{{"features": ["..."], "verify_in_person": ["..."], "description": "...", "notes": "..."}}
"""


def ask(prompt, max_tokens=5000):
    body = {"model": MODEL, "max_tokens": max_tokens, "reasoning_effort": "low",
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"].get("content") or ""


def parse(txt):
    a, b = txt.find("{"), txt.rfind("}")
    if a < 0 or b < 0:
        return None
    for attempt in (txt[a:b + 1], re.sub(r",(\s*[}\]])", r"\1", txt[a:b + 1])):
        try:
            return json.loads(attempt)
        except Exception:
            continue
    return None


def main():
    inv = json.loads((ROOT / "data" / "inventory.json").read_text())
    vin = json.loads((ROOT / "data" / "vin_data.json").read_text())
    photo = json.loads((ROOT / "data" / "features_draft.json").read_text())
    trim = json.loads((ROOT / "data" / "trim_specs_draft.json").read_text())

    out = {}
    for v in inv:
        vid = v["id"]
        title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
        print(f"\n{title}", flush=True)

        n = vin.get(vid, {})
        vin_txt = "; ".join(f"{k}: {x}" for k, x in n.get("specs", {}).items()) or "none"
        eq = [e for e in n.get("equipment", []) if "Seat belt" not in e]
        if eq:
            vin_txt += " | equipment: " + "; ".join(eq)

        p = photo.get(vid, {})
        t = trim.get(vid, {})

        prompt = PROMPT.format(
            title=title, price=v["price"], vin=vin_txt,
            researched=RESEARCHED.get(vid, "none available"),
            photo_sure=", ".join(p.get("confirmed", [])) or "none",
            photo_maybe=", ".join(p.get("seen_once_check_these", [])) or "none",
            trim_std="; ".join(t.get("standard", [])[:14]) or "none",
        )

        try:
            r = parse(ask(prompt))
        except Exception as e:
            print(f"  FAILED: {e}", file=sys.stderr)
            continue
        if not r or not r.get("features"):
            print("  FAILED: no usable JSON", file=sys.stderr)
            continue

        out[vid] = {"title": title, **r}
        print(f"  features ({len(r['features'])}): {', '.join(r['features'][:7])}")
        if r.get("verify_in_person"):
            print(f"  verify: {', '.join(r['verify_in_person'][:5])}")

    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nWrote {OUT} ({len(out)}/{len(inv)} vehicles)")


if __name__ == "__main__":
    main()
