"""Generate favicon set into data/icons/ (build_site.py copies them into docs/)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path("/home/john/wholesale-brokers/data/icons")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAVY, BLUE, WHITE = (11, 14, 19), (28, 105, 212), (255, 255, 255)

def draw(size, safe=False):
    S = 1024
    img = Image.new("RGB", (S, S), NAVY)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 420 if not safe else 380)
    bb = d.textbbox((0, 0), "WB", font=f)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    x, y = (S - w) / 2 - bb[0], (S - h) / 2 - bb[1] - 40
    d.text((x, y), "WB", font=f, fill=WHITE)
    bar_w = w
    d.rectangle([(S - bar_w) / 2, y + bb[1] + h + 70, (S + bar_w) / 2, y + bb[1] + h + 70 + 70], fill=BLUE)
    return img.resize((size, size), Image.LANCZOS)

OUT.mkdir(parents=True, exist_ok=True)
draw(48).save(OUT / "favicon-48.png")
draw(180).save(OUT / "apple-touch-icon.png")
draw(192).save(OUT / "icon-192.png")
draw(512).save(OUT / "icon-512.png")
draw(256).save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
print("icons written:", sorted(p.name for p in OUT.iterdir()))
