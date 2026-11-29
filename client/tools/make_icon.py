"""Génère assets/jarvis.ico (boule lumineuse) — utilisé par build.ps1."""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

out = Path(sys.argv[1] if len(sys.argv) > 1 else "assets/jarvis.ico")
out.parent.mkdir(parents=True, exist_ok=True)
S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(glow)
d.ellipse((38, 38, S - 38, S - 38), fill=(34, 211, 238, 200))
glow = glow.filter(ImageFilter.GaussianBlur(22))
img.alpha_composite(glow)

core = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(core)
for i in range(70, 0, -1):
    t = i / 70
    r = int(255 * (1 - t) + 30 * t)
    g = int(255 * (1 - t) + 160 * t)
    b = int(255 * (1 - t) + 255 * t)
    rad = 18 + 62 * t
    d.ellipse((S / 2 - rad, S / 2 - rad, S / 2 + rad, S / 2 + rad), fill=(r, g, b, 255))
img.alpha_composite(core)

ring = ImageDraw.Draw(img)
for k in range(3):
    a0 = k * 120 + 15
    ring.arc((14, 14, S - 14, S - 14), a0, a0 + 80, fill=(34, 211, 238, 255), width=9)
for k in range(24):
    a = math.radians(k * 15)
    x, y = S / 2 + math.cos(a) * 104, S / 2 + math.sin(a) * 104
    ring.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(150, 230, 255, 220))

img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(out.with_suffix(".png"))
print("Icône générée :", out)
