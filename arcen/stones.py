"""Part 3: measure loose stones lying beside a bank card."""
import cv2
import numpy as np

CARD_W, CARD_H = 85.60, 53.98  # mm


class Refuse(Exception):
    """The photo cannot be measured. The message tells the customer what to do."""


def background_plane(lab, keep):
    """Fit a plane to each colour channel of the background (copes with uneven light)."""
    h, w = keep.shape
    ys, xs = np.nonzero(keep)
    step = max(1, len(xs) // 20000)
    xs, ys = xs[::step], ys[::step]
    A = np.c_[xs, ys, np.ones(len(xs))]
    good = np.ones(len(xs), bool)
    coef = np.zeros((3, 3))
    for _ in range(3):  # drop outliers (objects) and refit
        coef = np.linalg.lstsq(A[good], lab[ys, xs][good], rcond=None)[0]
        err = np.linalg.norm(A @ coef - lab[ys, xs], axis=1)
        good = err < max(8.0, np.percentile(err, 70) * 2)
    gx, gy = np.meshgrid(np.arange(w), np.arange(h))
    return np.dstack([gx * coef[0, k] + gy * coef[1, k] + coef[2, k] for k in range(3)])


def signal(diff):
    """How unlike the table a pixel is. Darkening is ignored, so shadows drop out."""
    return np.sqrt(np.maximum(diff[..., 0], 0) ** 2 + diff[..., 1] ** 2 + diff[..., 2] ** 2)


def outlines(mask):
    return cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]


def refine(lab, contour, pad=30, scale=4):
    """Outline one object again, half way between table and object strength (sub-pixel)."""
    x, y, w, h = cv2.boundingRect(contour)
    x0, y0 = max(x - pad, 0), max(y - pad, 0)
    roi = lab[y0:y + h + pad, x0:x + w + pad]
    one = np.zeros(roi.shape[:2], np.uint8)
    cv2.drawContours(one, [contour - [x0, y0]], -1, 255, -1)
    ring = cv2.dilate(one, np.ones((15, 15), np.uint8)) == 0
    strength = signal(roi - background_plane(roi, ring)).astype(np.float32)
    core = cv2.erode(one, np.ones((9, 9), np.uint8)) > 0
    if not core.any():
        core = one > 0
    level = 0.5 * np.median(strength[core])
    big = cv2.resize(strength, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    near = cv2.resize(cv2.dilate(one, np.ones((7, 7), np.uint8)), (big.shape[1], big.shape[0]),
                      interpolation=cv2.INTER_NEAREST)
    fg = ((big > level) & (near > 0)).astype(np.uint8) * 255
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    found = outlines(fg)
    if not found:
        return contour.astype(np.float32)
    best = max(found, key=cv2.contourArea).astype(np.float32)
    # map pixel centres of the enlarged image back to the photo
    return (best + 0.5) / scale - 0.5 + np.array([x0, y0], np.float32)


def card_corners(contour, shape):
    h, w = shape
    pts = contour[:, 0].astype(np.float32)
    if pts[:, 0].min() < 3 or pts[:, 1].min() < 3 or pts[:, 0].max() > w - 4 or pts[:, 1].max() > h - 4:
        raise Refuse("The card is cut off. Keep the whole card inside the picture.")
    peri = cv2.arcLength(contour, True)
    for eps in np.linspace(0.01, 0.08, 15):
        quad = cv2.approxPolyDP(contour, eps * peri, True)
        if len(quad) == 4:
            break
    else:
        raise Refuse("The card's four edges are not clear. Use a plain, darker table and avoid glare.")
    quad = quad[:, 0].astype(np.float32)
    lines = []
    for k in range(4):  # fit each straight edge, leaving out the round corners
        a, b = quad[k], quad[(k + 1) % 4]
        length = np.linalg.norm(b - a)
        u = (b - a) / length
        t = (pts - a) @ u / length
        dist = np.abs((pts - a) @ np.array([-u[1], u[0]]))
        side = pts[(t > 0.12) & (t < 0.88) & (dist < 0.04 * length)]
        if len(side) < 30:
            raise Refuse("A card edge is hidden. Keep the card flat and uncovered.")
        vx, vy, x, y = cv2.fitLine(side, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.array([x, y]), np.array([vx, vy])))
    corners = []
    for k in range(4):
        (p, u), (q, v) = lines[k - 1], lines[k]
        corners.append(p + np.linalg.solve(np.c_[u, -v], q - p)[0] * u)
    corners = np.array(corners, np.float32)
    area = cv2.contourArea(contour) / cv2.contourArea(corners)
    if not 0.96 < area < 1.02:
        raise Refuse("The card outline is uneven. Keep it flat, uncovered and clear of stones.")
    sides = [np.linalg.norm(corners[(k + 1) % 4] - corners[k]) for k in range(4)]
    if max(sides[0] / sides[2], sides[2] / sides[0], sides[1] / sides[3], sides[3] / sides[1]) > 1.3:
        raise Refuse("The camera is tilted too much. Take the photo from straight above.")
    if sides[0] + sides[2] < sides[1] + sides[3]:  # make edge 0 a long edge
        corners = np.roll(corners, -1, axis=0)
    return corners


def find_stones(image):
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(image.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    h, w = grey.shape
    table = background_plane(lab, np.ones((h, w), bool))
    mask = (signal(lab - table) > 12).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    blobs = [c for c in outlines(mask) if cv2.contourArea(c) > 0.0003 * h * w]
    if not blobs or cv2.contourArea(max(blobs, key=cv2.contourArea)) < 0.05 * h * w:
        raise Refuse("No bank card found. Put a bank card flat beside the stones.")
    card = max(blobs, key=cv2.contourArea)
    card_fine = np.round(refine(lab, card, pad=60, scale=2)).astype(np.int32)

    edges = np.zeros_like(grey)
    cv2.drawContours(edges, [card_fine], -1, 255, 9)
    if np.percentile(np.abs(cv2.Laplacian(grey, cv2.CV_64F))[edges > 0], 95) < 12:
        raise Refuse("The photo is blurred. Hold the phone still and tap to focus.")

    corners = card_corners(card_fine, (h, w))
    target = np.float32([[0, 0], [CARD_W, 0], [CARD_W, CARD_H], [0, CARD_H]])
    to_mm = cv2.getPerspectiveTransform(corners, target)

    stones = []
    for blob in blobs:
        if blob is card:
            continue
        m = cv2.moments(blob)
        centre = (m["m10"] / m["m00"], m["m01"] / m["m00"])
        if cv2.pointPolygonTest(card, centre, False) >= 0:
            continue  # something printed on the card
        x, y, bw, bh = cv2.boundingRect(blob)
        if x < 3 or y < 3 or x + bw > w - 3 or y + bh > h - 3:
            raise Refuse("A stone is cut off. Keep every stone inside the picture.")
        if cv2.contourArea(blob) / cv2.contourArea(cv2.convexHull(blob)) < 0.93:
            raise Refuse("Some stones are touching. Separate them with a clear gap and retake.")
        shape = cv2.perspectiveTransform(refine(lab, blob), to_mm)
        area = cv2.contourArea(shape)
        if area / cv2.contourArea(cv2.convexHull(shape)) < 0.95:
            raise Refuse("Some stones are touching. Separate them with a clear gap and retake.")
        a, b = cv2.minAreaRect(shape)[1]
        length, width = max(a, b), min(a, b)
        if not 1.0 <= width <= length <= 30.0:
            raise Refuse("An object is not a plausible stone. Leave only the card and stones on the table.")
        fill = area / (a * b)  # ellipse: 0.785; rectangle with cut corners: higher
        if not 0.74 <= fill <= 0.965:
            raise Refuse("A stone's shape is unclear or unsupported. Lay it flat, table side up.")
        if fill > 0.835:
            cut = "emerald"
        elif length / width < 1.07:
            cut = "round"
            length = width = (length + width) / 2
        else:
            cut = "oval"
        stones.append({"cut": cut, "length_mm": round(float(length), 2), "width_mm": round(float(width), 2)})
    if not stones:
        raise Refuse("No stones found. Use a plain table that contrasts with the stones.")
    return sorted(stones, key=lambda s: (-s["length_mm"], -s["width_mm"]))


def measure(path):
    try:
        image = cv2.imread(str(path))
        if image is None:
            raise Refuse("The file could not be opened. Send a JPG or PNG photo.")
        return {"id": path.name, "status": "ok", "stones": find_stones(image)}
    except Refuse as reason:
        return {"id": path.name, "status": "refused", "stones": [], "reason": str(reason)}
    except Exception:  # one bad photo must not stop the others
        return {"id": path.name, "status": "refused", "stones": [],
                "reason": "This photo could not be measured. Retake it from straight above in even light."}


def solve(source):
    return [measure(p) for p in sorted(source.iterdir()) if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
