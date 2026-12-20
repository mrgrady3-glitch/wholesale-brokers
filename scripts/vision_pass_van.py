#!/usr/bin/env python3
"""Vision pass for ONE vehicle folder that is not yet in inventory.json.

Reuses detect_features.ask_photo (closed vocabulary, JSON reply). Writes
data/van_vision_draft.json: per-photo reads plus 2+ sighting aggregation.
  python3 scripts/vision_pass_van.py <photo_dir>
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import detect_features as d

pdir = sys.argv[1]
photos = sorted(p for p in (d.PHOTOS / pdir).glob("*.jpg"))
seen, maybe, per = {}, {}, {}
for p in photos:
    try:
        r = d.ask_photo(p, timeout=600)
    except Exception as e:
        r = {"visible": [], "uncertain": [], "note": "", "_error": str(e)}
    per[p.name] = r
    for f in r.get("visible", []):
        if f in d.VOCAB: seen[f] = seen.get(f, 0) + 1
    for f in r.get("uncertain", []):
        if f in d.VOCAB: maybe[f] = maybe.get(f, 0) + 1
    print(p.name, r.get("visible"), "|", r.get("note"), flush=True)
out = {"photo_dir": pdir, "photo_count": len(photos),
       "confirmed_2plus": sorted(f for f, n in seen.items() if n >= 2),
       "seen_once": sorted(f for f, n in seen.items() if n == 1),
       "uncertain": sorted(maybe), "per_photo": per}
(d.ROOT / "data" / "van_vision_draft.json").write_text(json.dumps(out, indent=1))
print("DONE", out["confirmed_2plus"], out["seen_once"])
