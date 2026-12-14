#!/usr/bin/env python3
"""Resize listing photos for the web.

The source photos are 4284x5712 iPhone originals, 2-4 MB each - 27 MB for one
vehicle page. That is unusable on a phone plan and Google's page-speed signals
punish it. This makes a web copy at 1600px max, quality 82, which is still
larger than any phone screen shows.

Originals are never modified; output goes to <site>/photos/.

  python3 scripts/optimize_photos.py            # all vehicles
  python3 scripts/optimize_photos.py --force    # redo even if up to date
"""
import subprocess
import sys
from pathlib import Path

SRC_ROOT = Path.home() / "Pictures" / "cars"
MAX_DIM = 1600
QUALITY = 82
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}

# Both sites consume the same photo set.
DESTS = [
    Path("/home/john/wholesale-brokers/site/photos"),
    Path("/home/john/car-marketplace/site/photos"),
]


def have_ffmpeg():
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except Exception:
        return False


def resize(src: Path, dst: Path) -> bool:
    """Scale down to MAX_DIM on the long edge. Returns True on success."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(src),
        # only shrink, never upscale; keep aspect ratio; even dimensions
        "-vf", f"scale='min({MAX_DIM},iw)':'min({MAX_DIM},ih)'"
               f":force_original_aspect_ratio=decrease",
        "-q:v", str(int((100 - QUALITY) / 100 * 31) or 2),
        str(dst),
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        print(f"    FAILED {src.name}: {r.stderr.decode()[:120]}", file=sys.stderr)
        return False
    return True


def main():
    force = "--force" in sys.argv
    if not have_ffmpeg():
        sys.exit("ffmpeg not found - cannot resize. Install it or skip optimization.")

    vehicle_dirs = sorted(d for d in SRC_ROOT.iterdir()
                          if d.is_dir() and not d.name.startswith("_"))
    done = skipped = failed = 0
    before = after = 0

    for vd in vehicle_dirs:
        photos = sorted(p for p in vd.iterdir()
                        if p.suffix.lower() in IMG_EXT and not p.name.startswith("."))
        if not photos:
            continue
        print(f"{vd.name}: {len(photos)} photos")
        for p in photos:
            for dest_root in DESTS:
                out = dest_root / vd.name / p.name
                if out.exists() and not force and out.stat().st_mtime >= p.stat().st_mtime:
                    skipped += 1
                    continue
                before += p.stat().st_size
                if resize(p, out):
                    after += out.stat().st_size
                    done += 1
                else:
                    failed += 1

    print(f"\nResized {done}, skipped {skipped} (already current), failed {failed}")
    if before:
        print(f"  {before/1048576:.0f} MB -> {after/1048576:.0f} MB "
              f"({100 - after/before*100:.0f}% smaller)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
