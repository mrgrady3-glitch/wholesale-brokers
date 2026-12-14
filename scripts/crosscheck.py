#!/usr/bin/env python3
"""Three-way cross-check: VIN facts vs trim specs vs what the photos show.

The point is the DISAGREEMENTS. Where all three agree, publish. Where trim says
"standard" but no photo shows it, that is a claim to verify on the lot before it
goes in a listing a buyer relies on.
"""
import json
import pathlib
import re

R = pathlib.Path("/home/john/wholesale-brokers/data")
inv = json.loads((R / "inventory.json").read_text())
vin = json.loads((R / "vin_data.json").read_text())
photo = json.loads((R / "features_draft.json").read_text())
trim = json.loads((R / "trim_specs_draft.json").read_text())

# High-value claims: what a used-car buyer actually filters and asks about.
# These are the ones worth confirming in a photo before publishing.
KEY = {
    "leather": r"leather",
    "sunroof/moonroof": r"sunroof|moonroof|panoramic",
    "third row": r"third.row|three rows|7 places|seven.passenger|eight",
    "backup camera": r"backup camera|rearview camera|rear.view camera",
    "touchscreen": r"touchscreen|uconnect|infotainment|navigation",
    "heated seats": r"heated (front )?seats",
    "alloy wheels": r"alloy wheel",
    "roof rails/rack": r"roof rail|roof rack",
    "parking sensors": r"parking sensor|park assist|parksense",
    "cruise control": r"cruise control",
}


def hit(patterns, items):
    """True only if a feature is asserted, not denied.

    qwen writes entries like "Cloth upholstery - leather not standard on this
    trim". A plain substring search finds "leather" there and reports the
    opposite of what the sentence says, which is how a base-trim Highlander got
    flagged as having leather seats. Match per item and drop negated ones.
    """
    neg = re.compile(
        r"\bnot\b|\bno\b|\bnone\b|\bnever\b|\bwithout\b|\bexcept\b|\brather than\b|"
        r"\binstead of\b|\bunavailable\b|\bnot available\b|\bdo not\b|\bdoes not\b|"
        r"\bn/a\b|\black(?:s|ing)?\b|\boptional\b|\bwas available\b|\bverify\b|"
        r"\bconfirm\b|\bmay have\b|\bif equipped\b")
    rx = re.compile(patterns, re.I)
    # Denials that sit immediately BEFORE the feature: "no third row", "without
    # leather". Checked against the few words preceding the match.
    pre = re.compile(r"\b(no|not|never|without|lacks?|lacking|excluding|minus)\s+(\w+\s+){0,3}$",
                     re.I)
    for item in items:
        m = rx.search(item)
        if not m:
            continue
        # A denial applying to THIS feature either precedes it ("no third row")
        # or follows it ("heated seats were optional, not standard"). A denial
        # about a DIFFERENT feature sits past a delimiter ("touchscreen radio;
        # navigation not included"), so bound the window at the nearest ones.
        before = re.split(r"[;()\u2014]| - ", item[:m.start()])[-1]
        tail = re.split(r"[;()\u2014]| - ", item[m.start():])[0]
        if pre.search(before):
            continue
        if not neg.search(tail.lower()):
            return True
    return False


print("Legend:  VIN=government fact   TRIM=factory spec (recall)   PHOTO=visible in 2+ photos")
print()

for v in inv:
    vid = v["id"]
    t = trim.get(vid, {})
    p = photo.get(vid, {})
    n = vin.get(vid, {})

    title = f"{v['year']} {v['make']} {v['model']} {v.get('trim','')}".strip()
    print("=" * 74)
    print(f"{title}   ${v['price']:,}   [trim confidence: {t.get('confidence','?')}]")

    std = t.get("standard", [])
    opt = t.get("optional", [])
    pc = p.get("confirmed", [])
    pk = p.get("seen_once_check_these", [])
    eq = n.get("equipment", [])

    publish, verify = [], []
    for label, pat in KEY.items():
        in_std = hit(pat, std)
        in_opt = hit(pat, opt)
        in_pho = hit(pat, pc)
        in_chk = hit(pat, pk)
        in_vin = hit(pat, eq)

        srcs = []
        if in_vin:
            srcs.append("VIN")
        if in_std:
            srcs.append("TRIM")
        if in_pho:
            srcs.append("PHOTO")

        if len(srcs) >= 2:
            publish.append(f"{label} [{'+'.join(srcs)}]")
        elif in_pho:
            publish.append(f"{label} [PHOTO only]")
        elif in_std:
            verify.append(f"{label} [TRIM says standard, no photo]")
        elif in_opt and (in_chk or in_pho):
            verify.append(f"{label} [optional, maybe seen]")

    print("  PUBLISH (2+ sources or seen):")
    for x in publish:
        print(f"     + {x}")
    if not publish:
        print("     (none)")
    print("  VERIFY ON THE LOT:")
    for x in verify:
        print(f"     ? {x}")
    if not verify:
        print("     (none)")
    if t.get("notes"):
        print(f"  qwen note: {t['notes'][:150]}")
