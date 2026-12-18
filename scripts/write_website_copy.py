#!/usr/bin/env python3
"""Local-AI pipeline for website SEO/trust copy: meta description, FAQ,
and a "why buy here" trust block for the homepage.

Same pattern as write_bio.py / detect_features.py already in this repo:
  qwen4 drafts -> written to data/*_draft.json -> human reviews -> a
  separate publish step merges into dealer.json / inventory build inputs.
Nothing here touches the live site directly. Run build_site.py after
publishing to regenerate docs/.

Usage:
  python3 scripts/write_website_copy.py              # all sections
  python3 scripts/write_website_copy.py faq          # just one section
  python3 scripts/write_website_copy.py meta
  python3 scripts/write_website_copy.py trust

Writes data/website_copy_draft.json. Review it, then run
scripts/publish_website_copy.py to merge into data/dealer.json.
"""
import json
import pathlib
import re
import sys
import urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-a3b-abliterated"
ROOT = pathlib.Path("/home/john/wholesale-brokers")
OUT = ROOT / "data" / "website_copy_draft.json"

DEALER = json.loads((ROOT / "data" / "dealer.json").read_text())
INVENTORY = json.loads((ROOT / "data" / "inventory.json").read_text())

FACTS = f"""THE BUSINESS (all verified, do not invent anything beyond this):
  Name: {DEALER.get('name')}
  Address: {DEALER.get('address')}, {DEALER.get('city')}, {DEALER.get('state')} {DEALER.get('zip')}
  Phone: {DEALER.get('phone')}
  Salesperson: {DEALER.get('salesperson')}
  Hours: {DEALER.get('hours')}
  Years in business: {DEALER.get('years_in_business')}
  Financing available on all vehicles.
  Current inventory: {len(INVENTORY)} vehicles, ${min(v['price'] for v in INVENTORY):,}
  to ${max(v['price'] for v in INVENTORY):,}.
"""

BANNED = ["best", "#1", "number one", "unbeatable", "lowest price",
          "cheapest", "guaranteed", "no one beats", "beat any", "top rated"]

PROMPTS = {
    "meta": f"""{FACTS}
Write a homepage <meta name="description"> for this dealership's website,
155-160 characters, optimized for the search "used cars Fort Pierce" and
"used car dealer Fort Pierce FL". Plain, factual, no hype words (best,
#1, unbeatable, etc). Mention the city and financing.

Reply with ONLY this JSON: {{"meta_description": "..."}}
""",
    "faq": f"""{FACTS}
Write 6 FAQ entries for this dealership's website AND matching Google
Business Profile Q&A. These are the questions real used-car buyers in
Fort Pierce actually ask. Cover at minimum: financing/bad credit, hours,
whether prices are negotiable, how to see a car in person / test drive, and what makes an older, high-mileage used car from a small independent lot a reasonable buy (longevity/trust angle, not hype).

USER CORRECTION (applies to this page): Do not generate any FAQ or copy about warranties or coverage of any kind — no "warranty" question, no "sold as-is" / "no warranty" statement, and no advice urging the buyer to have their own mechanic inspect the vehicle before purchase. The warranty topic is removed entirely from the FAQ; do not replace it with a differently worded warranty or inspection note, and do not mention warranties anywhere on this sales page. Leave all other FAQ topics as they are.

Each answer: 2-3 short sentences, plain language, no unprovable claims.

Reply with ONLY this JSON:
{{"faq": [{{"q": "...", "a": "..."}}, ...]}}
""",
    "trust": f"""{FACTS}
Write a "Why buy from us" section for the homepage: a headline (5-8 words)
and 4 short trust-signal bullets (under 14 words each). Base every bullet
on the facts given - years in business, financing, local/in-person, a named
salesperson you can actually talk to. No unprovable superlatives.

Reply with ONLY this JSON:
{{"trust_headline": "...", "trust_bullets": ["...", "...", "...", "..."]}}
""",
}


def ask(prompt, max_tokens=4000):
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


def banned_in(text):
    low = text.lower()
    return [w for w in BANNED if w in low]


def run_section(name):
    raw = ask(PROMPTS[name])
    data = parse(raw)
    if not data:
        print(f"[{name}] no usable JSON from the model; raw head: {raw[:200]!r}",
              file=sys.stderr)
        return None

    flat_text = json.dumps(data)
    found = banned_in(flat_text)
    if found:
        print(f"WARNING [{name}]: unprovable claims found: {found}", file=sys.stderr)

    return data


def main():
    sections = sys.argv[1:] or list(PROMPTS.keys())
    bad = [s for s in sections if s not in PROMPTS]
    if bad:
        sys.exit(f"unknown section(s) {bad}; choices are {list(PROMPTS)}")

    draft = json.loads(OUT.read_text()) if OUT.exists() else {}
    for name in sections:
        print(f"\n--- {name} ---", flush=True)
        result = run_section(name)
        if result is None:
            continue
        draft[name] = result
        print(json.dumps(result, indent=1))

    OUT.write_text(json.dumps(draft, indent=1))
    print(f"\nWrote {OUT}")
    print("REVIEW REQUIRED before publishing. Then run:")
    print("  python3 scripts/publish_website_copy.py")


if __name__ == "__main__":
    main()
