#!/usr/bin/env python3
"""Have qwen4 DRAFT the inventory record for the 2009 Ford E-350 van; gate it; then apply.

  python3 scripts/qwen_add_van.py          # draft -> data/van_record_draft.json + gate report
  python3 scripts/qwen_add_van.py --apply  # insert the gated draft into data/inventory.json
"""
import json, pathlib, re, sys, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
URL, MODEL = "http://127.0.0.1:8081/v1/chat/completions", "qwen4-35b-a3b-abliterated"
DRAFT = ROOT / "data" / "van_record_draft.json"
INV = ROOT / "data" / "inventory.json"
HYPE = re.compile(r"\b(best|#1|unbeatable|lowest price|cheapest|guaranteed|perfect|flawless|like new|mint|immaculate|bargain|steal)\b", re.I)

PROMPT = """You are drafting ONE vehicle record for a used-car dealership website (Wholesale Brokers Group, Fort Pierce FL).
A feature listed on a car that does not have it is misrepresentation by a licensed dealer. Sort every claim by its source.

SOURCE 1 - NHTSA VIN decode of 1FBNE31L79DA24629, clean decode, check digit correct (FACTUAL):
  Model year 2009, Make Ford, Model E-350, Series Econoline, Body class Van, Engine 5.4L 8-cylinder, Fuel gasoline, Drive type 4x2 (rear-wheel drive), GVWR Class 2G 8,001-9,000 lb, built Avon Lake OH. Trim and transmission NOT decoded.
SOURCE 2 - supplied by the lot (AUTHORITATIVE for these three only):
  price $11,000; mileage 117,000; a NEW rear roof-mounted A/C unit was installed.
SOURCE 3 - reviewed photos (GROUND TRUTH for what is visible, 21 photos):
  burgundy/maroon exterior; gray interior; multiple rows of bench seats; roof-mounted A/C unit visible inside on the ceiling and a condenser fan on the roof; black steel wheels. Rear plate holder is empty.
SOURCE 4 - an automated vision model (UNRELIABLE, candidates only; it contradicted itself on seat material):
  "leather seats" once, "cloth seats" once, "tinted windows", "roof rack", "tow hitch".

RULES:
- "features" may contain ONLY items supported by source 1, 2 or 3. Source 4 alone goes in "verify_in_person".
- Never state seat material, seating capacity, transmission, trim, tow rating, working A/C, power options, radio or Bluetooth as fact.
- "verify_in_person" must include: seat material, seating capacity, transmission, whether the A/C blows cold, tow hitch / tow rating, and any other source-4 claim.
- Description: 1-2 plain factual sentences using the confirmed facts, ending with "Financing available." No hype words.
- Use exactly the keys shown.

Reply with ONLY a JSON object:
{"year":2009,"make":"Ford","model":"E-350","trim":"","body":"Passenger van","price":11000,"mileage":117000,"vin":"1FBNE31L79DA24629","engine":"","transmission":"","exterior":"","interior":"","fuel":"","drivetrain":"","features":[],"description":"","verify_in_person":[],"remaining_features_count":0}
Set remaining_features_count to the number of entries in your features list."""

def ask():
    body = {"model": MODEL, "max_tokens": 8000, "messages": [{"role": "user", "content": PROMPT}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read())
    c = d["choices"][0]
    txt = c["message"].get("content") or ""
    if c["finish_reason"] == "length" and not txt.strip():
        raise RuntimeError("reasoning starvation: empty content")
    m, n = txt.find("{"), txt.rfind("}")
    return json.loads(txt[m:n + 1])

def gate(r):
    bad = []
    feats = r.get("features", [])
    if r.get("remaining_features_count") != len(feats): bad.append("model's own count != actual features")
    blob = " ".join(feats + [r.get("description", "")]).lower()
    for term in ("leather", "cloth", "vinyl", "tow", "hitch", "rack", "tint", "bluetooth", "navigation", "passenger capacity", "12-passenger", "15-passenger", "automatic", "cold", "blows"):
        if term in blob: bad.append(f"unsupported claim in published text: {term}")
    if HYPE.search(blob): bad.append("hype word")
    if "financing available" not in r.get("description", "").lower(): bad.append("missing 'financing available'")
    if r.get("vin") != "1FBNE31L79DA24629": bad.append("vin changed")
    if (r.get("price"), r.get("mileage"), r.get("year")) != (11000, 117000, 2009): bad.append("price/mileage/year changed")
    if not any("a/c" in f.lower() for f in feats): bad.append("A/C missing from features")
    need = ["seat material", "seating capacity", "transmission", "a/c", "tow"]
    vp = " ".join(r.get("verify_in_person", [])).lower()
    for k in need:
        if k not in vp: bad.append(f"verify list missing: {k}")
    return bad

if "--apply" in sys.argv:
    r = json.loads(DRAFT.read_text())
    bad = gate(r)
    if bad: sys.exit("REFUSING to apply: " + "; ".join(bad))
    inv = json.loads(INV.read_text())
    if any(v["id"] == "wb-2009-ford-e350" for v in inv): sys.exit("already present")
    rec = {"id": "wb-2009-ford-e350", "year": 2009, "make": "Ford", "model": "E-350", "trim": r["trim"],
           "body": "Passenger van", "price": 11000, "mileage": 117000, "vin": r["vin"], "engine": r["engine"],
           "transmission": "", "exterior": r["exterior"], "interior": r["interior"], "fuel": r["fuel"],
           "features": [f for f in r["features"] if "avon lake" not in f.lower()], "photo_dir": "2009-ford-e350-passenger-van",
           "description": r["description"], "_verify_in_person": r["verify_in_person"],
           "_source_notes": "VIN decoded by NHTSA vPIC (clean decode, check digit valid): 2009 Ford E-350 Econoline, 5.4L V8 gasoline, 4x2. Price, mileage and new rear roof A/C supplied by the lot. 21 photos IMG_9357-9378 (IMG_9366 not received). Vision-model reads (leather/cloth seats, roof rack, tow hitch, tinted windows) were contradictory or unconfirmed on review and are NOT published."}
    for k, want in (("price", 11000), ("mileage", 117000), ("vin", "1FBNE31L79DA24629"), ("year", 2009)):
        if rec.get(k) != want: sys.exit(f"REFUSING: built record has {k}={rec.get(k)!r}, expected {want!r}")
    for k in ("engine", "features", "description", "_verify_in_person", "photo_dir"):
        if not rec.get(k): sys.exit(f"REFUSING: built record is missing {k}")
    inv.append(rec); INV.write_text(json.dumps(inv, indent=1, ensure_ascii=False) + "\n")
    print("applied; inventory now", len(inv)); sys.exit(0)

for attempt in range(4):
    try:
        r = ask(); break
    except Exception as e:
        print("attempt", attempt, "failed:", e)
else:
    sys.exit("UNAUDITED: model unavailable")
DRAFT.write_text(json.dumps(r, indent=1))
print(json.dumps(r, indent=1)); bad = gate(r)
print("GATE:", "PASS" if not bad else bad)
