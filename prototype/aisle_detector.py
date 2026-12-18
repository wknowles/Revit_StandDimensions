#!/usr/bin/env python3
"""Offline prototype of the aisle detector, run against the geometry dumped
from Test_Event (dynamo/dump_plan.py output). Pure geometry, no Revit.

Method under test:
  1. Every Open Wall - RX has two sides. A side is aisle-facing when a point
     just outside it is in no room, stand-facing when it is inside a room.
     Rooms are taken from their boundary polygons, not GetRoomAtPoint.
  2. Two aisle-facing sides of Open walls form a candidate pair when they
     are parallel, face each other, their spans overlap, and the rectangle
     between them holds no other wall. (Venue walls are not aisle bounds.)
  3. Candidate pairs of equal width that touch along one corridor merge into
     one stretch. One stretch = one dimension.

Run:  python3 prototype/aisle_detector.py
Expects seven stretches from Test_Event:
  9.0 m x1, 5.0 m x3, 4.0 m x1, 3.0 m x2
"""

import math

EPS = 0.05  # metres, probe distance either side of a wall line
TOL = 0.02  # metres, merge tolerance and coordinate rounding

OPEN, CLOSED, VENUE = "O", "C", "V"

# id, type, x0, y0, x1, y1   (plan metres, from dynamo/dump_plan.py)
WALLS = [
    (386402, OPEN, 2.820, 4.179, 6.820, 4.179),
    (386403, CLOSED, 2.820, 0.179, 2.820, 4.179),
    (386404, OPEN, 6.820, 0.179, 2.820, 0.179),
    (386405, OPEN, 6.820, 4.179, 6.820, 0.179),
    (386424, CLOSED, 11.820, 4.179, 15.820, 4.179),
    (386425, OPEN, 11.820, 0.179, 11.820, 4.179),
    (386426, OPEN, 15.820, 0.179, 11.820, 0.179),
    (386427, CLOSED, 15.820, 4.179, 15.820, 0.179),
    (386510, CLOSED, 11.820, 8.179, 15.820, 8.179),
    (386511, OPEN, 11.820, 4.179, 11.820, 8.179),
    (386512, CLOSED, 15.820, 8.179, 15.820, 4.179),
    (386525, CLOSED, 11.820, 12.179, 15.820, 12.179),
    (386526, OPEN, 11.820, 8.179, 11.820, 12.179),
    (386527, CLOSED, 15.820, 12.179, 15.820, 8.179),
    (386544, OPEN, 11.820, 16.179, 15.820, 16.179),
    (386545, OPEN, 11.820, 12.179, 11.820, 16.179),
    (386546, CLOSED, 15.820, 16.179, 15.820, 12.179),
    (386704, CLOSED, 19.820, 4.179, 15.820, 4.179),
    (386705, OPEN, 19.820, 0.179, 19.820, 4.179),
    (386706, OPEN, 15.820, 0.179, 19.820, 0.179),
    (386709, CLOSED, 19.820, 8.179, 15.820, 8.179),
    (386710, OPEN, 19.820, 4.179, 19.820, 8.179),
    (386713, CLOSED, 19.820, 12.179, 15.820, 12.179),
    (386714, OPEN, 19.820, 8.179, 19.820, 12.179),
    (386717, OPEN, 19.820, 16.179, 15.820, 16.179),
    (386718, OPEN, 19.820, 12.179, 19.820, 16.179),
    (386739, CLOSED, 26.820, 4.179, 26.820, 0.179),
    (386740, CLOSED, 26.820, 8.179, 26.820, 4.179),
    (386741, CLOSED, 26.820, 12.179, 26.820, 8.179),
    (386742, CLOSED, 26.820, 16.179, 26.820, 12.179),
    (386743, CLOSED, 23.820, 4.179, 26.820, 4.179),
    (386744, OPEN, 19.820, 0.179, 19.820, 4.179),
    (386745, OPEN, 26.820, 0.179, 23.820, 0.179),
    (386748, CLOSED, 23.820, 8.179, 26.820, 8.179),
    (386749, OPEN, 19.820, 4.179, 19.820, 8.179),
    (386752, CLOSED, 23.820, 12.179, 26.820, 12.179),
    (386753, OPEN, 19.820, 8.179, 19.820, 12.179),
    (386756, OPEN, 23.820, 16.179, 26.820, 16.179),
    (386757, OPEN, 19.820, 12.179, 19.820, 16.179),
    (386941, OPEN, 23.820, 16.179, 23.820, 12.179),
    (387000, OPEN, 23.820, 12.179, 23.820, 8.179),
    (387036, OPEN, 23.820, 8.179, 23.820, 4.179),
    (387067, OPEN, 23.820, 4.179, 23.820, 0.179),
    (387364, VENUE, 28.820, 30.179, 28.820, -4.821),
    (387444, VENUE, 28.820, -4.821, 0.820, -4.821),
    (387480, VENUE, 0.820, -4.821, 0.820, 18.179),
    (387524, VENUE, 0.820, 18.179, 6.820, 18.179),
    (387587, VENUE, 6.820, 18.179, 6.820, 30.179),
    (387640, VENUE, 6.820, 30.179, 28.820, 30.179),
    (387794, OPEN, 11.820, 19.179, 19.820, 19.179),
    (387795, OPEN, 11.820, 22.179, 11.820, 19.179),
    (387796, OPEN, 19.820, 22.179, 11.820, 22.179),
    (387797, OPEN, 19.820, 19.179, 19.820, 22.179),
    (387993, CLOSED, 2.820, 16.179, 6.820, 16.179),
    (387994, CLOSED, 2.820, 9.179, 2.820, 16.179),
    (387995, OPEN, 6.820, 9.179, 2.820, 9.179),
    (387996, OPEN, 6.820, 16.179, 6.820, 9.179),
    (388171, OPEN, 11.820, 25.179, 26.820, 25.179),
    (388172, OPEN, 11.820, 28.179, 11.820, 25.179),
    (388173, CLOSED, 26.820, 28.179, 11.820, 28.179),
    (388174, OPEN, 26.820, 25.179, 26.820, 28.179),
]

# Room boundary rectangles (xmin, xmax, ymin, ymax), plan metres
ROOMS = [
    (2.823, 6.818, 0.182, 4.177),
    (11.823, 15.818, 0.182, 4.177),
    (11.823, 15.818, 4.182, 8.177),
    (11.823, 15.818, 8.182, 12.177),
    (11.823, 15.818, 12.182, 16.177),
    (15.823, 19.818, 0.182, 4.177),
    (15.823, 19.818, 4.182, 8.177),
    (15.823, 19.818, 8.182, 12.177),
    (15.823, 19.818, 12.182, 16.177),
    (23.823, 26.818, 0.182, 4.177),
    (23.823, 26.818, 4.182, 8.177),
    (23.823, 26.818, 8.182, 12.177),
    (23.823, 26.818, 12.182, 16.177),
    (11.823, 19.818, 19.182, 22.177),
    (2.823, 6.818, 9.182, 16.177),
    (11.823, 26.818, 25.182, 28.177),
]


def in_room(x, y):
    for x0, x1, y0, y1 in ROOMS:
        if x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6:
            return True
    return False


def geometry():
    """Unique open walls as (id, mid, dir, normal, span_lo, span_hi, line)."""
    seen = set()
    out = []
    for wid, kind, x0, y0, x1, y1 in WALLS:
        if kind != OPEN:
            continue
        key = (round(min(x0, x1), 3), round(min(y0, y1), 3), round(max(x0, x1), 3), round(max(y0, y1), 3))
        if key in seen:
            continue  # duplicate wall element on the same line
        seen.add(key)
        length = math.hypot(x1 - x0, y1 - y0)
        dx, dy = (x1 - x0) / length, (y1 - y0) / length
        nx, ny = -dy, dx
        mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        out.append({
            "id": wid, "mid": (mx, my), "dir": (dx, dy), "normal": (nx, ny),
            "length": length,
        })
    return out


def sides(walls):
    """Every open wall's two sides, flagged aisle-facing if outside all rooms."""
    faces = []
    for w in walls:
        dx, dy = w["dir"]
        nx, ny = w["normal"]
        mx, my = w["mid"]
        for s in (1, -1):
            ox, oy = s * nx, s * ny
            px, py = mx + ox * EPS, my + oy * EPS
            faces.append({
                "wall": w["id"], "mid": (mx, my), "dir": (dx, dy),
                "out": (ox, oy), "aisle": not in_room(px, py), "s": s,
            })
    return faces


def segment_hits_rect(a, b, rect):
    """True if segment a-b passes through the open interior of rect."""
    x0, y0, x1, y1 = rect
    # Liang-Barsky clip; shrink the rect slightly so boundary-touching walls do not count
    e = 1e-4
    xmin, ymin, xmax, ymax = x0 + e, y0 + e, x1 - e, y1 - e
    if xmin >= xmax or ymin >= ymax:
        return False
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - xmin), (dx, xmax - a[0]), (-dy, a[1] - ymin), (dy, ymax - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return t1 - t0 > 1e-9


def candidates(walls, faces):
    """Facing pairs of aisle-facing open sides with clear space between."""
    aisle = [f for f in faces if f["aisle"]]
    endpts = {q[0]: ((q[2], q[3]), (q[4], q[5])) for q in WALLS}
    found = {}
    for a in aisle:
        ax, ay = a["out"]
        adx, ady = a["dir"]
        amx, amy = a["mid"]
        for b in aisle:
            if b["wall"] == a["wall"]:
                continue
            bx, by = b["out"]
            if ax * bx + ay * by > -0.999:
                continue  # not parallel and facing opposite ways
            vx, vy = b["mid"][0] - amx, b["mid"][1] - amy
            if ax * vx + ay * vy <= 1e-6:
                continue  # b is not in front of a

            def span(wid):
                (x0, y0), (x1, y1) = endpts[wid]
                s0 = (x0 - amx) * adx + (y0 - amy) * ady
                s1 = (x1 - amx) * adx + (y1 - amy) * ady
                return (min(s0, s1), max(s0, s1))

            sa = span(a["wall"])
            sb = span(b["wall"])
            lo, hi = max(sa[0], sb[0]), min(sa[1], sb[1])
            if hi - lo <= TOL:
                continue
            off_b = vx * adx + vy * ady
            width = abs(ax * vx + ay * vy)
            corners = [
                (amx + adx * t, amy + ady * t) for t in (lo, hi)
            ] + [
                (b["mid"][0] + adx * (t - off_b), b["mid"][1] + ady * (t - off_b)) for t in (lo, hi)
            ]
            xs = sorted(p[0] for p in corners)
            ys = sorted(p[1] for p in corners)
            rect = (round(xs[0], 3), round(ys[0], 3), round(xs[-1], 3), round(ys[-1], 3))
            blocked = False
            for wid2, _, x0, y0, x1, y1 in WALLS:
                if wid2 in (a["wall"], b["wall"]):
                    continue
                if segment_hits_rect((x0, y0), (x1, y1), rect):
                    blocked = True
                    break
            if blocked:
                continue
            horizontal = abs(adx) > abs(ady)  # corridor runs along x
            key = ("H" if horizontal else "V",) + rect
            if key in found:
                continue
            found[key] = {
                "axis": key[0],
                "rect": rect,
                "width": width,
                "span": (rect[0], rect[2]) if horizontal else (rect[1], rect[3]),
                "walls": tuple(sorted((a["wall"], b["wall"]))),
            }
    return list(found.values())


def stretches(cands, merge_tol=0.01):
    corridors = {}
    for c in cands:
        if c["axis"] == "H":
            ck = ("H", round(c["rect"][1], 3), round(c["rect"][3], 3))
        else:
            ck = ("V", round(c["rect"][0], 3), round(c["rect"][2], 3))
        corridors.setdefault(ck, []).append(c)
    out = []
    for ck, items in corridors.items():
        items.sort(key=lambda c: c["span"][0])
        cur = None
        for c in items:
            if cur is None:
                cur = dict(c)
                cur["members"] = [c]
                continue
            if c["span"][0] <= cur["span"][1] + TOL and abs(c["width"] - cur["width"]) <= merge_tol:
                cur["span"] = (min(cur["span"][0], c["span"][0]), max(cur["span"][1], c["span"][1]))
                cur["members"].append(c)
            else:
                out.append(cur)
                cur = dict(c)
                cur["members"] = [c]
        if cur is not None:
            out.append(cur)
    return out


def main():
    walls = geometry()
    faces = sides(walls)
    aisle_faces = [f for f in faces if f["aisle"]]
    print("open walls (unique): %d, aisle-facing sides: %d" % (len(walls), len(aisle_faces)))
    cands = candidates(walls, faces)
    print("candidate pairs: %d" % len(cands))
    sts = stretches(cands)
    sts.sort(key=lambda s: (s["axis"], s["rect"][1 if s["axis"] == "H" else 0]))
    print("stretches: %d" % len(sts))
    for s in sts:
        r = s["rect"]
        span = s["span"]
        print("  %s  width %5.3f m  span %7.3f..%7.3f m  %s" % (
            s["axis"], s["width"], span[0], span[1],
            ",".join(str(w) for w in s["walls"])))
    return sts


if __name__ == "__main__":
    main()
