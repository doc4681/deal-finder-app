"""Generates the Deal Finder app icon (1024x1024, opaque PNG) with Pillow.
Original artwork: a white price tag with a magnifier on a blue-green gradient.
Usage: python3 tools/make_app_icon.py   (needs: pip install pillow)"""
import json
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024
K = 4  # supersampling for smooth edges
OUT = Path(__file__).resolve().parent.parent / "ios/DealFinder/Resources/Assets.xcassets/AppIcon.appiconset"


def gradient(size, top, bottom):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x * 0.35 + y * 0.65) / size  # diagonal
            px[x, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return img


def main():
    n = S * K
    img = gradient(n // 8, (24, 190, 160), (28, 80, 200)).resize((n, n), Image.BILINEAR)
    d = ImageDraw.Draw(img)
    u = n / 100  # 1 unit = 1% of canvas

    # price tag: rotated rounded body with a hole, drawn on its own layer
    layer = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([22 * u, 36 * u, 70 * u, 70 * u], radius=6 * u, fill=(255, 255, 255, 255))
    ld.polygon([(26 * u, 37.5 * u), (10 * u, 53 * u), (26 * u, 68.5 * u)], fill=(255, 255, 255, 255))
    ld.ellipse([15.5 * u, 49.5 * u, 22.5 * u, 56.5 * u], fill=(30, 110, 200, 255))
    # "CHF-less" neutral price bars on the tag
    ld.rounded_rectangle([32 * u, 45 * u, 62 * u, 50 * u], radius=2.5 * u, fill=(28, 80, 200, 255))
    ld.rounded_rectangle([32 * u, 56 * u, 52 * u, 61 * u], radius=2.5 * u, fill=(24, 190, 160, 255))
    layer = layer.rotate(-18, resample=Image.BICUBIC, center=(46 * u, 53 * u))
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 70), mask=layer.split()[3])
    img.paste(shadow, (int(0.8 * u), int(1.6 * u)), shadow)
    img.paste(layer, (0, 0), layer)

    # magnifier (the "finder")
    cx, cy, r = 66 * u, 40 * u, 17 * u
    w = int(5.5 * u)
    d.ellipse([86 * u - 3.5 * u, 60 * u - 3.5 * u, 86 * u + 3.5 * u, 60 * u + 3.5 * u], fill=(255, 214, 64))
    d.line([(cx + r * 0.72, cy + r * 0.72), (86 * u, 60 * u)], fill=(255, 214, 64), width=int(7 * u))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 214, 64), width=w, fill=(36, 130, 205))
    # check mark inside the lens
    d.line([(cx - 8 * u, cy + 0.5 * u), (cx - 2 * u, cy + 6.5 * u), (cx + 8.5 * u, cy - 6 * u)],
           fill=(255, 255, 255), width=int(4.6 * u), joint="curve")

    img = img.resize((S, S), Image.LANCZOS).convert("RGB")  # opaque, as App Store requires
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / "icon-1024.png")
    (OUT / "Contents.json").write_text(json.dumps({
        "images": [{"filename": "icon-1024.png", "idiom": "universal",
                    "platform": "ios", "size": "1024x1024"}],
        "info": {"author": "xcode", "version": 1}}, indent=2) + "\n")
    (OUT.parent / "Contents.json").write_text(json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n")


if __name__ == "__main__":
    main()
