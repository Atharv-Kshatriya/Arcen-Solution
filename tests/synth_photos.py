"""Measure accuracy on generated photos with known stone sizes.  python tests/synth_photos.py [count]

These are flat drawings (perspective, uneven light, shadows, noise). They are NOT real photos.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcen.stones import Refuse, find_stones  # noqa: E402

S = 24  # drawing pixels per mm
COLOURS = [(40, 35, 210), (90, 160, 30), (185, 75, 30), (222, 220, 215), (70, 40, 30), (30, 200, 235), (170, 90, 190)]


def rounded_card(c, x, y):
    w, h, r = int(85.6 * S), int(53.98 * S), int(3.18 * S)
    m = np.zeros(c, np.uint8)
    x, y = int(x * S), int(y * S)
    cv2.rectangle(m, (x + r, y), (x + w - r, y + h), 255, -1)
    cv2.rectangle(m, (x, y + r), (x + w, y + h - r), 255, -1)
    for cx in (x + r, x + w - r):
        for cy in (y + r, y + h - r):
            cv2.circle(m, (cx, cy), r, 255, -1)
    return m


def stone_mask(c, cut, length, width, centre, angle):
    u, v = np.array([np.cos(angle), np.sin(angle)]), np.array([-np.sin(angle), np.cos(angle)])
    a, b = length / 2, width / 2
    if cut == "emerald":
        k = 0.3 * b
        pts = [(-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k)]
    else:
        pts = [(a * np.cos(t), b * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 180, endpoint=False)]
    poly = np.array([(np.array(centre) + p * u + q * v) * S for p, q in pts])
    m = np.zeros(c, np.uint8)
    cv2.fillPoly(m, [np.round(poly * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    return m


def make(seed):
    rng = np.random.default_rng(seed)
    c = (130 * S, 180 * S)
    table = np.array([(95, 105, 115), (60, 60, 65), (80, 100, 120)][seed % 3], np.float32)
    img = np.ones((*c, 3), np.float32) * table
    shift = np.array([rng.uniform(-.4, .4), rng.uniform(.2, .5)])

    def paint(mask, colour):
        moved = cv2.warpAffine(mask, np.float32([[1, 0, shift[0] * S], [0, 1, shift[1] * S]]), (c[1], c[0]))
        img[:] *= (1 - 0.45 * moved[..., None] / 255.0)
        alpha = mask[..., None] / 255.0
        img[:] = img * (1 - alpha) + np.array(colour, np.float32) * alpha

    paint(rounded_card(c, 20, 20), (232, 236, 238))
    truth = []
    for i, (x, y) in enumerate([(130, 32), (135, 70), (45, 100)]):
        cut = rng.choice(["round", "oval", "emerald"])
        width = rng.uniform(3.5, 8)
        length = width if cut == "round" else width * rng.uniform(1.2, 1.5)
        colour = COLOURS[rng.integers(len(COLOURS))]
        centre, angle = (x + rng.uniform(-6, 6), y + rng.uniform(-6, 6)), rng.uniform(0, np.pi)
        paint(stone_mask(c, cut, length, width, centre, angle), colour)
        paint_top = stone_mask(c, cut, length * .55, width * .55, centre, angle)
        a = paint_top[..., None] / 255.0
        img[:] = img * (1 - a) + np.clip(np.array(colour) * 1.12, 0, 255).astype(np.float32) * a
        truth.append((float(length), float(width), str(cut)))
    img *= np.linspace(rng.uniform(.8, 1), rng.uniform(.9, 1.1), c[1], dtype=np.float32)[None, :, None]
    w, h = 1700, 1200
    src = np.float32([[0, 0], [c[1], 0], [c[1], c[0]], [0, c[0]]])
    j = lambda: rng.uniform(0, 90)
    dst = np.float32([[j(), j()], [w - j(), j()], [w - j(), h - j()], [j(), h - j()]])
    photo = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (w, h), flags=cv2.INTER_AREA,
                                borderValue=tuple(map(float, table)))
    photo += rng.normal(0, 3, photo.shape)
    return np.clip(photo, 0, 255).astype(np.uint8), sorted(truth, reverse=True)


def main(count):
    errors, refused, wrong_count, wrong_cut, bad, reasons = [], 0, 0, 0, [], {}
    for seed in range(count):
        photo, truth = make(seed)
        try:
            got = find_stones(photo)
        except Refuse as reason:
            refused += 1
            reasons[str(reason)] = reasons.get(str(reason), 0) + 1
            continue
        if len(got) != len(truth):
            wrong_count += 1
            continue
        for g, (length, width, cut) in zip(got, truth):
            e = max(abs(g["length_mm"] - length), abs(g["width_mm"] - width))
            errors.append(e)
            wrong_cut += g["cut"] != cut
            if e > 0.3 or g["cut"] != cut:
                bad.append((seed, (round(length, 2), round(width, 2), cut), tuple(g.values())))
    errors = np.array(errors)
    print(f"photos {count}: refused {refused}, wrong stone count {wrong_count}, stones measured {len(errors)}")
    print(f"within 0.3 mm: {(errors <= 0.3).mean():.1%}  median {np.median(errors):.3f}  "
          f"95th {np.percentile(errors, 95):.3f}  worst {errors.max():.2f}  wrong cut {wrong_cut}")
    print(reasons)
    for row in bad[:12]:
        print(row)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
