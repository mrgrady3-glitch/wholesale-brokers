#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Static website generator for a used car dealership.

Reads (already on disk, never invented here):
    /home/john/wholesale-brokers/data/inventory.json   (JSON array of vehicles)
    /home/john/wholesale-brokers/data/dealer.json      (JSON object with dealer info)
    /home/john/Pictures/cars/<photo_dir>/*            (source photos)

Writes:
    /home/john/wholesale-brokers/site/index.html
    /home/john/wholesale-brokers/site/vehicle/<id>.html
    /home/john/wholesale-brokers/site/photos/<photo_dir>/*
    /home/john/wholesale-brokers/site/sitemap.xml
    /home/john/wholesale-brokers/site/robots.txt

Standard library only: html, json, pathlib, shutil, sys, datetime.
"""

import html
import json
import shutil
import sys
from datetime import date
from pathlib import Path

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

DATA_DIR = Path("/home/john/wholesale-brokers/data")
# GitHub Pages only serves from the repo root or /docs, so the generated site
# lives in docs/. Everything here is regenerated - never hand-edit it.
SITE_DIR = Path("/home/john/wholesale-brokers/docs")
PHOTO_ROOT = Path("/home/john/Pictures/cars")

# Read the live domain from data/site_url.txt so the domain can change without
# editing code; falls back to the registered domain.
_SITE_URL_FILE = Path("/home/john/wholesale-brokers/data/site_url.txt")
BASE_URL = (_SITE_URL_FILE.read_text().strip().rstrip("/")
            if _SITE_URL_FILE.exists() else "https://wholesalebrokersgroup.com")

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")

# --------------------------------------------------------------------------
# Small text / escaping helpers
# --------------------------------------------------------------------------

_UNRESERVED = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789-_.~"
)


def esc(value):
    """Escape any user supplied text for use in HTML (text nodes AND attributes)."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def clean(value):
    """Collapse whitespace, return '' for None."""
    if value is None:
        return ""
    return " ".join(str(value).split())


def truncate(text, limit=160):
    text = clean(text)
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut + "..."


def url_quote(text):
    """Percent-encode for URLs, without pulling in urllib."""
    out = []
    for byte in str(text).encode("utf-8"):
        ch = chr(byte)
        if ch in _UNRESERVED:
            out.append(ch)
        else:
            out.append("%%%02X" % byte)
    return "".join(out)


def money(value):
    try:
        return "${:,}".format(int(value))
    except (TypeError, ValueError):
        return "Call for price"


def miles(value):
    if value is None or value == "":
        return ""
    try:
        return "{:,}".format(int(value))
    except (TypeError, ValueError):
        return ""


def tel_href(phone):
    raw = clean(phone)
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not digits:
        return ""
    if raw.startswith("+"):
        return "tel:+" + digits
    return "tel:" + digits


def slugify(value, fallback):
    """Make a safe file name / URL slug out of an id."""
    raw = "".join(
        ch if (ch.isalnum() or ch in "-_.") else "-" for ch in str(value or "")
    )
    slug = "-".join(raw.split("-"))
    while ".." in slug:
        slug = slug.replace("..", ".")
    return slug.strip("-.") or fallback


def safe_part(part):
    """Make a single path component safe (no traversal, no NULs)."""
    p = str(part).replace("\x00", "").strip().strip("/")
    while ".." in p:
        p = p.replace("..", ".")
    return p


def json_ld_script(obj):
    """Serialize a dict as a <script type="application/ld+json"> block."""
    payload = json.dumps(obj, indent=2, ensure_ascii=False)
    payload = payload.replace("</", "<\\/")
    return (
        '<script type="application/ld+json">\n'
        + payload
        + "\n</script>"
    )


# --------------------------------------------------------------------------
# Input loading
# --------------------------------------------------------------------------


def load_json_array(path):
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        sys.exit("ERROR: required input file not found: " + str(path))
    except PermissionError as exc:
        sys.exit("ERROR: cannot read " + str(path) + ": " + str(exc))
    except json.JSONDecodeError as exc:
        sys.exit("ERROR: invalid JSON in " + str(path) + ": " + str(exc))
    if not isinstance(data, list):
        sys.exit("ERROR: " + str(path) + " must contain a JSON array.")
    return [row for row in data if isinstance(row, dict)]


def load_json_object(path):
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        sys.exit("ERROR: required input file not found: " + str(path))
    except PermissionError as exc:
        sys.exit("ERROR: cannot read " + str(path) + ": " + str(exc))
    except json.JSONDecodeError as exc:
        sys.exit("ERROR: invalid JSON in " + str(path) + ": " + str(exc))
    if not isinstance(data, dict):
        sys.exit("ERROR: " + str(path) + " must contain a JSON object.")
    return data


# --------------------------------------------------------------------------
# Photo handling
# --------------------------------------------------------------------------


def photo_parts(photo_dir):
    """Split a photo_dir string into safe relative path components."""
    raw = clean(photo_dir).replace("\\", "/").strip("/")
    parts = [safe_part(part) for part in raw.split("/")]
    parts = [part for part in parts if part.strip(" /.") != ""]
    if not parts:
        parts = ["misc"]
    return parts


def list_source_photos(src_dir):
    if not src_dir.is_dir():
        return []
    found = []
    for entry in sorted(src_dir.iterdir(), key=lambda item: item.name.lower()):
        if entry.name.startswith("."):
            continue
        if not entry.is_file():
            continue
        if entry.suffix.lower() not in IMAGE_EXTS:
            continue
        found.append(entry)
    return found


def copy_photo_dir(photo_dir, dest_photos_root):
    """Copy one vehicle's photo folder; return relative posix paths copied.

    Prefers an already-optimized web copy sitting in the destination over the
    multi-megabyte original in ~/Pictures/cars. scripts/optimize_photos.py
    writes 1600px copies straight into site/photos/; blindly re-copying the
    originals here would silently undo that on every build (measured: 41 MB
    of web copies replaced by 222 MB of phone originals), so a destination
    file that is NEWER than its source is treated as the optimized version
    and left alone.
    """
    parts = photo_parts(photo_dir)
    src_dir = PHOTO_ROOT.joinpath(*parts)
    dst_dir = dest_photos_root.joinpath(*parts)
    files = list_source_photos(src_dir)
    if not files:
        return []
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in files:
        target = dst_dir / source.name
        if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
            # Optimized copy is current - keep it.
            copied.append(source.name)
            continue
        shutil.copy2(str(source), str(target))
        copied.append(source.name)
    return ["/".join(parts + [name]) for name in copied]


# --------------------------------------------------------------------------
# Vehicle model
# --------------------------------------------------------------------------


def prepare_vehicle(item, relative_photos):
    data = item if isinstance(item, dict) else {}
    year = clean(data.get("year"))
    make = clean(data.get("make"))
    model = clean(data.get("model"))
    trim = clean(data.get("trim"))
    name = " ".join(part for part in (year, make, model, trim) if part)
    if not name:
        name = "Used vehicle"
    return {
        "data": data,
        "name": name,
        "year": year,
        "make": make,
        "model": model,
        "trim": trim,
        "slug": slugify(data.get("id"), "vehicle"),
        "photos": relative_photos,
    }


def vehicle_label(vehicle, dealer):
    city = clean(dealer.get("city"))
    state = clean(dealer.get("state"))
    label = vehicle["name"]
    if city and state:
        label += " in " + city + ", " + state
    return label


def absolute_photo(rel_path):
    return BASE_URL + "/photos/" + "/".join(
        url_quote(segment) for segment in rel_path.split("/")
    )


def relative_photo(rel_path, prefix):
    # prefix is "" on the homepage and "../" on vehicle pages. Concatenating
    # prefix + "/photos/" yields "/photos/..." at the root, which resolves to the
    # DOMAIN root - breaking every image when the site is served from a subpath
    # such as /wholesale-brokers/ on GitHub Pages. Keep the path relative.
    return (prefix or "") + "photos/" + "/".join(
        url_quote(segment) for segment in rel_path.split("/")
    )


def full_address(dealer):
    pieces = [
        clean(dealer.get("address")),
        clean(dealer.get("city")),
        clean(dealer.get("state")),
        clean(dealer.get("zip")),
    ]
    return ", ".join(piece for piece in pieces if piece)


def maps_url(dealer):
    query = url_quote(full_address(dealer))
    return "https://www.google.com/maps/search/?api=1&query=" + query


def postal_address_obj(dealer):
    addr = {"@type": "PostalAddress", "@context": "https://schema.org"}
    street = clean(dealer.get("address"))
    city = clean(dealer.get("city"))
    state = clean(dealer.get("state"))
    zipcode = clean(dealer.get("zip"))
    if street:
        addr["streetAddress"] = street
    if city:
        addr["addressLocality"] = city
    if state:
        addr["addressRegion"] = state
    if zipcode:
        addr["postalCode"] = zipcode
    addr["addressCountry"] = "US"
    return addr


def opening_hours_value(dealer):
    hours = dealer.get("hours")
    if isinstance(hours, (list, tuple)):
        values = [clean(entry) for entry in hours if clean(entry)]
        if values:
            return values
        return "By appointment"
    return clean(hours) or "By appointment"


def opening_hours_spec(dealer):
    """Structured openingHoursSpecification for schema.org, preferred over the
    flat 'openingHours' string because Google can only reliably render an
    'Open now' badge and per-day hours from the structured form."""
    spec = dealer.get("hours_spec")
    if not isinstance(spec, list) or not spec:
        return None
    out = []
    for entry in spec:
        if not isinstance(entry, dict):
            continue
        days = entry.get("days")
        opens = clean(entry.get("opens"))
        closes = clean(entry.get("closes"))
        if not days or not opens or not closes:
            continue
        out.append({
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["https://schema.org/" + d for d in days],
            "opens": opens,
            "closes": closes,
        })
    return out or None


def phone_text(dealer):
    return clean(dealer.get("phone"))


# --------------------------------------------------------------------------
# Reusable HTML fragments
# --------------------------------------------------------------------------

CSS = """
/* ============================================================
   Wholesale Brokers Group — Fort Pierce, FL
   Showroom design system: dark hero, white page, zero radius.
   ============================================================ */

:root{
  color-scheme: light;

  /* Brand tokens */
  --ink: #262626;
  --muted: #757575;
  --silver: #bbbbbb;
  --line: #e5e5e5;
  --surface: #ffffff;
  --surface-alt: #f4f4f4;
  --highlight: #1c69d4;
  --focus: #0653b6;
  --dark: #0b0e13;
  --dark-2: #151a22;
  --on-dark: #ffffff;
  --on-dark-muted: #c3ccd8;
  --on-dark-accent: #7fb2ff;

  --font: 'DM Sans', system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
  --wrap: 1200px;
}

*,*::before,*::after{ box-sizing:border-box; }

html{ -webkit-text-size-adjust:100%; }

body{
  margin:0;
  background:#ffffff;
  color:var(--ink);
  font-family:var(--font);
  font-weight:400;
  font-size:1rem;
  line-height:1.5;
  -webkit-font-smoothing:antialiased;
  overflow-x:hidden;
}

img{ max-width:100%; }

/* ---------- Layout ---------- */
.wrap{
  max-width:var(--wrap);
  margin:0 auto;
  padding:0 1rem;
  width:100%;
}

/* ---------- Skip link ---------- */
.skip{
  position:absolute;
  left:-9999px;
  top:0;
  z-index:100;
  background:var(--highlight);
  color:#ffffff;
  padding:.75rem 1.25rem;
  font-weight:700;
  text-decoration:none;
  border-radius:0;
}
.skip:focus{ left:0; }

/* ---------- Links & focus ---------- */
a{
  color:var(--highlight);
  text-decoration:none;
  border-radius:0;
}
a:hover,
a:focus{ text-decoration:underline; }

a:focus-visible,
button:focus-visible,
a:focus,
button:focus{
  outline:2px solid var(--focus);
  outline-offset:2px;
}

/* ============================================================
   HERO — header.site
   ============================================================ */
header.site{
  background:linear-gradient(160deg, #0b0e13 0%, #151a22 100%);
  color:var(--on-dark);
  border-bottom:1px solid #232a35;
  padding:clamp(3rem, 8vw, 6rem) 0 clamp(3rem, 7vw, 5.5rem);
}
header.site .wrap{ padding-top:0; padding-bottom:0; }
header.site.compact{ padding:1.25rem 0 1.5rem; }
header.site.compact .eyebrow{ margin:0 0 .35rem; }
header.site.compact h1{ font-size:clamp(1.25rem, 3vw, 1.75rem); margin:0 0 .75rem; }

header.site .eyebrow{
  margin:0 0 1rem;
  font-size:.8125rem;
  font-weight:700;
  letter-spacing:.16em;
  text-transform:uppercase;
  color:var(--on-dark-muted);
}

header.site h1{
  margin:0 0 1rem;
  font-size:clamp(2rem, 5vw, 3.75rem);
  font-weight:300;
  line-height:1.15;
  letter-spacing:.01em;
  text-transform:uppercase;
  color:var(--on-dark);
  max-width:22ch;
}

header.site .tagline{
  margin:0 0 1.25rem;
  font-size:clamp(1.0625rem, 2vw, 1.375rem);
  font-weight:400;
  line-height:1.3;
  color:var(--on-dark-accent);
  max-width:52ch;
}

header.site .blurb{
  margin:0 0 1.75rem;
  color:#dfe5ec;
  line-height:1.3;
  max-width:62ch;
}

header.site .facts{
  list-style:none;
  margin:0 0 2rem;
  padding:0;
  display:grid;
  gap:.5rem;
  color:#dfe5ec;
  font-size:.9375rem;
  line-height:1.3;
}
header.site .facts strong{
  color:var(--on-dark);
  font-weight:700;
  margin-right:.4rem;
}

header.site a:not(.btn){ color:var(--on-dark-accent); }

/* ---------- Buttons ---------- */
.btn{
  display:inline-flex;
  align-items:center;
  justify-content:center;
  min-height:44px;
  padding:.75rem 1.5rem;
  margin:.35rem .5rem .35rem 0;
  background:var(--highlight);
  color:#ffffff;
  border:1px solid var(--highlight);
  border-radius:0;
  font-family:var(--font);
  font-size:1rem;
  font-weight:700;
  line-height:1.2;
  text-align:center;
  cursor:pointer;
}
.btn:hover,
.btn:focus{
  background:#0653b6;
  border-color:#0653b6;
  color:#ffffff;
  text-decoration:none;
}

.btn.alt{
  background:transparent;
  color:#ffffff;
  border:1px solid #ffffff;
}
.btn.alt:hover,
.btn.alt:focus{
  background:#ffffff;
  color:#0b0e13;
  border-color:#ffffff;
}

/* ============================================================
   Headings
   ============================================================ */
h2{
  margin:0 0 1rem;
  font-size:clamp(1.5rem, 3vw, 2rem);
  font-weight:400;
  line-height:1.3;
  letter-spacing:.005em;
  color:var(--ink);
}

h3{ color:var(--ink); }

.muted{ color:var(--muted); }

/* ============================================================
   Panels
   ============================================================ */
.panel{
  background:var(--surface);
  border:1px solid var(--line);
  border-radius:0;
  padding:clamp(1.25rem, 3vw, 2rem);
  margin:2rem 0;
}

.panel.trust{
  background:var(--surface-alt);
  border:1px solid var(--surface-alt);
  border-left:4px solid var(--highlight);
}

.trust-list{
  list-style:none;
  margin:.5rem 0 0;
  padding:0;
  display:grid;
  gap:.75rem;
}
@media (min-width:700px){
  .trust-list{ grid-template-columns:repeat(2, 1fr); gap:.75rem 2rem; }
}
.trust-list li{
  position:relative;
  padding-left:1.6rem;
  line-height:1.3;
}
.trust-list li::before{
  content:"\\2713";
  position:absolute;
  left:0;
  top:0;
  color:var(--highlight);
  font-weight:700;
}

/* ============================================================
   Vehicle grid & cards
   ============================================================ */
.grid{
  list-style:none;
  margin:0 0 2rem;
  padding:0;
  display:grid;
  gap:1rem;
  grid-template-columns:1fr;
}
@media (min-width:640px){ .grid{ grid-template-columns:repeat(2, 1fr); } }
@media (min-width:960px){ .grid{ grid-template-columns:repeat(3, 1fr); } }

.card{
  background:#ffffff;
  border:1px solid var(--line);
  border-radius:0;
  overflow:hidden;
  display:flex;
  flex-direction:column;
}
.card:hover,
.card:focus-within{ border-color:var(--highlight); }

.card img{
  width:100%;
  height:240px;
  object-fit:cover;
  display:block;
  background:var(--surface-alt);
  border-radius:0;
}

.card .body{
  padding:1rem 1.25rem 1.25rem;
  display:flex;
  flex-direction:column;
  gap:.35rem;
  flex:1 1 auto;
}

.vname{
  margin:0;
  font-size:1.0625rem;
  font-weight:700;
  line-height:1.3;
}
.vname a{ color:var(--ink); }
.vname a:hover,
.vname a:focus{ color:var(--highlight); text-decoration:underline; }

.price{
  margin:.15rem 0 0;
  font-size:1.375rem;
  font-weight:700;
  line-height:1.2;
  color:var(--ink);
}

.meta{
  margin:.1rem 0 .75rem;
  color:var(--muted);
  font-size:.9375rem;
  line-height:1.3;
}

.card .btn{
  width:100%;
  margin:.25rem 0 0;
  margin-top:auto;
}
.card .body > .btn,
.card .body > p > .btn{
  width:100%;
  margin-top:auto;
}
.card .body > p{ margin:0; }
.card .body > p > .btn{ margin-top:.5rem; }

.nophoto{
  height:240px;
  display:flex;
  align-items:center;
  justify-content:center;
  background:var(--surface-alt);
  color:var(--muted);
  font-size:.9375rem;
  border-radius:0;
}

/* ============================================================
   FAQ
   ============================================================ */
#faq{ padding-top:.5rem; }
#faq h3{
  margin:0;
  padding:1.1rem 0 .35rem;
  font-size:1.0625rem;
  font-weight:700;
  line-height:1.3;
  border-top:1px solid var(--line);
}
#faq h3:first-of-type{ border-top:none; padding-top:.25rem; }
#faq p{
  margin:0 0 1.1rem;
  padding-bottom:.35rem;
  color:var(--muted);
  line-height:1.3;
  border-bottom:1px solid var(--line);
}
#faq p:last-of-type{ border-bottom:none; }

/* ============================================================
   Vehicle page
   ============================================================ */
.crumbs{
  margin:1.25rem 0 0;
  font-size:.9375rem;
  color:var(--muted);
  line-height:1.3;
}
.crumbs a{ color:var(--highlight); }

.vehicle-head{ margin:1rem 0 1.5rem; }
.vehicle-head h1{
  margin:0 0 .5rem;
  font-size:clamp(1.75rem, 4vw, 2.75rem);
  font-weight:300;
  line-height:1.2;
  text-transform:uppercase;
  letter-spacing:.01em;
  color:var(--ink);
}
.vehicle-head .price{
  margin:0 0 .35rem;
  font-size:clamp(1.375rem, 3vw, 1.75rem);
  font-weight:700;
  color:var(--ink);
}
.sub{
  margin:.25rem 0 0;
  color:var(--muted);
  line-height:1.3;
}

/* Gallery */
.gallery{
  display:grid;
  gap:1rem;
  grid-template-columns:1fr;
  margin:1.5rem 0 2rem;
}
@media (min-width:700px){ .gallery{ grid-template-columns:repeat(2, 1fr); } }
.gallery figure{ margin:0; }
.gallery img{
  width:100%;
  height:260px;
  object-fit:cover;
  display:block;
  background:var(--surface-alt);
  border:1px solid var(--line);
  border-radius:0;
  cursor:zoom-in;
}
.gallery figcaption{
  margin-top:.4rem;
  color:var(--muted);
  font-size:.8125rem;
  line-height:1.3;
}

/* Spec table */
table.spec{
  width:100%;
  border-collapse:collapse;
  margin-top:.5rem;
}
table.spec th,
table.spec td{
  padding:.7rem .6rem;
  border-bottom:1px solid var(--line);
  text-align:left;
  vertical-align:top;
  line-height:1.3;
}
table.spec th{
  width:42%;
  color:var(--muted);
  font-weight:400;
}
table.spec td{ color:var(--ink); font-weight:400; }
table.spec tr:last-child th,
table.spec tr:last-child td{ border-bottom:none; }

/* Features */
ul.features{
  margin:.5rem 0 0;
  padding-left:1.15rem;
  columns:1;
}
@media (min-width:700px){ ul.features{ columns:2; column-gap:2.5rem; } }
ul.features li{
  margin-bottom:.4rem;
  break-inside:avoid;
  line-height:1.3;
}

/* Contact */
.contact{
  background:var(--surface-alt);
  border:1px solid var(--surface-alt);
  border-left:4px solid var(--highlight);
  border-radius:0;
  padding:clamp(1.25rem, 3vw, 2rem);
  margin:2rem 0;
}
.contact p{ margin:.35rem 0; line-height:1.3; }
.contact p:first-child{ margin-top:0; }
.contact p:last-child{ margin-bottom:0; }

/* Related */
.related{ margin:2.5rem 0 0; }
.related h2{ margin-bottom:1rem; }
.related .card img{ height:180px; }

/* ============================================================
   Lightbox
   ============================================================ */
.lightbox{
  position:fixed;
  inset:0;
  z-index:50;
  display:none;
  align-items:center;
  justify-content:center;
  padding:2rem;
  background:rgba(6,9,13,.94);
  cursor:zoom-out;
}
.lightbox.open{ display:flex; }
.lightbox img{
  max-width:100%;
  max-height:100%;
  border-radius:0;
  display:block;
}
.lightbox .lb-close{
  position:absolute;
  top:.75rem;
  right:1rem;
  min-width:44px;
  min-height:44px;
  background:none;
  border:none;
  border-radius:0;
  color:#ffffff;
  font-family:var(--font);
  font-size:2rem;
  line-height:1;
  cursor:pointer;
  padding:.25rem .6rem;
}
.lightbox .lb-close:hover,
.lightbox .lb-close:focus{ color:var(--on-dark-accent); }

/* ============================================================
   Footer
   ============================================================ */
footer.wrap{
  margin-top:3.5rem;
  margin-inline:0;
  /* full-bleed dark band: the element itself spans the viewport width,
     so nothing is painted outside its own box; content stays centered at 1200px */
  max-width:none;
  width:100%;
  padding-block:2rem 2.5rem;
  padding-inline:max(1rem, calc((100% - 1200px) / 2));
  background:#0b0e13;
  color:var(--silver);
  font-size:.875rem;
  line-height:1.4;
}
footer p{ margin:.3rem 0; }
footer a{ color:var(--on-dark-accent); }
footer a:hover,
footer a:focus{ color:#ffffff; }

/* ============================================================
   Motion safety
   ============================================================ */
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{
    animation:none !important;
    transition:none !important;
    scroll-behavior:auto !important;
  }
}
"""

LIGHTBOX_SCRIPT = """
<div class="lightbox" id="lightbox" role="dialog" aria-modal="true" aria-label="Enlarged photo">
<button class="lb-close" id="lightbox-close" aria-label="Close enlarged photo">&times;</button>
<img id="lightbox-img" src="" alt="">
</div>
<script>
(function(){
  var lb = document.getElementById('lightbox');
  var lbImg = document.getElementById('lightbox-img');
  if (!lb || !lbImg) return;
  function open(src, alt){
    lbImg.src = src;
    lbImg.alt = alt || '';
    lb.classList.add('open');
  }
  function close(){
    lb.classList.remove('open');
    lbImg.src = '';
  }
  document.querySelectorAll('.gallery img').forEach(function(img){
    img.addEventListener('click', function(){ open(img.currentSrc || img.src, img.alt); });
  });
  document.getElementById('lightbox-close').addEventListener('click', close);
  lb.addEventListener('click', function(ev){ if (ev.target === lb) close(); });
  document.addEventListener('keydown', function(ev){ if (ev.key === 'Escape') close(); });
})();
</script>
"""


def build_head(dealer, title, description, canonical, og_image, ld_block=""):
    dealer_name = clean(dealer.get("name")) or "Used Car Dealership"
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="theme-color" content="#0b0e13">',
        '<link rel="icon" href="' + BASE_URL + '/favicon.ico" sizes="any">',
        '<link rel="icon" type="image/png" sizes="48x48" href="' + BASE_URL + '/favicon-48.png">',
        '<link rel="icon" type="image/png" sizes="192x192" href="' + BASE_URL + '/icon-192.png">',
        '<link rel="apple-touch-icon" href="' + BASE_URL + '/apple-touch-icon.png">',
        '<meta name="google-site-verification" content="rz25MMuuNS0i7xakCNbos1RfxarJMqF5UcghBoDJLlE" />',
        "<title>" + esc(title) + "</title>",
        '<meta name="description" content="' + esc(description) + '">',
        '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">',
        '<link rel="canonical" href="' + esc(canonical) + '">',
        '<meta property="og:site_name" content="' + esc(dealer_name) + '">',
        '<meta property="og:type" content="website">',
        '<meta property="og:title" content="' + esc(title) + '">',
        '<meta property="og:description" content="' + esc(description) + '">',
        '<meta property="og:url" content="' + esc(canonical) + '">',
        '<meta property="og:image" content="' + esc(og_image) + '">',
        '<meta property="og:image:alt" content="' + esc(title) + '">',
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,700&display=swap" rel="stylesheet">',
        "<style>" + CSS + "</style>",
    ]
    if ld_block:
        lines.append(ld_block)
    lines.append("</head>")
    return "\n".join(lines)


def build_footer(dealer):
    dealer_name = clean(dealer.get("name"))
    addr = full_address(dealer)
    today = date.today().isoformat()
    lines = [
        '<footer class="wrap">',
        "<p><strong>" + esc(dealer_name) + "</strong> &mdash; " + esc(addr) + "</p>",
    ]
    hours = clean(dealer.get("hours"))
    if hours:
        lines.append("<p>Hours: " + esc(hours) + "</p>")
    lines.append("<p>Generated " + esc(today) + ". All vehicles sold as-is, where-is.</p>")
    lines.append("</footer>")
    return "\n".join(lines)


def build_header_block(dealer, home_prefix):
    dealer_name = clean(dealer.get("name"))
    blurb = clean(dealer.get("blurb"))
    addr = full_address(dealer)
    hours = clean(dealer.get("hours"))
    phone = phone_text(dealer)
    call = tel_href(dealer.get("phone"))
    directions = maps_url(dealer)

    compact = bool(home_prefix)
    lines = [
        '<a class="skip" href="#main">Skip to inventory</a>',
        '<header class="site' + (' compact' if compact else '') + '"><div class="wrap">',
    ]
    if home_prefix:
        lines.append(
            '<p class="eyebrow"><a href="'
            + home_prefix
            + 'index.html">'
            + esc(dealer_name)
            + " &mdash; used cars</a></p>"
        )
    else:
        lines.append('<p class="eyebrow">Used car inventory</p>')
    lines.append("<h1>" + esc(dealer_name) + "</h1>")
    tagline = clean(dealer.get("tagline"))
    if tagline and not compact:
        lines.append('<p class="tagline">' + esc(tagline) + "</p>")
    if blurb and not compact:
        lines.append('<p class="blurb">' + esc(blurb) + "</p>")
    facts = ['<ul class="facts">']
    if phone:
        if call:
            facts.append(
                "<li><strong>Phone:</strong> <a href=\""
                + esc(call)
                + "\">"
                + esc(phone)
                + "</a></li>"
            )
        else:
            facts.append("<li><strong>Phone:</strong> " + esc(phone) + "</li>")
    if addr:
        facts.append(
            '<li><strong>Address:</strong> '
            + esc(addr)
            + ' &mdash; <a href="'
            + esc(directions)
            + '" rel="noopener">directions</a></li>'
        )
    if hours:
        facts.append("<li><strong>Hours:</strong> " + esc(hours) + "</li>")
    facts.append("</ul>")
    if not compact:
        lines.extend(facts)
    if call:
        lines.append('<a class="btn" href="' + esc(call) + '">Call ' + esc(phone) + "</a>")
    lines.append('<a class="btn alt" href="' + esc(directions) + '" rel="noopener">Get directions</a>')
    lines.append("</div></header>")
    return "\n".join(lines)


def spec_table_html(rows):
    lines = ['<table class="spec">', "<tbody>"]
    for label, value in rows:
        text_value = clean(value)
        if not text_value:
            continue
        lines.append(
            "<tr><th scope=\"row\">" + esc(label) + "</th><td>" + esc(text_value) + "</td></tr>"
        )
    lines.append("</tbody>")
    lines.append("</table>")
    return "\n".join(lines)


def features_html(features):
    if not isinstance(features, list):
        return '<p class="muted">No additional equipment listed.</p>'
    items = []
    for entry in features:
        text_value = clean(entry)
        if text_value:
            items.append("<li>" + esc(text_value) + "</li>")
    if not items:
        return '<p class="muted">No additional equipment listed.</p>'
    return '<ul class="features">' + "".join(items) + "</ul>"


def contact_block_html(dealer):
    phone = phone_text(dealer)
    call = tel_href(dealer.get("phone"))
    addr = full_address(dealer)
    hours = clean(dealer.get("hours"))
    dealer_name = clean(dealer.get("name"))
    salesperson = clean(dealer.get("salesperson"))
    lines = [
        '<section class="contact" id="contact">',
        "<h2>Buy this vehicle &mdash; contact " + esc(dealer_name) + "</h2>",
    ]
    if salesperson:
        lines.append("<p>Salesperson: <strong>" + esc(salesperson) + "</strong></p>")
    if phone and call:
        lines.append('<p>Phone: <a href="' + esc(call) + '">' + esc(phone) + "</a></p>")
    elif phone:
        lines.append("<p>Phone: " + esc(phone) + "</p>")
    if addr:
        lines.append(
            '<p>Address: '
            + esc(addr)
            + ' &mdash; <a href="'
            + esc(maps_url(dealer))
            + '" rel="noopener">Get Google Maps directions</a></p>'
        )
    if hours:
        lines.append("<p>Hours: " + esc(hours) + "</p>")
    lines.append('<p><a class="btn" href="tel:' + esc(phone) + '">Call now</a></p>')
    lines.append("</section>")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Structured data
# --------------------------------------------------------------------------


def dealer_ld(dealer, canonical, image):
    obj = {
        "@context": "https://schema.org",
        "@type": "AutoDealer",
        "name": clean(dealer.get("name")) or "Used Car Dealership",
        "url": canonical,
        "address": postal_address_obj(dealer),
        "openingHours": opening_hours_value(dealer),
    }
    spec = opening_hours_spec(dealer)
    if spec:
        obj["openingHoursSpecification"] = spec
    phone = phone_text(dealer)
    if phone:
        obj["telephone"] = phone
    salesperson = clean(dealer.get("salesperson"))
    if salesperson:
        obj["employee"] = {"@type": "Person", "name": salesperson}
    if image:
        obj["image"] = [image]
    return json_ld_script(obj)


def faq_ld(faq_items):
    """FAQPage structured data - lets Google show FAQ entries directly in
    search results as an expandable rich snippet."""
    if not faq_items:
        return ""
    entities = []
    for item in faq_items:
        if not isinstance(item, dict):
            continue
        q = clean(item.get("q"))
        a = clean(item.get("a"))
        if not q or not a:
            continue
        entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    if not entities:
        return ""
    obj = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities}
    return json_ld_script(obj)


def car_ld(vehicle, dealer, canonical, images):
    data = vehicle["data"]
    name = vehicle_label(vehicle, dealer)
    obj = {
        "@context": "https://schema.org",
        "@type": "Car",
        "name": name,
        "url": canonical,
        "brand": {"@type": "Brand", "name": vehicle["make"] or vehicle["name"]},
        "model": vehicle["model"] or vehicle["name"],
        "vehicleIdentificationNumber": clean(data.get("vin")),
        "modelDate": int(vehicle["year"]) if vehicle["year"].isdigit() else vehicle["year"],
        "bodyType": clean(data.get("body")),
        "color": clean(data.get("exterior")),
        "description": truncate(clean(data.get("description")) or name, 200),
    }
    obj["vehicleIdentificationNumber"] = obj["vehicleIdentificationNumber"] or clean(data.get("id"))
    odometer = miles(data.get("mileage"))
    if odometer:
        obj["mileageFromOdometer"] = {
            "@type": "QuantitativeValue",
            "value": int(odometer.replace(",", "")),
            "unitCode": "SMI",
        }
    if images:
        obj["image"] = images
    try:
        price_value = int(data.get("price"))
    except (TypeError, ValueError):
        price_value = None
    seller = {
        "@type": "AutoDealer",
        "name": clean(dealer.get("name")) or "Used Car Dealership",
        "address": postal_address_obj(dealer),
    }
    phone = phone_text(dealer)
    if phone:
        seller["telephone"] = phone
    offer = {
        "@type": "Offer",
        "price": price_value,
        "priceCurrency": "USD",
        "availability": "https://schema.org/InStock",
        "itemCondition": "https://schema.org/UsedCondition",
        "url": canonical,
        "seller": seller,
    }
    if price_value is None:
        offer.pop("price")
    obj["offers"] = offer
    return json_ld_script(obj)


# --------------------------------------------------------------------------
# Page builders
# --------------------------------------------------------------------------


def build_index_page(dealer, vehicles, placeholder_url):
    dealer_name = clean(dealer.get("name")) or "Used Car Dealership"
    city = clean(dealer.get("city"))
    state = clean(dealer.get("state"))
    blurb = clean(dealer.get("blurb"))
    phone = phone_text(dealer)
    canonical = BASE_URL + "/"
    first_image = vehicles[0]["photos"][0] if vehicles and vehicles[0]["photos"] else placeholder_url
    first_image_url = (
        absolute_photo(first_image) if vehicles and vehicles[0]["photos"] else placeholder_url
    )

    place = city + ", " + state if city and state else "your area"
    meta_desc = clean(dealer.get("meta_description"))
    if meta_desc:
        description = truncate(meta_desc, 165)
    elif blurb:
        description = truncate(blurb, 165)
    else:
        desc_bits = ["Shop " + str(len(vehicles)) + " used vehicles in " + place +
                     " at " + dealer_name + "."]
        if phone:
            desc_bits.append("Call " + phone + ".")
        description = truncate(" ".join(desc_bits), 165)

    ld = dealer_ld(dealer, canonical, first_image_url)
    faq_items = dealer.get("faq")
    faq_schema = faq_ld(faq_items) if isinstance(faq_items, list) else ""
    if faq_schema:
        ld = ld + "\n" + faq_schema

    out = [
        build_head(dealer, dealer_name + " | Used Cars in " + place, description,
                   canonical, first_image_url, ld),
        "<body>",
        build_header_block(dealer, ""),
        '<main id="main" class="wrap">',
    ]

    trust_headline = clean(dealer.get("trust_headline"))
    trust_bullets = dealer.get("trust_bullets")
    if trust_headline and isinstance(trust_bullets, list) and trust_bullets:
        out.append('<section class="panel trust">')
        out.append("<h2>" + esc(trust_headline) + "</h2>")
        out.append('<ul class="trust-list">')
        for bullet in trust_bullets:
            bullet = clean(bullet)
            if bullet:
                out.append("<li>" + esc(bullet) + "</li>")
        out.append("</ul>")
        out.append("</section>")

    out.append("<h2>Used vehicle inventory (" + str(len(vehicles)) + " available)</h2>")
    if not vehicles:
        out.append('<p class="muted">Inventory is being updated. Please call for availability.</p>')
    out.append('<ul class="grid">')
    for vehicle in vehicles:
        out.append(render_vehicle_card(vehicle, dealer))
    out.append("</ul>")

    if isinstance(faq_items, list) and faq_items:
        out.append('<section class="panel" id="faq">')
        out.append("<h2>Frequently asked questions</h2>")
        for item in faq_items:
            if not isinstance(item, dict):
                continue
            q = clean(item.get("q"))
            a = clean(item.get("a"))
            if not q or not a:
                continue
            out.append("<h3>" + esc(q) + "</h3>")
            out.append("<p>" + esc(a) + "</p>")
        out.append("</section>")

    out.append("</main>")
    out.append(build_footer(dealer))
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out)


def render_vehicle_card(vehicle, dealer, prefix=""):
    data = vehicle["data"]
    city = clean(dealer.get("city"))
    state = clean(dealer.get("state"))
    place = city + ", " + state if city and state else ""
    slug = vehicle["slug"]
    link = prefix + "vehicle/" + slug + ".html"
    odometer = miles(data.get("mileage"))
    meta_bits = []
    if odometer:
        meta_bits.append(odometer + " miles")
    body = clean(data.get("body"))
    if body:
        meta_bits.append(body)
    exterior = clean(data.get("exterior"))
    if exterior:
        meta_bits.append(exterior)

    lines = ['<li class="card">']
    if vehicle["photos"]:
        rel = relative_photo(vehicle["photos"][0], prefix)
        alt = (
            vehicle["name"]
            + " photo 1 of "
            + str(len(vehicle["photos"]))
            + " at "
            + (clean(dealer.get("name")) or "used car dealership")
            + (", " + place if place else "")
        )
        lines.append(
            '<a href="'
            + esc(link)
            + '" tabindex="-1" aria-hidden="true"><img src="'
            + esc(rel)
            + '" alt="'
            + esc(alt)
            + '" loading="lazy" decoding="async" width="800" height="600"></a>'
        )
    else:
        lines.append('<div class="nophoto">Photo coming soon</div>')
    lines.append('<div class="body">')
    lines.append('<h3 class="vname"><a href="' + esc(link) + '">' + esc(vehicle["name"]) + "</a></h3>")
    lines.append('<p class="price">' + esc(money(data.get("price"))) + "</p>")
    if meta_bits:
        lines.append('<p class="meta">' + esc(" | ".join(meta_bits)) + "</p>")
    else:
        lines.append('<p class="meta">&nbsp;</p>')
    lines.append(
        '<p style="margin:.5rem 0 0"><a class="btn" href="'
        + esc(link)
        + '">View photos &amp; details</a></p>'
    )
    lines.append("</div>")
    lines.append("</li>")
    return "\n".join(lines)


def build_vehicle_page(vehicle, dealer, placeholder_url, all_vehicles=None):
    data = vehicle["data"]
    dealer_name = clean(dealer.get("name")) or "Used Car Dealership"
    city = clean(dealer.get("city"))
    state = clean(dealer.get("state"))
    place = city + ", " + state if city and state else ""
    slug = vehicle["slug"]
    canonical = BASE_URL + "/vehicle/" + url_quote(slug) + ".html"
    prefix = "../"

    odometer = miles(data.get("mileage"))
    price = money(data.get("price"))
    vin = clean(data.get("vin"))

    sub_bits = []
    if odometer:
        sub_bits.append(odometer + " miles")
    if vin:
        sub_bits.append("VIN " + vin)
    body = clean(data.get("body"))
    if body:
        sub_bits.append(body + " body")
    sub_bits.append("Used")

    desc_bits = [
        vehicle["name"] + " for sale" + (" in " + place if place else "") + " at " + dealer_name + ".",
        price,
    ]
    if odometer:
        desc_bits.append(odometer + " miles.")
    features = data.get("features")
    if isinstance(features, list) and features:
        desc_bits.append("Includes " + ", ".join(clean(f) for f in features[:3] if clean(f)) + ".")
    description = truncate(" ".join(desc_bits), 165)

    title = vehicle["name"] + (" in " + place if place else "") + " - " + price + " | " + dealer_name

    if vehicle["photos"]:
        og_image = absolute_photo(vehicle["photos"][0])
    else:
        og_image = placeholder_url

    ld = car_ld(vehicle, dealer, canonical, [absolute_photo(p) for p in vehicle["photos"]])

    out = [
        build_head(dealer, title, description, canonical, og_image, ld),
        "<body>",
        build_header_block(dealer, prefix),
        '<main id="main" class="wrap">',
        '<nav class="crumbs"><a href="' + prefix + 'index.html">&larr; Back to all inventory</a></nav>',
        '<div class="vehicle-head">',
        "<h1>" + esc(vehicle["name"]) + "</h1>",
        '<p class="price">' + esc(price) + "</p>",
        '<p class="sub">' + esc(" | ".join(sub_bits)) + "</p>",
        "</div>",
    ]

    if vehicle["photos"]:
        out.append('<div class="gallery">')
        total = len(vehicle["photos"])
        for index, rel in enumerate(vehicle["photos"], start=1):
            alt = (
                vehicle["name"]
                + " photo "
                + str(index)
                + " of "
                + str(total)
                + " at "
                + dealer_name
                + (", " + place if place else "")
            )
            loading = "eager" if index == 1 else "lazy"
            out.append("<figure>")
            out.append(
                '<img src="'
                + esc(relative_photo(rel, prefix))
                + '" alt="'
                + esc(alt)
                + '" loading="'
                + loading
                + '" decoding="async" width="800" height="600">'
            )
            out.append("<figcaption>" + esc(alt) + "</figcaption>")
            out.append("</figure>")
        out.append("</div>")
    else:
        out.append('<p class="muted">Photos coming soon &mdash; call for more images.</p>')

    spec_rows = [
        ("Price", price),
        ("Year", vehicle["year"]),
        ("Make", vehicle["make"]),
        ("Model", vehicle["model"]),
        ("Trim", vehicle["trim"]),
        ("Body style", clean(data.get("body"))),
        ("Mileage", (odometer + " miles") if odometer else ""),
        ("VIN", vin),
        ("Engine", clean(data.get("engine"))),
        ("Transmission", clean(data.get("transmission"))),
        ("Exterior color", clean(data.get("exterior"))),
        ("Interior", clean(data.get("interior"))),
        ("Fuel", clean(data.get("fuel"))),
        ("Condition", "Used"),
    ]
    out.append('<section class="panel">')
    out.append("<h2>Specifications</h2>")
    out.append(spec_table_html(spec_rows))
    out.append("</section>")

    out.append('<section class="panel">')
    out.append("<h2>Features &amp; equipment</h2>")
    out.append(features_html(features))
    out.append("</section>")

    description_text = clean(data.get("description"))
    if description_text:
        out.append('<section class="panel">')
        out.append("<h2>Description</h2>")
        paragraphs = [p.strip() for p in description_text.split("\n") if p.strip()]
        for paragraph in paragraphs:
            out.append("<p>" + esc(paragraph) + "</p>")
        out.append("</section>")

    if all_vehicles:
        related = [v for v in all_vehicles if v["slug"] != slug][:3]
        if related:
            out.append('<section class="related">')
            out.append("<h2>Other vehicles on the lot</h2>")
            out.append('<ul class="grid">')
            for rv in related:
                out.append(render_vehicle_card(rv, dealer, prefix="../"))
            out.append("</ul>")
            out.append("</section>")

    out.append(contact_block_html(dealer))
    out.append("</main>")
    out.append(build_footer(dealer))
    if vehicle["photos"]:
        out.append(LIGHTBOX_SCRIPT)
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out)


def build_sitemap(entries, today):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, changefreq, priority in entries:
        lines.append("  <url>")
        lines.append("    <loc>" + esc(loc) + "</loc>")
        lines.append("    <lastmod>" + esc(today) + "</lastmod>")
        lines.append("    <changefreq>" + esc(changefreq) + "</changefreq>")
        lines.append("    <priority>" + esc(priority) + "</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def build_robots():
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /data/\n"
        "\n"
        "Sitemap: " + BASE_URL + "/sitemap.xml\n"
    )


def build_llms(dealer, vehicles):
    """Plain-text summary for AI tools (llms.txt). Built from the same data as
    the pages, so a sold car drops off here the moment the site is rebuilt."""
    phone = phone_text(dealer)
    lines = [
        "# " + clean(dealer.get("name")),
        "",
        "> %s is a used car dealer at %s. It has been in business %s years. Call %s and ask for %s."
        % (clean(dealer.get("name")), full_address(dealer),
           clean(dealer.get("years_in_business")), phone, clean(dealer.get("salesperson"))),
        "",
        "- Hours: " + clean(dealer.get("hours")),
        "- Phone: " + phone,
        "- Address: " + full_address(dealer),
        "- Financing is available",
        "- All vehicles are sold as-is, where-is",
        "",
        "## Vehicles on the site now",
        "",
        "The lot changes often. Call to check that a vehicle is still there.",
        "",
    ]
    for vehicle in vehicles:
        data = vehicle["data"]
        facts = [money(data.get("price"))]
        if miles(data.get("mileage")):
            facts.append(miles(data.get("mileage")) + " miles")
        facts += [clean(data.get(k)) for k in ("body", "exterior") if clean(data.get(k))]
        lines.append("- [%s](%s/vehicle/%s.html): %s" % (
            vehicle["name"], BASE_URL, url_quote(vehicle["slug"]), ", ".join(facts)))
    lines += ["", "## Common questions", ""]
    for item in dealer.get("faq") or []:
        question, answer = clean(item.get("question") or item.get("q")), clean(item.get("answer") or item.get("a"))
        if question and answer:
            lines += ["### " + question, "", answer, ""]
    lines += ["## Links", "", "- [All vehicles](%s/): photos, prices and details" % BASE_URL]
    return "\n".join(lines) + "\n"


PLACEHOLDER_TEMPLATE = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600" '
    'role="img" aria-label="Photo coming soon">\n'
    '  <rect width="800" height="600" fill="#16293D"/>\n'
    '  <rect x="12" y="12" width="776" height="576" fill="none" stroke="#2A4560" stroke-width="2"/>\n'
    '  <text x="400" y="290" fill="#B4C4D4" font-family="sans-serif" font-size="42" '
    'text-anchor="middle">Photo coming soon</text>\n'
    '  <text x="400" y="348" fill="#B4C4D4" font-family="sans-serif" font-size="26" '
    'text-anchor="middle">{dealer}</text>\n'
    "</svg>\n"
)


# --------------------------------------------------------------------------
# File writing
# --------------------------------------------------------------------------


def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write(content)
    return path


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main():
    dealer = load_json_object(DATA_DIR / "dealer.json")
    inventory = load_json_array(DATA_DIR / "inventory.json")

    site_photos = SITE_DIR / "photos"
    site_vehicles = SITE_DIR / "vehicle"
    # Only the generated HTML is wiped and rebuilt. site/photos/ is NOT, because
    # scripts/optimize_photos.py writes its 1600px web copies there and a blanket
    # rmtree would delete them on every build, forcing copy_photo_dir to fall
    # back to the 4-5 MB phone originals (measured: 21 MB -> 222 MB). Stale
    # photos for removed vehicles are pruned after the copy pass instead.
    if site_vehicles.exists():
        shutil.rmtree(str(site_vehicles))
    site_vehicles.mkdir(parents=True, exist_ok=True)
    site_photos.mkdir(parents=True, exist_ok=True)
    SITE_DIR.mkdir(parents=True, exist_ok=True)

    # Placeholder image used when a vehicle has no photos at all (og:image, etc.)
    placeholder_url = BASE_URL + "/placeholder.svg"
    placeholder_svg = PLACEHOLDER_TEMPLATE.format(
        dealer=esc(clean(dealer.get("name")) or "Used car dealership")
    )
    write_text(SITE_DIR / "placeholder.svg", placeholder_svg)
    icons_dir = DATA_DIR / "icons"
    if icons_dir.is_dir():
        for icon in icons_dir.iterdir():
            shutil.copy2(icon, SITE_DIR / icon.name)

    vehicles = []
    photo_count = 0
    photo_missing = 0
    live_photo_dirs = set()
    for index, item in enumerate(inventory, start=1):
        relative = copy_photo_dir(item.get("photo_dir", ""), site_photos)
        photo_count += len(relative)
        if not relative:
            photo_missing += 1
        parts = photo_parts(item.get("photo_dir", ""))
        if parts:
            live_photo_dirs.add(parts[0])
        vehicles.append(prepare_vehicle(item, relative))

    # site/photos/ is no longer wiped wholesale (that destroyed the optimized
    # copies), so prune folders for vehicles that have left the inventory.
    pruned_dirs = 0
    for existing in site_photos.iterdir():
        if existing.is_dir() and existing.name not in live_photo_dirs:
            shutil.rmtree(str(existing))
            pruned_dirs += 1

    html_pages = 1
    today = date.today().isoformat()

    index_html = build_index_page(dealer, vehicles, placeholder_url)
    write_text(SITE_DIR / "index.html", index_html)

    sitemap_entries = [(BASE_URL + "/", "daily", "1.0")]

    for vehicle in vehicles:
        page = build_vehicle_page(vehicle, dealer, placeholder_url, all_vehicles=vehicles)
        write_text(site_vehicles / (vehicle["slug"] + ".html"), page)
        html_pages += 1
        sitemap_entries.append(
            (BASE_URL + "/vehicle/" + url_quote(vehicle["slug"]) + ".html", "weekly", "0.8")
        )

    write_text(SITE_DIR / "sitemap.xml", build_sitemap(sitemap_entries, today))
    write_text(SITE_DIR / "robots.txt", build_robots())
    write_text(SITE_DIR / "llms.txt", build_llms(dealer, vehicles))
    # GitHub Pages reads docs/CNAME to know which custom domain to serve. The
    # build wipes docs/, so regenerate it from the configured site URL or the
    # domain is dropped on every rebuild and the site reverts to github.io.
    _host = BASE_URL.split("//", 1)[-1].strip("/")
    if _host and "github.io" not in _host:
        write_text(SITE_DIR / "CNAME", _host + "\n")

    total_files = html_pages + 2 + len(vehicles and [] or []) + photo_count
    total_files = html_pages + 2 + photo_count

    print("=" * 62)
    print("Static site generated: " + str(SITE_DIR))
    print("=" * 62)
    print("  Vehicles rendered : %d" % len(vehicles))
    print("  HTML pages written: %d (1 homepage + %d vehicle pages)"
          % (html_pages, len(vehicles)))
    print("  Photos copied     : %d" % photo_count)
    print("  Other files       : 2 (sitemap.xml, robots.txt) + placeholder.svg")
    print("  Total files       : %d" % total_files)
    if photo_missing:
        print("  WARNING: %d vehicle(s) had no photos and use the placeholder image."
              % photo_missing)
    print("  Sitemap URLs      : %d" % len(sitemap_entries))
    print("  Base URL          : %s" % BASE_URL)
    print("Done.")


if __name__ == "__main__":
    main()
