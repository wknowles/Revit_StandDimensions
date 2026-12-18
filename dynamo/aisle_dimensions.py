# ------------------------------------------------------------------
# aisle-width-dimensions :: full run  (tasks 3-5)
#
# THE DYNAMO NODE. Paste this whole file into a Dynamo Python Script
# node and run it with the plan view active. It finds every aisle
# stretch between stands, draws one centre-to-centre dimension per
# stretch using the dimension type named below, slides dimensions
# that would overlap, and on a rerun keeps unchanged dimensions,
# creates only the new ones and deletes only the stale ones.
#
# Optional Dynamo inputs, in order:
#   IN[0]  dimension type name        (default "Aisle Widths")
#   IN[1]  merge tolerance in mm      (default 10)
#   IN[2]  minimum stretch in mm      (default 500)
# Leave them unwired to use the defaults below.
#
# HOW IT DECIDES (validated offline against Test_Event's 7 aisles):
#   1. Every Open Wall - RX has two sides. A side is aisle-facing when
#      a point beyond the wall face on that side lies in no room;
#      stand-facing when it lies inside a room. Room shapes come from
#      the room boundary loops.
#   2. Two aisle-facing Open walls pair when they are parallel, face
#      each other, their spans overlap, and nothing stands in the
#      rectangle between them. Venue walls never pair.
#   3. Pairs of equal width that touch along one corridor merge into
#      one stretch.
#   4. Each stretch becomes one dimension between the two walls'
#      overall-centre references, using the dimension type named
#      below. That type belongs to the script: a rerun matches the
#      dimensions of that type in the view by the wall pair each one
#      references, keeps the matches, deletes the rest and creates
#      what is missing.
#
# Set DRY_RUN = True to get the report without changing the model.
# ------------------------------------------------------------------

OPEN_TYPE = "Open Wall - RX"
DIMENSION_TYPE_NAME = "Aisle Widths"
MERGE_TOL_MM = 10.0
MIN_STRETCH_MM = 500.0
SLIDE_STEP_MM = 250.0
PROBE_MM = 50.0
DRY_RUN = False
MAX_REPORT = 40

FT_PER_M = 1.0 / 0.3048
M_PER_FT = 0.3048
MM_PER_FT = 304.8
EPS_FT = 0.001 * 0.00328084  # 1 mm in feet

import clr

clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")

from Autodesk.Revit.DB import *  # noqa: F403
from Autodesk.Revit.DB.Architecture import Room  # noqa: F403
from RevitServices.Persistence import DocumentManager

doc = DocumentManager.Instance.CurrentDBDocument
report = []


def log(text=""):
    report.append(text)
    print(text)


def eid(el_id):
    return el_id.Value if hasattr(el_id, "Value") else el_id.IntegerValue


def mm(feet):
    return feet * MM_PER_FT


def metres(feet):
    return feet * M_PER_FT


def ft(mm_value):
    return mm_value / MM_PER_FT


# optional inputs over the defaults. Dynamo hands unwired ports over as
# placeholder StackValue objects, so only real strings / numbers count.
try:
    _in = IN  # noqa: F821
except Exception:
    _in = None
try:
    if _in and len(_in) > 0 and isinstance(_in[0], str) and _in[0].strip():
        DIMENSION_TYPE_NAME = _in[0].strip()
except Exception:
    pass
try:
    if _in and len(_in) > 1 and isinstance(_in[1], (int, float)) and not isinstance(_in[1], bool):
        MERGE_TOL_MM = float(_in[1])
except Exception:
    pass
try:
    if _in and len(_in) > 2 and isinstance(_in[2], (int, float)) and not isinstance(_in[2], bool):
        MIN_STRETCH_MM = float(_in[2])
except Exception:
    pass


def in_room(x, y, polygons):
    for poly in polygons:
        n = len(poly)
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        if inside:
            return True
    return False


def seg_hits_rect(x0, y0, x1, y1, rx0, ry0, rx1, ry1):
    """True if segment passes through the open interior of the rectangle."""
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, x0 - rx0),
        (dx, rx1 - x0),
        (-dy, y0 - ry0),
        (dy, ry1 - y0),
    ):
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


def boxes_intersect(a, b, pad=0.0):
    return (
        a[0] < b[2] - pad
        and a[2] > b[0] + pad
        and a[1] < b[3] - pad
        and a[3] > b[1] + pad
    )


def shift_box(box, dx, dy):
    return (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)


# ---------------------------------------------------------------- view

view = doc.ActiveView
if not isinstance(view, ViewPlan):
    raise Exception("Activate a plan view and run again. Active view is %s." % view.ViewType)
if view.IsTemplate:
    raise Exception("Active view is a view template. Open a plan view sheet view and run again.")

log("View: %s" % view.Name)
log("Dimension type: %s | merge %g mm | min stretch %g mm | dry run %s" % (
    DIMENSION_TYPE_NAME, MERGE_TOL_MM, MIN_STRETCH_MM, DRY_RUN))
log("")

# ---------------------------------------------------------------- walls

all_walls = []
open_unique = []
seen_open = set()
dup_open = []

for w in (
    FilteredElementCollector(doc, view.Id)
    .OfCategory(BuiltInCategory.OST_Walls)
    .WhereElementIsNotElementType()
    .ToElements()
):
    if not isinstance(w, Wall):
        continue
    loc = w.Location
    if not isinstance(loc, LocationCurve):
        continue
    curve = loc.Curve
    p0 = curve.GetEndPoint(0)
    p1 = curve.GetEndPoint(1)
    x0, y0, x1, y1 = p0.X, p0.Y, p1.X, p1.Y
    adx, ady = abs(x1 - x0), abs(y1 - y0)
    if ady <= 1e-3 and adx > 1e-3:
        axis = "H"
        c = (y0 + y1) / 2.0
        span = (min(x0, x1), max(x0, x1))
    elif adx <= 1e-3 and ady > 1e-3:
        axis = "V"
        c = (x0 + x1) / 2.0
        span = (min(y0, y1), max(y0, y1))
    else:
        axis = None
        c = 0.0
        span = (0.0, 0.0)
    bb = None
    try:
        bb = w.get_BoundingBox(None)
    except Exception:
        bb = None
    z = (bb.Min.Z + bb.Max.Z) / 2.0 if bb is not None else 0.0
    rec = {
        "id": eid(w.Id),
        "el": w,
        "uid": w.UniqueId,
        "type": w.WallType.Name,
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "axis": axis,
        "c": c,
        "span": span,
        "width": w.Width,
        "bbox": (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)),
        "z": z,
    }
    all_walls.append(rec)
    if rec["type"] == OPEN_TYPE:
        if axis is None:
            continue
        key = (axis, int(round(mm(c))), int(round(mm(span[0]))), int(round(mm(span[1]))))
        if key in seen_open:
            dup_open.append(rec)
            continue
        seen_open.add(key)
        open_unique.append(rec)

log("Walls in view: %d, unique %s: %d (duplicate elements skipped: %d)" % (
    len(all_walls), OPEN_TYPE, len(open_unique), len(dup_open)))
oblique = [r["id"] for r in all_walls if r["axis"] is None]
if oblique:
    log("Walls not axis-aligned and skipped: %s" % oblique[:MAX_REPORT])

# ---------------------------------------------------------------- rooms

polygons = []
room_count = 0
opts = SpatialElementBoundaryOptions()
for r in (
    FilteredElementCollector(doc)
    .OfCategory(BuiltInCategory.OST_Rooms)
    .WhereElementIsNotElementType()
    .ToElements()
):
    if not isinstance(r, Room) or r.Area <= 0.0:
        continue
    room_count += 1
    try:
        loops = r.GetBoundarySegments(opts)
    except Exception:
        continue
    for loop in loops:
        pts = []
        for seg in loop:
            curve = seg.GetCurve() if hasattr(seg, "GetCurve") else seg.Curve
            q = curve.GetEndPoint(0)
            pts.append((q.X, q.Y))
        if len(pts) >= 3:
            polygons.append(pts)

log("Placed rooms: %d, boundary loops: %d" % (room_count, len(polygons)))
log("")

# ---------------------------------------------------------------- sides

faces = []
both_aisle_walls = []
for w in open_unique:
    half = w["width"] / 2.0
    probe_off = half + ft(PROBE_MM)
    if w["axis"] == "H":
        outs = [(0.0, 1.0), (0.0, -1.0)]
        mid = ((w["span"][0] + w["span"][1]) / 2.0, w["c"])
    else:
        outs = [(1.0, 0.0), (-1.0, 0.0)]
        mid = (w["c"], (w["span"][0] + w["span"][1]) / 2.0)
    aisle_flags = []
    for ix, (ox, oy) in enumerate(outs):
        px = mid[0] + ox * probe_off
        py = mid[1] + oy * probe_off
        aisle = not in_room(px, py, polygons)
        aisle_flags.append(aisle)
        faces.append({
            "w": w, "out": (ox, oy), "aisle": aisle, "dir": ix,
            "mid": mid,
        })
    if all(aisle_flags):
        both_aisle_walls.append(w["id"])

aisle_faces = [f for f in faces if f["aisle"]]
stand_faces = [f for f in faces if not f["aisle"]]
log("Sides: aisle-facing %d, stand-facing %d" % (len(aisle_faces), len(stand_faces)))
log("")

# ---------------------------------------------------------------- pairing

merge_tol_ft = ft(MERGE_TOL_MM)


def rect_is_clear(rect, skip_ids):
    rx0, ry0, rx1, ry1 = rect
    e = EPS_FT
    rx0 += e
    ry0 += e
    rx1 -= e
    ry1 -= e
    if rx0 >= rx1 or ry0 >= ry1:
        return True
    for w in all_walls:
        if w["id"] in skip_ids:
            continue
        b = w["bbox"]
        if b[2] <= rx0 or b[0] >= rx1 or b[3] <= ry0 or b[1] >= ry1:
            continue
        if seg_hits_rect(w["x0"], w["y0"], w["x1"], w["y1"], rx0, ry0, rx1, ry1):
            return False
    return True


candidates = {}
pair_wall_ids = set()
for a in aisle_faces:
    ax, ay = a["out"]
    for b in aisle_faces:
        if b["w"]["id"] == a["w"]["id"]:
            continue
        bx, by = b["out"]
        if ax * bx + ay * by > -0.999:
            continue  # not facing each other
        if a["w"]["axis"] != b["w"]["axis"]:
            continue
        vx, vy = b["mid"][0] - a["mid"][0], b["mid"][1] - a["mid"][1]
        if ax * vx + ay * vy <= EPS_FT:
            continue
        lo = max(a["w"]["span"][0], b["w"]["span"][0])
        hi = min(a["w"]["span"][1], b["w"]["span"][1])
        if hi - lo <= EPS_FT:
            continue
        if a["w"]["axis"] == "H":
            ylo, yhi = sorted((a["w"]["c"], b["w"]["c"]))
            rect = (lo, ylo, hi, yhi)
            axis = "H"
        else:
            xlo, xhi = sorted((a["w"]["c"], b["w"]["c"]))
            rect = (xlo, lo, xhi, hi)
            axis = "V"
        if not rect_is_clear(rect, {a["w"]["id"], b["w"]["id"]}):
            continue
        width = abs(ax * vx + ay * vy)
        key = (axis,) + tuple(int(round(mm(v))) for v in rect)
        if key in candidates:
            pair_wall_ids.add(a["w"]["id"])
            pair_wall_ids.add(b["w"]["id"])
            continue
        candidates[key] = {
            "axis": axis,
            "rect": rect,
            "width": width,
            "span": (lo, hi),
            "pair": (a, b),
            "corridor": (axis,) + (
                (int(round(mm(ylo))), int(round(mm(yhi)))) if axis == "H"
                else (int(round(mm(xlo))), int(round(mm(xhi))))
            ),
        }
        pair_wall_ids.add(a["w"]["id"])
        pair_wall_ids.add(b["w"]["id"])

log("Candidate pairs: %d" % len(candidates))

# ---------------------------------------------------------------- stretches

corridors = {}
for c in candidates.values():
    corridors.setdefault(c["corridor"], []).append(c)

stretches = []
for ck, items in corridors.items():
    items.sort(key=lambda c: c["span"][0])
    cur = None
    for c in items:
        if cur is None:
            cur = dict(c)
            cur["members"] = [c]
            continue
        if c["span"][0] <= cur["span"][1] + EPS_FT and abs(c["width"] - cur["width"]) <= merge_tol_ft:
            cur["span"] = (
                min(cur["span"][0], c["span"][0]),
                max(cur["span"][1], c["span"][1]),
            )
            cur["rect"] = (
                min(cur["rect"][0], c["rect"][0]),
                min(cur["rect"][1], c["rect"][1]),
                max(cur["rect"][2], c["rect"][2]),
                max(cur["rect"][3], c["rect"][3]),
            )
            cur["members"].append(c)
        else:
            stretches.append(cur)
            cur = dict(c)
            cur["members"] = [c]
    if cur is not None:
        stretches.append(cur)

kept_stretches = []
dropped_stretches = []
for st in stretches:
    ids = set()
    pairs = []
    for m in st["members"]:
        a, b = m["pair"]
        ids.add(a["w"]["id"])
        ids.add(b["w"]["id"])
        pairs.append(tuple(sorted((a["w"]["id"], b["w"]["id"]))))
    st["walls"] = tuple(sorted(ids))
    st["key"] = ";".join(sorted("%s-%s" % (p[0], p[1]) for p in pairs))
    if mm(st["span"][1] - st["span"][0]) < MIN_STRETCH_MM:
        dropped_stretches.append(st)
    else:
        kept_stretches.append(st)

kept_stretches.sort(key=lambda s: (s["axis"], s["rect"][1], s["rect"][0]))
log("Stretches: %d kept, %d dropped under %g mm" % (
    len(kept_stretches), len(dropped_stretches), MIN_STRETCH_MM))
for st in kept_stretches:
    log("  %s  width %6.3f m  span %8.3f..%8.3f m  walls %s" % (
        st["axis"], metres(st["width"]), metres(st["span"][0]), metres(st["span"][1]),
        ",".join(str(w) for w in st["walls"])))
if dropped_stretches:
    log("  dropped (too short):")
    for st in dropped_stretches[:MAX_REPORT]:
        log("    %s span %8.3f..%8.3f m width %6.3f m" % (
            st["axis"], metres(st["span"][0]), metres(st["span"][1]), metres(st["width"])))
log("")

# ---------------------------------------------------------------- diagnostics

unmatched = [f for f in aisle_faces if f["w"]["id"] not in pair_wall_ids]
log("Aisle-facing Open sides with no opposite partner: %d" % len(unmatched))
for f in unmatched[:MAX_REPORT]:
    w = f["w"]
    log("  wall %s at (%s) side out (%.0f,%.0f)" % (
        w["id"], "%.3f,%.3f" % (metres(f["mid"][0]), metres(f["mid"][1])), f["out"][0], f["out"][1]))
if len(unmatched) > MAX_REPORT:
    log("  ... %d more" % (len(unmatched) - MAX_REPORT))
log("Open walls with both sides aisle-facing (stand missing its room?): %s" % (
    both_aisle_walls if both_aisle_walls else "none"))
log("")

# ---------------------------------------------------------------- dimension type

dim_types = [
    d for d in FilteredElementCollector(doc).OfClass(DimensionType).ToElements()
    if d.Name == DIMENSION_TYPE_NAME
]
if not dim_types:
    raise Exception(
        "Dimension type '%s' not found. Duplicate a dimension type and name it exactly that, then rerun."
        % DIMENSION_TYPE_NAME
    )
dim_type = dim_types[0]

# ---------------------------------------------------------------- reconcile

def anchor_member(st):
    mid = (st["span"][0] + st["span"][1]) / 2.0
    best = None
    best_d = 1e9
    for m in st["members"]:
        if m["span"][0] - 1e-6 <= mid <= m["span"][1] + 1e-6:
            return m
        d = min(abs(mid - m["span"][0]), abs(mid - m["span"][1]))
        if d < best_d:
            best_d = d
            best = m
    return best


for st in kept_stretches:
    st["anchor"] = anchor_member(st)
    a, b = st["anchor"]["pair"]
    st["dim_key"] = "%s-%s" % tuple(sorted((a["w"]["id"], b["w"]["id"])))

desired = {}
for st in kept_stretches:
    if st["dim_key"] in desired:
        log("WARNING: two stretches share wall pair %s; only the first is dimensioned" % st["dim_key"])
        continue
    desired[st["dim_key"]] = st


def referenced_wall_ids(dim):
    try:
        refs = dim.References
    except Exception:
        return None
    ids = []
    try:
        for r in refs:
            ids.append(eid(r.ElementId))
    except Exception:
        try:
            for i in range(refs.Size):
                ids.append(eid(refs.get_Item(i).ElementId))
        except Exception:
            return None
    return sorted(ids)


existing_by_key = {}
stale = []
existing_typed = 0
for el in (
    FilteredElementCollector(doc, view.Id)
    .OfCategory(BuiltInCategory.OST_Dimensions)
    .WhereElementIsNotElementType()
    .ToElements()
):
    if not isinstance(el, Dimension):
        continue
    try:
        if el.DimensionType is None or el.DimensionType.Name != DIMENSION_TYPE_NAME:
            continue
    except Exception:
        continue
    existing_typed += 1
    ids = referenced_wall_ids(el)
    k = "%s-%s" % (ids[0], ids[1]) if ids and len(ids) == 2 else None
    if k is not None and k in desired and k not in existing_by_key:
        existing_by_key[k] = el
    else:
        stale.append(el)

missing = [st for k, st in desired.items() if k not in existing_by_key]
log("Existing %s dimensions in view: %d -> keep %d, delete %d, create %d" % (
    DIMENSION_TYPE_NAME, existing_typed, len(existing_by_key), len(stale), len(missing)))
log("")

if DRY_RUN:
    log("DRY RUN: nothing was created, moved or deleted.")
    OUT = report  # noqa: F841
else:
    tx = Transaction(doc, "Aisle width dimensions")
    tx.Start()
    failed = False
    try:
        for el in stale:
            doc.Delete(el.Id)
            log("deleted stale dimension %s" % eid(el.Id))

        obstacles = []
        for k, el in existing_by_key.items():
            bb = el.get_BoundingBox(view)
            if bb is not None:
                obstacles.append((bb.Min.X, bb.Min.Y, bb.Max.X, bb.Max.Y))

        step = ft(SLIDE_STEP_MM)
        for st in missing:
            m = st["anchor"]
            a, b = m["pair"]
            wa, wb = a["w"], b["w"]
            try:
                ref_a = Reference.ParseFromStableRepresentation(doc, wa["uid"] + ":-9999:1")
                ref_b = Reference.ParseFromStableRepresentation(doc, wb["uid"] + ":-9999:1")
            except Exception as exc:
                log("FAIL centre reference wall %s/%s: %s" % (wa["id"], wb["id"], exc))
                continue
            s_mid = (st["span"][0] + st["span"][1]) / 2.0
            z = wa["z"]
            if st["axis"] == "H":
                p1 = XYZ(s_mid, wa["c"], z)
                p2 = XYZ(s_mid, wb["c"], z)
                step_vec = (1.0, 0.0)
            else:
                p1 = XYZ(wa["c"], s_mid, z)
                p2 = XYZ(wb["c"], s_mid, z)
                step_vec = (0.0, 1.0)
            try:
                refs = ReferenceArray()
                refs.Append(ref_a)
                refs.Append(ref_b)
                line = Line.CreateBound(p1, p2)
                try:
                    dim = doc.Create.NewDimension(view, line, refs, dim_type)
                except Exception:
                    dim = doc.Create.NewDimension(view, line, refs)
                    try:
                        dim.DimensionType = dim_type
                    except Exception:
                        pass
            except Exception as exc:
                log("FAIL create dimension walls %s-%s: %s" % (wa["id"], wb["id"], exc))
                continue
            bb = dim.get_BoundingBox(view)
            box = (bb.Min.X, bb.Min.Y, bb.Max.X, bb.Max.Y) if bb is not None else None
            moved_to = None
            hits = False
            if box is not None:
                hits = any(boxes_intersect(box, o) for o in obstacles)
                if hits:
                    max_k = int((st["span"][1] - st["span"][0]) / (2.0 * step)) + 1
                    for k in range(1, max_k + 1):
                        done = False
                        for sign in (1.0, -1.0):
                            off = sign * k * step
                            centre = s_mid + off
                            if centre < st["span"][0] - 1e-6 or centre > st["span"][1] + 1e-6:
                                continue
                            cand_box = shift_box(box, step_vec[0] * off, step_vec[1] * off)
                            if any(boxes_intersect(cand_box, o) for o in obstacles):
                                continue
                            delta = XYZ(step_vec[0] * off, step_vec[1] * off, 0.0)
                            try:
                                ElementTransformUtils.MoveElement(doc, dim.Id, delta)
                            except Exception:
                                continue
                            box = cand_box
                            moved_to = centre
                            done = True
                            break
                        if done:
                            break
                obstacles.append(box)
            log("created dimension %s  %s  width %6.3f m  walls %s%s" % (
                eid(dim.Id), st["axis"], metres(st["width"]), st["key"],
                ("  (placed for clearance)" if moved_to is not None else "")))
            if box is not None and moved_to is None and hits:
                log("  no clear position on this stretch; left at midpoint")
    except Exception as exc:  # noqa: BLE001
        failed = True
        try:
            tx.RollBack()
        except Exception:
            pass
        log("FAILED and rolled back: %s" % exc)
    if not failed:
        tx.Commit()
        log("")
        log("Done.")
    log("")
    OUT = report  # noqa: F841
