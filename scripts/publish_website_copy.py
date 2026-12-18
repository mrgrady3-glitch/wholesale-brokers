#!/usr/bin/env python3
"""Merge reviewed website copy (meta/faq/trust) into data/dealer.json.

Refuses to run on a draft that still contains a banned hype word (should
have been caught at draft time, this is the safety net before it reaches
the live site). Nothing auto-publishes without this explicit step.

  python3 scripts/write_website_copy.py        # draft with qwen4
  # review data/website_copy_draft.json by hand
  python3 scripts/publish_website_copy.py      # merge into dealer.json
  python3 scripts/build_site.py                 # regenerate docs/
"""
import json
import pathlib
import sys

ROOT = pathlib.Path("/home/john/wholesale-brokers")
DRAFT = ROOT / "data" / "website_copy_draft.json"
DEALER = ROOT / "data" / "dealer.json"

BANNED = ["best", "#1", "number one", "unbeatable", "lowest price",
          "cheapest", "guaranteed", "no one beats", "beat any", "top rated"]


def banned_in(text):
    low = text.lower()
    return [w for w in BANNED if w in low]


def main():
    if not DRAFT.exists():
        sys.exit(f"no draft at {DRAFT}; run write_website_copy.py first")

    draft = json.loads(DRAFT.read_text())
    flat = json.dumps(draft)
    found = banned_in(flat)
    if found:
        sys.exit(f"refusing to publish - banned hype words present: {found}")

    dealer = json.loads(DEALER.read_text())

    if "meta" in draft:
        dealer["meta_description"] = draft["meta"].get("meta_description", "")
        print("updated: meta_description")

    if "faq" in draft:
        dealer["faq"] = draft["faq"].get("faq", [])
        print(f"updated: faq ({len(dealer['faq'])} entries)")

    if "trust" in draft:
        dealer["trust_headline"] = draft["trust"].get("trust_headline", "")
        dealer["trust_bullets"] = draft["trust"].get("trust_bullets", [])
        print(f"updated: trust_headline + {len(dealer['trust_bullets'])} bullets")

    DEALER.write_text(json.dumps(dealer, indent=1))
    print(f"\nWrote {DEALER}")
    print("Now run: python3 scripts/build_site.py")


if __name__ == "__main__":
    main()
