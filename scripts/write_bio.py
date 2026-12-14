#!/usr/bin/env python3
"""qwen writes the dealership bio and a research-grounded colour palette.

Colour choice is not decoration here: e-commerce studies (Lichters et al.,
"Persuasive colours for trust in E-commerce"; Bellizzi & Hite on environmental
colour and purchase likelihood) consistently tie blue to perceived trust and
competence, while red raises arousal and tension in a purchase context. For a
used-car lot - where the buyer's main question is "can I trust this seller" -
blue-dominant with a warm accent on the price and call-to-action is the
defensible choice.

  python3 scripts/write_bio.py
Writes data/bio_draft.json
"""
import json
import pathlib
import re
import sys
import urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-a3b-abliterated"
ROOT = pathlib.Path("/home/john/wholesale-brokers")
OUT = ROOT / "data" / "bio_draft.json"

PROMPT = """Write the "About us" copy and colour palette for a used car
dealership website.

THE BUSINESS (all verified):
  Name: Wholesale Brokers Group
  Location: 3953 S US 1 Highway, Fort Pierce, Florida
  Salesperson: Jack. Phone 772-460-9150
  Hours: Mon-Sat 9am-6pm (Sat closes 4pm)
  Financing available on all vehicles
  In business over 25 years (owner's own statement)
  Current inventory: 8 vehicles, $4,995 to $11,900 - older SUVs, coupes,
  a minivan and a travel trailer. Working-family price range, not luxury.

WRITE TWO THINGS.

1. "bio" - 3 to 4 sentences of About copy.
   - Lead with the 25 years. Longevity IS the trust signal for a small lot.
   - Plain, grounded language. A local dealer talking, not a brochure.
   - No superlatives you cannot prove: no "best", "#1", "unbeatable",
     "lowest prices in Florida". Those read as hype and invite complaints.
   - Mention financing and that you can see the cars in person in Fort Pierce.
   - Short sentences. A buyer skims this in four seconds.

2. "palette" - hex colours for a dark site, chosen for a trust-first purchase.
   Research basis you must follow:
   - Blue is the strongest trust/competence cue in e-commerce colour studies.
     Make the dominant background blue-leaning, not neutral grey or black.
   - Red raises arousal and anxiety at the point of purchase. Do not use red
     for price or buttons.
   - Reserve ONE warm accent (amber/gold) for price and the call-to-action,
     so the eye lands on "call" rather than on decoration.
   - Keep text contrast high - low contrast reads as cheap and untrustworthy.
   Give: bg, surface, border, ink, dim, accent, accent_ink, good.
   For each, add a short "why" tied to the reasoning above.

Reply with ONLY this JSON:
{{"bio": "...", "tagline": "a 6-word line for under the business name",
  "palette": {{"bg": "#...", "surface": "#...", "border": "#...", "ink": "#...",
  "dim": "#...", "accent": "#...", "accent_ink": "#...", "good": "#..."}},
  "why": {{"bg": "...", "accent": "...", "overall": "..."}}}}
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
    for s in (txt[a:b + 1], re.sub(r",(\s*[}\]])", r"\1", txt[a:b + 1])):
        try:
            return json.loads(s)
        except Exception:
            continue
    return None


BANNED = ["best", "#1", "number one", "unbeatable", "lowest price",
          "cheapest", "guaranteed", "no one beats", "beat any"]

if __name__ == "__main__":
    r = parse(ask(PROMPT))
    if not r:
        sys.exit("no usable JSON from the model")

    bio = r.get("bio", "")
    found = [w for w in BANNED if w in bio.lower()]
    if found:
        print(f"WARNING: unprovable claims in bio: {found}", file=sys.stderr)

    hexes = {k: v for k, v in r.get("palette", {}).items()}
    bad = [k for k, v in hexes.items() if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))]
    if bad:
        sys.exit(f"invalid hex values for: {bad}")

    OUT.write_text(json.dumps(r, indent=1))
    print("BIO:\n ", bio)
    print("\nTAGLINE:", r.get("tagline"))
    print("\nPALETTE:")
    for k, v in hexes.items():
        print(f"  {k:11} {v}")
    print("\nWHY:")
    for k, v in (r.get("why") or {}).items():
        print(f"  {k}: {v}")
    print(f"\nWrote {OUT}")
