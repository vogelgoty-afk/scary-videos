#!/usr/bin/env python3
"""Animated horror effects for one still image -> silent video clip (1080x1920, 30 fps).

Usage:
    python3 fx.py image.jpg out.mp4 SECONDS EFFECTS [--seed N] [--zoom in|out] [--size 1080x1920]

EFFECTS is a comma list of: fog, rain, lightning, flicker, shake, grain, vignette, glitch, dust,
door (a door swings open; needs --door), eyes (glowing eyes appear in the open doorway; needs --door)
--door x1,y1,x2,y2 = the closed door's rectangle in the ORIGINAL image's pixels (1080x1920 for Shorts),
hinge on the left edge unless --door-hinge right; --door-hinge split = double/bus doors that fold open to
both sides (behind them the scene seen through the glass shows, slightly brighter). The door opens between --door-start and --door-end
(fractions of the clip, default 0.2 and 0.7). Eyes fade in after the door is open.
More story animations (coordinates always in the ORIGINAL image's pixels):
  eyes     with --eyes x,y,size  (without --door): glowing eyes open in the dark at that spot
  figure   with --figure x,y,h   : a dark human silhouette slowly appears, feet at (x,y), h pixels tall
  shadow   : a dark shape rushes across the frame (no coordinates)
  blackout : the light flickers and dies at the end of the clip (no coordinates)
  breath   : the picture slowly "breathes" (pulses), unsettling (no coordinates)
  pov      with --pov x,y        : first-person walk towards that point (head bob, sway, speeding up)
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


def silhouette(h_px):
    """Soft human silhouette mask (float 0..1), height h_px, feet at bottom centre."""
    h = max(40, int(h_px)); w = int(h * 0.42)
    m = np.zeros((h, w), np.float32)
    P = lambda x, y: [int(x * w), int(y * h)]
    cv2.ellipse(m, (int(0.5 * w), int(0.075 * h)), (int(0.058 * h), int(0.068 * h)), 0, 0, 360, 1, -1, cv2.LINE_AA)
    body = np.array([P(.45, .13), P(.55, .13), P(.57, .16), P(.78, .20), P(.84, .28), P(.88, .52), P(.81, .53),
                     P(.75, .32), P(.71, .55), P(.68, .99), P(.555, .99), P(.5, .63), P(.445, .99), P(.32, .99),
                     P(.29, .55), P(.25, .32), P(.19, .53), P(.12, .52), P(.16, .28), P(.22, .20), P(.43, .16)],
                    np.int32)
    cv2.fillPoly(m, [body], 1, cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), max(1.2, h / 160))


def draw_eyes(src, cx, cy, gap, e):
    glow = np.zeros(src.shape[:2], np.float32)
    for ex in (cx - gap, cx + gap):
        cv2.ellipse(glow, (int(ex), int(cy)), (max(3, int(gap * 0.32)), max(2, int(gap * 0.12))),
                    0, 0, 360, 1.0, -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), 2) + 0.7 * cv2.GaussianBlur(glow, (0, 0), max(4, gap * 0.5))
    return src + e * glow[..., None] * np.float32([60, 70, 255])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("out"); ap.add_argument("seconds", type=float)
    ap.add_argument("effects"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--zoom", default="in")
    ap.add_argument("--size", default="1080x1920", help="WxH, e.g. 1280x720 for long videos")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--door", default=None, help="x1,y1,x2,y2 of the closed door in the original image")
    ap.add_argument("--door-hinge", default="left")
    ap.add_argument("--door-start", type=float, default=0.2)
    ap.add_argument("--door-end", type=float, default=0.7)
    ap.add_argument("--door-behind", default=None, help="image that shows behind the opened door")
    ap.add_argument("--eyes", default=None, help="x,y,size for eyes without a door")
    ap.add_argument("--figure", default=None, help="x,y,h: feet position and height of a silhouette")
    ap.add_argument("--pov", default=None, help="x,y: first-person walk towards this point")
    a = ap.parse_args()
    global W, H, FPS
    W, H = (int(v) for v in a.size.split("x"))
    FPS = a.fps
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

    door = None
    if a.door and ("door" in fx or "eyes" in fx):
        x1, y1, x2, y2 = (float(v) for v in a.door.split(","))
        dx1, dy1, dx2, dy2 = x1 * sc - x0, y1 * sc - y0, x2 * sc - x0, y2 * sc - y0
        door = (int(dx1), int(dy1), int(dx2), int(dy2))
        dtex = base[door[1]:door[3], door[0]:door[2]].copy()
        dh, dw = dtex.shape[:2]
        # what is behind the door: near-black with a faint cold glow low down
        gy = np.linspace(0, 1, dh, dtype=np.float32)[:, None, None]
        void = np.zeros((dh, dw, 3), np.float32) + np.float32([18, 14, 12]) + 30 * gy ** 3 * np.float32([1.0, 0.9, 0.8])
        if a.door_behind:
            bimg = cv2.imread(a.door_behind)
            bh0, bw0 = bimg.shape[:2]
            bs = max(dw / bw0, dh / bh0)
            bimg = cv2.resize(bimg, (int(bw0 * bs) + 1, int(bh0 * bs) + 1), interpolation=cv2.INTER_AREA)
            by0 = (bimg.shape[0] - dh) // 2; bx0 = (bimg.shape[1] - dw) // 2
            void = bimg[by0:by0 + dh, bx0:bx0 + dw].astype(np.float32) * 0.85
    fig = None
    if a.figure and "figure" in fx:
        fx_, fy_, fh_ = (float(v) for v in a.figure.split(","))
        fm = silhouette(fh_ * sc)
        fig = (fm, int(fx_ * sc - x0 - fm.shape[1] / 2), int(fy_ * sc - y0 - fm.shape[0]))
    eyes_at = None
    if a.eyes and "eyes" in fx and not a.door:
        ex_, ey_, es_ = (float(v) for v in a.eyes.split(","))
        eyes_at = (ex_ * sc - x0, ey_ * sc - y0, es_ * sc / 2)
    pov_at = None
    if a.pov and "pov" in fx:
        px_, py_ = (float(v) for v in a.pov.split(","))
        pov_at = (px_ * sc - x0, py_ * sc - y0)
    shadow_m = cv2.GaussianBlur(silhouette(th * 0.95), (0, 0), 25) if "shadow" in fx else None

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
        src = base
        if door is not None:
            src = base.copy()
            X1, Y1, X2, Y2 = door
            p = 1.0 if "door" not in fx else min(1, max(0, (t - a.door_start) / max(0.01, a.door_end - a.door_start)))
            p = p * p * (3 - 2 * p)  # ease in/out
            src[Y1:Y2, X1:X2] = void
            if "door" in fx and a.door_hinge == "split":
                w_ = X2 - X1; h_ = Y2 - Y1; half = w_ // 2
                for side in (0, 1):
                    leaf = dtex[:, :half] if side == 0 else dtex[:, half:]
                    lw = leaf.shape[1]
                    vis = lw * (1 - 0.82 * p)          # folded width
                    dy = h_ * 0.02 * p
                    if side == 0:
                        quad = np.float32([[X1, Y1], [X1 + vis, Y1 + dy], [X1 + vis, Y2 - dy], [X1, Y2]])
                    else:
                        quad = np.float32([[X2 - vis, Y1 + dy], [X2, Y1], [X2, Y2], [X2 - vis, Y2 - dy]])
                    M_ = cv2.getPerspectiveTransform(np.float32([[0, 0], [lw, 0], [lw, dh], [0, dh]]), quad)
                    warped = cv2.warpPerspective(leaf * (1 - 0.35 * p), M_, (src.shape[1], src.shape[0]))
                    mask = cv2.warpPerspective(np.ones((dh, lw), np.float32), M_, (src.shape[1], src.shape[0]))[..., None]
                    src = src * (1 - mask) + warped * mask
            elif "door" in fx and p < 0.999:
                th_ = np.deg2rad(82 * p)
                w_ = X2 - X1; h_ = Y2 - Y1
                far = w_ * np.cos(th_); dy = h_ * 0.09 * np.sin(th_)
                if a.door_hinge == "left":
                    quad = np.float32([[X1, Y1], [X1 + far, Y1 + dy], [X1 + far, Y2 - dy], [X1, Y2]])
                else:
                    quad = np.float32([[X2 - far, Y1 + dy], [X2, Y1], [X2, Y2], [X2 - far, Y2 - dy]])
                M_ = cv2.getPerspectiveTransform(np.float32([[0, 0], [dw, 0], [dw, dh], [0, dh]]), quad)
                warped = cv2.warpPerspective(dtex * (1 - 0.45 * p), M_, (src.shape[1], src.shape[0]))
                mask = cv2.warpPerspective(np.ones((dh, dw), np.float32), M_, (src.shape[1], src.shape[0]))[..., None]
                src = src * (1 - mask) + warped * mask
            elif "door" not in fx:
                pass
            if "eyes" in fx:
                e = min(1, max(0, (t - min(0.95, a.door_end + 0.08)) / 0.12))
                if e > 0:
                    cx_, cy_ = (X1 + X2) / 2, Y1 + (Y2 - Y1) * 0.32
                    gap_ = (X2 - X1) * 0.14
                    glow = np.zeros(src.shape[:2], np.float32)
                    for ex in (cx_ - gap_, cx_ + gap_):
                        cv2.ellipse(glow, (int(ex), int(cy_)), (max(3, int(gap_ * 0.28)), max(2, int(gap_ * 0.1))),
                                    0, 0, 360, 1.0, -1, cv2.LINE_AA)
                    glow = cv2.GaussianBlur(glow, (0, 0), 2) + 0.6 * cv2.GaussianBlur(glow, (0, 0), 12)
                    src = src + e * glow[..., None] * np.float32([60, 70, 255])
        z = 1.0 + 0.12 * (t if a.zoom == "in" else 1 - t)
        cw, ch = W * S / z, H * S / z
        cx, cy = tw / 2, th / 2
        if "shake" in fx:
            cx += rng.normal(0, 4); cy += rng.normal(0, 4)
        roll = 0.0
        if pov_at is not None:
            e = t * t * (1.6 - 0.6 * t)                      # starts slow, gets faster
            z = 1.0 + 1.5 * e
            cw, ch = W * S / z, H * S / z
            cx = tw / 2 + (pov_at[0] - tw / 2) * min(1, e * 1.3)
            cy = th / 2 + (pov_at[1] - th / 2) * min(1, e * 1.3)
            step = 2 * np.pi * 1.8 * i / FPS                # ~1.8 steps per second
            cy += abs(np.sin(step / 2)) * -18 / z * S       # head bob
            cx += np.sin(step / 2) * 10 / z * S              # sway
            roll = 0.7 * np.sin(step / 2)
            cx = min(max(cx, cw / 2), tw - cw / 2); cy = min(max(cy, ch / 2), th - ch / 2)
        M = np.float32([[W / cw, 0, -(cx - cw / 2) * W / cw], [0, H / ch, -(cy - ch / 2) * H / ch]])
        if roll:
            R = cv2.getRotationMatrix2D((W / 2, H / 2), roll, 1.03)
            M = (np.vstack([R, [0, 0, 1]]) @ np.vstack([M, [0, 0, 1]]))[:2].astype(np.float32)
        if fig is not None:
            if src is base:
                src = base.copy()
            fm, fx0, fy0 = fig
            e = min(1, max(0, (t - 0.25) / 0.45)) * (0.92 + 0.08 * np.sin(i * 0.4))
            hh, ww = fm.shape
            ys, xs = max(0, fy0), max(0, fx0)
            ye, xe = min(src.shape[0], fy0 + hh), min(src.shape[1], fx0 + ww)
            if ye > ys and xe > xs:
                mm = fm[ys - fy0:ye - fy0, xs - fx0:xe - fx0][..., None] * e * 0.93
                src[ys:ye, xs:xe] = src[ys:ye, xs:xe] * (1 - mm) + 6 * mm
        if eyes_at is not None:
            if src is base:
                src = base.copy()
            e = min(1, max(0, (t - 0.55) / 0.15))
            if e > 0:
                src = draw_eyes(src, eyes_at[0], eyes_at[1], eyes_at[2], e)
        if shadow_m is not None and 0.42 < t < 0.6:
            if src is base:
                src = base.copy()
            k = (t - 0.42) / 0.18
            hh, ww = shadow_m.shape
            sx = int(-ww + k * (tw + ww)); sy = th - hh
            xs, xe = max(0, sx), min(tw, sx + ww)
            if xe > xs:
                mm = shadow_m[:, xs - sx:xe - sx][..., None] * 0.95
                src[sy:sy + hh, xs:xe] = src[sy:sy + hh, xs:xe] * (1 - mm)
        f = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if "breath" in fx:
            bz = 1 + 0.012 * np.sin(i / FPS * 2 * np.pi * 0.35)
            f = cv2.warpAffine(f, np.float32([[bz, 0, (1 - bz) * W / 2], [0, bz, (1 - bz) * H / 2]]), (W, H),
                               borderMode=cv2.BORDER_REFLECT)
        if "blackout" in fx and t > 0.7:
            k = (t - 0.7) / 0.3
            lvl = 0.0 if k > 0.8 else (1 - k) * (0.3 if rng.random() < 0.4 else 1.0)
            f = f * lvl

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
