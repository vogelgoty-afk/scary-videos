#!/usr/bin/env python3
"""Animated horror effects for one still image -> silent video clip (1080x1920, 30 fps).

Usage:
    python3 fx.py image.jpg out.mp4 SECONDS EFFECTS [--seed N] [--zoom in|out] [--size 1080x1920]

EFFECTS is a comma list of: fog, rain, lightning, flicker, shake, grain, vignette, glitch, dust
Example:
    python3 fx.py bus.jpg clip.mp4 6 fog,rain,lightning,grain,vignette
"""
import argparse, subprocess
import numpy as np
import cv2

W, H, FPS = 1080, 1920, 30  # overridden by --size


def fog_texture(rng, w, h):
    # soft cloudy noise, tileable horizontally, values 0..1
    small = rng.random((h // 64 + 2, w // 64 + 2)).astype(np.float32)
    big = cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
    mid = cv2.resize(rng.random((h // 16, w // 16)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    tex = 0.7 * big + 0.3 * mid
    tex = cv2.GaussianBlur(tex, (0, 0), 25)
    tex = (tex - tex.min()) / (tex.max() - tex.min() + 1e-6)
    # stronger towards the bottom (ground fog)
    grad = np.linspace(0.35, 1.0, h, dtype=np.float32)[:, None]
    return np.clip(tex * grad, 0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("out"); ap.add_argument("seconds", type=float)
    ap.add_argument("effects"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--zoom", default="in")
    ap.add_argument("--size", default="1080x1920", help="WxH, e.g. 1920x1080 for long videos")
    a = ap.parse_args()
    global W, H
    W, H = (int(v) for v in a.size.split("x"))
    fx = set(e.strip() for e in a.effects.split(",") if e.strip())
    rng = np.random.default_rng(a.seed)
    n = int(a.seconds * FPS)

    img = cv2.imread(a.image)
    # cover-crop to 9:16 at 1.25x so we can zoom/shake without borders
    S = 1.25
    tw, th = int(W * S), int(H * S)
    h0, w0 = img.shape[:2]
    sc = max(tw / w0, th / h0)
    img = cv2.resize(img, (int(w0 * sc) + 1, int(h0 * sc) + 1), interpolation=cv2.INTER_CUBIC)
    y0 = (img.shape[0] - th) // 2; x0 = (img.shape[1] - tw) // 2
    base = img[y0:y0 + th, x0:x0 + tw].astype(np.float32)

    fogtex = fog_texture(rng, W * 2, H) if "fog" in fx else None
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = 1 - 0.75 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 1.6)) ** 2)
    vig = np.clip(vig, 0.25, 1)[..., None]

    drops = rng.random((350, 3)) * [W, H, 1] if "rain" in fx else None
    grains = [rng.normal(0, 9, (H, W, 1)).astype(np.float32) for _ in range(6)] if "grain" in fx else None
    motes = rng.random((80, 4)) * [W, H, 1, 1] if "dust" in fx else None
    strikes = sorted(rng.choice(range(int(n * 0.2), max(int(n * 0.2) + 1, n - 10)), size=min(2, max(1, n // 90)), replace=False)) if "lightning" in fx else []
    glitches = set(rng.choice(range(n), size=max(1, n // 60), replace=False).tolist()) if "glitch" in fx else set()

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / max(1, n - 1)
        z = 1.0 + 0.12 * (t if a.zoom == "in" else 1 - t)
        cw, ch = W * S / z, H * S / z
        cx, cy = tw / 2, th / 2
        if "shake" in fx:
            cx += rng.normal(0, 4); cy += rng.normal(0, 4)
        M = np.float32([[W / cw, 0, -(cx - cw / 2) * W / cw], [0, H / ch, -(cy - ch / 2) * H / ch]])
        f = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        if fogtex is not None:
            off = int(i * 2.2) % W
            fog = fogtex[:, off:off + W][..., None]
            f = f * (1 - 0.35 * fog) + 200 * 0.35 * fog
        if "flicker" in fx:
            f *= 0.88 + 0.12 * (rng.random() if rng.random() < 0.25 else 1.0)
        if drops is not None:
            ov = np.zeros((H, W), np.float32)
            drops[:, 1] = (drops[:, 1] + 55 + drops[:, 2] * 25) % H
            drops[:, 0] = (drops[:, 0] - 6) % W
            segs = [np.array([[int(x), int(y)], [int(x + 10), int(y - 50 - 20 * s)]], np.int32) for x, y, s in drops]
            cv2.polylines(ov, segs, False, 0.8, 1, cv2.LINE_AA)
            f = f + 110 * ov[..., None]
        if motes is not None:
            ov = np.zeros((H, W), np.float32)
            motes[:, 0] = (motes[:, 0] + (motes[:, 2] - 0.5) * 1.5) % W
            motes[:, 1] = (motes[:, 1] - 0.6 - motes[:, 3]) % H
            for x, y, s, _ in motes:
                cv2.circle(ov, (int(x), int(y)), 1 + int(2 * s), 1.0, -1, cv2.LINE_AA)
            f = f + 90 * cv2.GaussianBlur(ov, (0, 0), 1.5)[..., None]
        for s in strikes:
            d = i - s
            if 0 <= d < 10:
                k = [1.0, 0.3, 0.9, 0.5, 0.3, 0.2, 0.12, 0.08, 0.04, 0.02][d]
                f = f * (1 + 1.6 * k) + 90 * k
        if "vignette" in fx:
            f *= vig
        if "grain" in fx:
            f += grains[i % len(grains)]
        if i in glitches:
            g = f.copy()
            for _ in range(6):
                y = int(rng.integers(0, H - 60)); hgt = int(rng.integers(8, 60)); sh = int(rng.integers(-60, 60))
                g[y:y + hgt] = np.roll(g[y:y + hgt], sh, axis=1)
            g[..., 2] = np.roll(g[..., 2], 8, axis=1)
            f = g
        ff.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close(); ff.wait()
    print("done", a.out)


if __name__ == "__main__":
    main()
