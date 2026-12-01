#!/usr/bin/env python3
"""Make a YouTube thumbnail: dark, high-contrast picture + big title.

Usage:
    python3 make_thumbnail.py image.jpg "THE LAST BUS" out.jpg [--format short|long] [--accent "ONE OF THEM WAS MINE"]

short -> 1080x1920 (vertical, for Shorts), long -> 1280x720 (normal videos). Output JPG < 2 MB (YouTube limit).
Pick the scariest image of the story (the scare moment), not the first one.
"""
import argparse, os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fit_font(draw, text, max_w, start):
    size = start
    while size > 30:
        f = ImageFont.truetype(FONT, size)
        if max(draw.textlength(line, font=f) for line in text.split("\n")) <= max_w:
            return f
        size -= 4
    return ImageFont.truetype(FONT, size)


def wrap(title, max_words=2):
    w = title.split()
    if len(w) <= max_words:
        return title
    half = (len(w) + 1) // 2
    return " ".join(w[:half]) + "\n" + " ".join(w[half:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("title"); ap.add_argument("out")
    ap.add_argument("--format", default="short"); ap.add_argument("--accent", default="")
    a = ap.parse_args()
    W, H = (1080, 1920) if a.format == "short" else (1280, 720)

    img = cv2.imread(a.image)
    h0, w0 = img.shape[:2]
    sc = max(W / w0, H / h0)
    img = cv2.resize(img, (int(w0 * sc) + 1, int(h0 * sc) + 1), interpolation=cv2.INTER_CUBIC)
    y0 = (img.shape[0] - H) // 2; x0 = (img.shape[1] - W) // 2
    img = img[y0:y0 + H, x0:x0 + W].astype(np.float32) / 255
    # punchier: contrast curve, slight cold tint, vignette
    img = np.clip((img - 0.5) * 1.35 + 0.5, 0, 1)
    img = np.clip(img * 1.2 * np.float32([1.08, 1.0, 0.92]), 0, 1)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = 1 - 0.65 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 1.5)) ** 2)
    img = np.clip(img * np.clip(vig, 0.2, 1)[..., None], 0, 1)
    pil = Image.fromarray(cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_BGR2RGB))

    # dark band behind the title for readability
    band = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(band)
    ty = int(H * (0.10 if a.format == "short" else 0.06))
    th = int(H * (0.24 if a.format == "short" else 0.42))
    bd.rectangle([0, ty - 20, W, ty + th], fill=170)
    band = band.filter(ImageFilter.GaussianBlur(40))
    pil = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), pil, band)

    d = ImageDraw.Draw(pil)
    text = wrap(a.title.upper())
    f = fit_font(d, text, W * 0.9, 190 if a.format == "short" else 130)
    # red glow + white text with black outline
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.multiline_text((W / 2, ty + th / 2), text, font=f, fill=(255, 0, 0, 255), anchor="mm", align="center",
                      spacing=10, stroke_width=14, stroke_fill=(200, 0, 0, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    pil = Image.alpha_composite(pil.convert("RGBA"), glow)
    d = ImageDraw.Draw(pil)
    d.multiline_text((W / 2, ty + th / 2), text, font=f, fill=(255, 255, 255), anchor="mm", align="center",
                     spacing=10, stroke_width=8, stroke_fill=(0, 0, 0))
    if a.accent:
        fa = fit_font(d, a.accent.upper(), W * 0.85, 70 if a.format == "short" else 48)
        d.text((W / 2, H * (0.86 if a.format == "short" else 0.88)), a.accent.upper(), font=fa,
               fill=(255, 40, 40), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))
    pil = pil.convert("RGB")
    q = 92
    while True:
        pil.save(a.out, "JPEG", quality=q)
        if os.path.getsize(a.out) < 1_900_000 or q < 50:
            break
        q -= 8
    print("done", a.out, os.path.getsize(a.out))


if __name__ == "__main__":
    main()
