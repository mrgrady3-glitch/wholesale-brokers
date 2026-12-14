# Wholesale Brokers Group — dealership website

Static site for Wholesale Brokers Group, an independent used car dealership at
3953 S US 1 Highway, Fort Pierce, FL.

Live site: https://mrgrady3-glitch.github.io/wholesale-brokers/

## How it works

`data/` holds the source of truth. `scripts/build_site.py` reads it, copies the
photos, and writes `site/` — a plain static site with one real HTML page per
vehicle, schema.org `Car` markup, a sitemap and robots.txt, so search engines can
index every car individually.

```
data/inventory.json   the vehicles (price, VIN, specs, features, description)
data/dealer.json      name, address, phone, hours
data/site_url.txt     the live domain, used for canonical URLs and the sitemap
~/Pictures/cars/      source photos, one folder per vehicle
site/                 generated output — do not hand-edit, it gets overwritten
```

## Adding or changing a vehicle

1. Put the photos in `~/Pictures/cars/<vehicle-folder>/` (exterior first, then interior).
2. Add an entry to `data/inventory.json` with a matching `photo_dir`.
3. Shrink the photos for the web, then rebuild and publish:

```bash
python3 scripts/optimize_photos.py     # 4000px iPhone originals -> 1600px, ~90% smaller
python3 scripts/build_site.py          # regenerate the site
git add -A && git commit -m "Add 2015 Whatever" && git push
```

GitHub Pages republishes within about a minute.

## Feature verification

Listing a feature the car does not have is misrepresentation, so features are
cross-checked before publishing, never guessed:

```bash
python3 scripts/decode_vins.py        # NHTSA vPIC: engine, drivetrain, hp, seats
python3 scripts/detect_features.py    # local vision pass over the car's own photos
python3 scripts/trim_specs.py         # factory trim specs
python3 scripts/finalize_features.py  # merge into a publishable list
python3 scripts/factcheck.py          # refuses impossible claims
python3 scripts/publish_features.py   # writes into inventory.json (blocked if factcheck fails)
```

`factcheck.py` catches engine displacement that disagrees with the VIN, equipment
that did not exist in that model year, and body-style impossibilities such as a
third row in a two-door coupe.

## Custom domain

Put the domain in `site/CNAME` and `data/site_url.txt`, then rebuild. At the
registrar, point the apex at GitHub Pages:

```
A     @    185.199.108.153
A     @    185.199.109.153
A     @    185.199.110.153
A     @    185.199.111.153
CNAME www  mrgrady3-glitch.github.io
```
