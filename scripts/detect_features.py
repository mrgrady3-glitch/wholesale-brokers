#!/usr/bin/env python3
"""Have qwen4 (vision) read each vehicle's photos and list VISIBLE equipment.

Why vision and not trim lookup: a dealer listing equipment the car does not have
is misrepresentation. The model only reports what it can actually see in the
photos, flags anything uncertain, and the output is a DRAFT for John to confirm
before it reaches the site.

  python3 scripts/detect_features.py              # all vehicles
  python3 scripts/detect_features.py <photo_dir>  # just one

Writes data/features_draft.json - nothing is published until review.
"""
import base64
import json
import pathlib
import sys
import urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-a3b-abliterated"
ROOT = pathlib.Path("/home/john/wholesale-brokers")
PHOTOS = ROOT / "site" / "photos"          # resized copies: faster, same content
OUT = ROOT / "data" / "features_draft.json"

# Closed vocabulary. An open-ended prompt invents plausible-sounding options;
# a fixed list keeps the model to things that are actually checkable in a photo.
VOCAB = [
    "Sunroof", "Moonroof", "Panoramic roof", "Roof rack", "Roof rails",
    "Alloy wheels", "Chrome wheels", "Tinted windows", "Fog lights",
    "LED headlights", "Backup camera", "Navigation screen", "Touchscreen display",
    "Bluetooth/infotainment", "Leather seats", "Cloth seats", "Heated seats",
    "Third row seating", "Power windows", "Cruise control", "Steering wheel controls",
    "Dual climate control", "Rear entertainment screen", "Running boards",
    "Tow hitch", "Spoiler", "Wood trim", "Keyless entry", "Push button start",
    "Power liftgate", "Parking sensors", "Blind spot monitor",
]

PROMPT = """You are cataloguing a used vehicle for a dealership listing.

Look at this photo and identify equipment you can ACTUALLY SEE. This listing is
legally binding - a feature listed but not present is misrepresentation.

Choose ONLY from this list:
{vocab}

Rules:
- Report a feature ONLY if it is clearly visible in this photo.
- Do NOT infer from the model or trim level. Do not guess.
- A dashboard screen counts as "Touchscreen display" only if a screen is visible.
- "Backup camera" requires seeing the camera, or a camera image on the screen.
- Sunroof vs moonroof: if you cannot tell which, say "Sunroof".
- If you see nothing from the list, return an empty list.

Reply with ONLY a JSON object, no prose:
{{"visible": ["Feature A", "Feature B"], "uncertain": ["Feature C"], "note": "one short sentence about what this photo shows"}}
"""


def ask_photo(path, timeout=900):
    img = base64.b64encode(path.read_bytes()).decode()
    body = {
        "model": MODEL, "max_tokens": 700,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img}},
            {"type": "text", "text": PROMPT.format(vocab=", ".join(VOCAB))},
        ]}],
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read())
    txt = d["choices"][0]["message"].get("content") or ""
    m = txt.find("{")
    n = txt.rfind("}")
    if m < 0 or n < 0:
        return {"visible": [], "uncertain": [], "note": "", "_raw": txt[:200]}
    try:
        return json.loads(txt[m:n + 1])
    except Exception:
        return {"visible": [], "uncertain": [], "note": "", "_raw": txt[:200]}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    inventory = json.loads((ROOT / "data" / "inventory.json").read_text())
    results = {}

    for v in inventory:
        pdir = v["photo_dir"]
        if only and pdir != only:
            continue
        src = PHOTOS / pdir
        photos = sorted(p for p in src.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
        if not photos:
            print(f"{pdir}: no photos", file=sys.stderr)
            continue

        title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
        print(f"\n{title}  ({len(photos)} photos)", flush=True)

        seen, maybe, notes = {}, {}, []
        for p in photos:
            r = ask_photo(p)
            for f in r.get("visible", []):
                if f in VOCAB:
                    seen[f] = seen.get(f, 0) + 1
            for f in r.get("uncertain", []):
                if f in VOCAB:
                    maybe[f] = maybe.get(f, 0) + 1
            if r.get("note"):
                notes.append(f"{p.name}: {r['note']}")
            print(f"  {p.name}: {', '.join(r.get('visible', [])) or '-'}", flush=True)

        # A feature seen in 2+ photos is solid; seen once is worth a human check.
        confirmed = sorted(f for f, n in seen.items() if n >= 2)
        single = sorted(f for f, n in seen.items() if n == 1)
        results[v["id"]] = {
            "title": title,
            "photo_dir": pdir,
            "existing_features": v.get("features", []),
            "confirmed": confirmed,
            "seen_once_check_these": single,
            "uncertain": sorted(maybe),
            "photo_notes": notes,
        }
        print(f"  => confirmed: {confirmed}")
        print(f"  => check: {single}")

    OUT.write_text(json.dumps(results, indent=1))
    print(f"\nDraft written to {OUT}")
    print("REVIEW REQUIRED: confirm these before they go on the live site.")


if __name__ == "__main__":
    main()
