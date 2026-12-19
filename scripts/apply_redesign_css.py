#!/usr/bin/env python3
"""Install data/redesign_css_draft.css as the site stylesheet in build_site.py.

Separate from generation on purpose: the draft is reviewed first, then this applies it.
Also ensures build_head() loads DM Sans and uses the dark theme-color.
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
target = ROOT / "scripts" / "build_site.py"
css = (ROOT / "data" / "redesign_css_draft.css").read_text().strip()
if len(css) < 2000 or "border-radius" not in css:
    sys.exit("draft css looks wrong; refusing")

# The CSS lives inside a plain (non-raw) Python triple-quoted string:
# a CSS backslash escape needs a doubled backslash there, and any literal triple quote must not appear.
assert '"""' not in css
py_css = css.replace("\\", "\\\\")

src = target.read_text()
new_src, n = re.subn(r'^CSS = """\n.*?\n"""', lambda m: 'CSS = """\n' + py_css + '\n"""', src, count=1, flags=re.S | re.M)
if n != 1:
    sys.exit("CSS block not found")

FONT = ('        \'<link rel="preconnect" href="https://fonts.googleapis.com">\',\n'
        '        \'<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\',\n'
        '        \'<link href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,700&display=swap" rel="stylesheet">\',\n')
if "fonts.googleapis.com" not in new_src:
    new_src = new_src.replace('        "<style>" + CSS + "</style>",', FONT + '        "<style>" + CSS + "</style>",', 1)
new_src = new_src.replace('content="#0E1A26"', 'content="#0b0e13"')
target.write_text(new_src)
print("applied; CSS chars:", len(css), "| font link present:", "fonts.googleapis.com" in new_src)
