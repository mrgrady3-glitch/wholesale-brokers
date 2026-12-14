#!/usr/bin/env python3
"""Ask qwen4 what a given year/make/model/TRIM shipped with from the factory.

Trim codes are real manufacturer specifications: Honda's EX-L means leather and
a moonroof, Cadillac's Luxury collection means a panoramic roof and heated
seats. That is documented fact, not a guess - but only for FACTORY STANDARD
equipment on that trim. Options boxes, dealer adds and 15-year-old wear are
invisible to it.

So this writes a DRAFT with per-item confidence, which is then cross-checked
against the photo pass and the VIN pass. Anything the three disagree on goes to
John, because a listed feature the car lacks is misrepresentation.

  python3 scripts/trim_specs.py
Writes data/trim_specs_draft.json
"""
import json
import pathlib
import re
import sys
import urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-a3b-abliterated"
ROOT = pathlib.Path("/home/john/wholesale-brokers")
OUT = ROOT / "data" / "trim_specs_draft.json"

PROMPT = """You are a used-car inventory specialist writing a dealership listing.

Vehicle: {year} {make} {model} {trim}
Body: {body}
Engine: {engine}
Drivetrain (from the VIN, authoritative): {drive}

List the equipment that was FACTORY STANDARD on this exact trim level in this
model year, for the US market.

Rules that matter legally - this goes in a real listing:
- "standard" = every car of this trim/year left the factory with it.
- "optional" = it was available on this trim but NOT standard. Buyers must verify.
- If you are not confident this trim had it as standard, put it in "optional".
- Do NOT list a feature just because the model line offered it on a higher trim.
- Do NOT invent marketing names. Use plain buyer language.
- If the trim is unknown or you are unsure what it denotes, say so in "notes"
  and return short lists rather than guessing.

Focus on what a used-car buyer actually asks about: seating material, sunroof or
moonroof, climate control, heated/cooled seats, infotainment and Bluetooth,
navigation, backup camera, parking sensors, cruise control, power seats, keyless
entry/start, third row, towing, roof rails, wheel type, driver assists.

Reply with ONLY this JSON, no prose:
{{"standard": ["..."], "optional": ["..."], "trim_meaning": "one sentence on what this trim denotes", "notes": "anything the dealer should verify in person", "confidence": "high|medium|low"}}
"""


def ask(prompt, max_tokens=5000):
    # The model reasons at length before answering; at 1400 tokens every reply
    # was consumed by reasoning and came back empty. reasoning_effort=low keeps
    # it brief, and the larger budget leaves room for the JSON.
    body = {"model": MODEL, "max_tokens": max_tokens, "reasoning_effort": "low",
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"].get("content") or ""


def parse(txt):
    m, n = txt.find("{"), txt.rfind("}")
    if m < 0 or n < 0:
        return None
    try:
        return json.loads(txt[m:n + 1])
    except Exception:
        # models sometimes emit trailing commas
        try:
            return json.loads(re.sub(r",(\s*[}\]])", r"\1", txt[m:n + 1]))
        except Exception:
            return None


def main():
    inv = json.loads((ROOT / "data" / "inventory.json").read_text())
    vin = json.loads((ROOT / "data" / "vin_data.json").read_text())
    out = {}

    for v in inv:
        vid = v["id"]
        specs = vin.get(vid, {}).get("specs", {})
        title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
        print(f"\n{title}", flush=True)

        prompt = PROMPT.format(
            year=v["year"], make=v["make"], model=v["model"],
            trim=v.get("trim") or "(no trim given)",
            body=v.get("body", ""),
            engine=specs.get("Engine") or v.get("engine", ""),
            drive=specs.get("Drivetrain", "unknown"),
        )
        try:
            r = parse(ask(prompt))
        except Exception as e:
            print(f"  FAILED: {e}", file=sys.stderr)
            continue
        if not r:
            print("  FAILED: no JSON in reply", file=sys.stderr)
            continue

        out[vid] = {"title": title, **r}
        print(f"  confidence: {r.get('confidence')}")
        print(f"  trim means: {r.get('trim_meaning','')[:90]}")
        print(f"  standard ({len(r.get('standard',[]))}): {', '.join(r.get('standard',[])[:8])}")
        print(f"  optional ({len(r.get('optional',[]))}): {', '.join(r.get('optional',[])[:6])}")
        if r.get("notes"):
            print(f"  notes: {r['notes'][:110]}")

    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nWrote {OUT}")
    print("DRAFT ONLY - cross-check against photos and VIN before publishing.")


if __name__ == "__main__":
    main()
