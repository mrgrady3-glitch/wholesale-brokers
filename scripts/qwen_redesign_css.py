#!/usr/bin/env python3
"""Ask local qwen4 (PAX llama.cpp, OpenAI-compatible) to restyle the site CSS in the BMW design language.

Writes the candidate to data/redesign_css_draft.css (never to the live build).
Verification + publishing are separate steps (see README / review script).
"""
import json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "http://127.0.0.1:8081/v1/chat/completions"

src = (ROOT / "scripts" / "build_site.py").read_text()
m = re.search(r'^CSS = """\n(.*?)\n"""', src, re.S | re.M)
current_css = m.group(1).replace("\\\\2713", "\\2713") if m else ""
bmw = (Path.home() / ".hermes/skills/creative/popular-web-designs/templates/bmw.md").read_text()
# keep only the design rules, drop the Hermes implementation notes block
bmw = bmw.split("## 1. Visual Theme", 1)[-1]

CLASSES = """Markup that the CSS must style (DO NOT rename or add classes; the HTML is fixed):
Homepage:  a.skip, header.site > .wrap > p.eyebrow, h1, p.tagline, p.blurb, ul.facts > li > strong, a.btn, a.btn.alt
           main#main.wrap > section.panel.trust > h2 + ul.trust-list > li
           h2 ("Used vehicle inventory"), ul.grid > li.card > (a > img) + div.body > h3.vname > a, p.price, p.meta, p > a.btn
           section.panel#faq > h2, h3, p
           footer.wrap > p
Vehicle page: nav.crumbs, div.vehicle-head > h1, p.price, p.sub; div.gallery > figure > img + figcaption;
           section.panel > h2 + table.spec (th/td) ; ul.features > li ; section.contact or div.contact > p
           section.related > h2 + ul.grid > li.card (same card markup, smaller images)
           .lightbox (fixed overlay; .open shows it) > button.lb-close + img
Utility: .muted, .nophoto, .wrap (max-width container)
"""

SPEC = f"""You are a senior front-end designer. Rewrite the stylesheet for a used-car dealership website
(Wholesale Brokers Group, Fort Pierce FL) so it feels like BMW's website: showroom drama, precision, restraint.

DESIGN SYSTEM TO FOLLOW (BMW):
{bmw}

PROJECT-SPECIFIC DECISIONS (these override the BMW notes where they conflict):
- Font: 'DM Sans' (already loaded via <link>) with system-ui fallback. Allowed weights 300, 400, 700 only.
- The header.site block is the DARK hero: near-black (#0b0e13 to #151a22 gradient is fine), white text,
  h1 uppercase weight 300 at clamp(2rem, 5vw, 3.75rem), tagline in BMW blue-tinted light (#7fb2ff is OK on dark for contrast),
  .btn primary = solid #1c69d4 with white text, .btn.alt = transparent with 1px white border. Hero padding generous.
- Everything BELOW the hero is a WHITE (#fff) page with #262626 text, #757575 muted text. Body background white.
- ZERO border-radius everywhere (including cards, buttons, images, lightbox image).
- Vehicle cards: white, 1px solid #e5e5e5 border, no shadow, image height 240px object-fit:cover (NOT aspect-ratio),
  price in #262626 weight 700 (blue is only for interactive things), hover: border-color #1c69d4.
- Card button .btn inside cards: full-width, sharp, blue; keep tap target >= 44px.
- .panel.trust: light grey (#f4f4f4) panel with a 4px left border #1c69d4; checkmark list items.
- #faq: clean list with thin dividers, h3 weight 700.
- table.spec: th muted grey, 1px #e5e5e5 row dividers.
- footer: dark (#0b0e13), light grey text, full width.
- Focus states: 2px solid #0653b6 outline with 2px offset on a, button. Keep .skip link working.
- Keep link colour #1c69d4 on white, underline on hover.
- Must look right at 390px wide (single column cards, hero text readable, no horizontal scroll) and 1440px wide.
- Remove the animated body::before background entirely (white page now). Keep prefers-reduced-motion safe (no animation needed).
- Keep these functional rules from the current CSS: .gallery img uses fixed height + object-fit:cover + cursor:zoom-in;
  .lightbox is hidden unless .open (display:flex); .skip is off-screen until focused.
- Contrast must meet WCAG AA (4.5:1 for body text).
- The CSS check-mark must be written as content:"\\2713" (single backslash, plain CSS).

{CLASSES}

CURRENT CSS (for the functional rules and class coverage; restyle it, do not copy its look):
{current_css}

OUTPUT: ONLY the complete new CSS inside a single ```css fenced block. No prose before or after. No @import, no external URLs.
"""

body = {
    "model": "qwen4-35b-a3b-abliterated",
    "messages": [{"role": "user", "content": SPEC}],
    "max_tokens": 24000,
    "temperature": 0.4,
}
req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=900) as r:
    resp = json.load(r)
choice = resp["choices"][0]
msg = choice["message"]
content = msg.get("content") or ""
print("finish_reason:", choice.get("finish_reason"), "| content chars:", len(content),
      "| reasoning chars:", len(msg.get("reasoning_content") or ""), file=sys.stderr)
if choice.get("finish_reason") == "length" and not content.strip():
    sys.exit("reasoning starvation: empty content")
fence = re.search(r"```css\s*\n(.*?)(?:```|$)", content, re.S)
css = fence.group(1).strip() if fence else ""
if len(css) < 2000:
    (ROOT / "data" / "redesign_css_draft.rejected.txt").write_text(content)
    sys.exit("rejected: no usable css fence (%d chars); raw saved" % len(css))
(ROOT / "data" / "redesign_css_draft.css").write_text(css + "\n")
print("wrote data/redesign_css_draft.css", len(css), "chars")
