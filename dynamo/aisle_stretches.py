# ------------------------------------------------------------------
# aisle-width-dimensions :: pairing and stretches  (tasks 2.2, 2.3,
# 3.1, 3.2, 4.1, 4.2) -- REPORT ONLY, creates nothing.
#
# Paste into a Dynamo Python Script node with a plan view active.
#
# What it does:
#   1. classifies each long face of every configured wall: a room
#      100 mm along its outward normal means it looks into its own
#      stand and is dropped, no room means it looks into circulation
#   2. shoots a ray from each aisle-facing Open Wall face, keeps the
#      pairs where the opposite face is an Open Wall or a venue wall
#   3. records each pair's corridor, axial span and clear width
#   4. cuts and merges those spans into constant-width stretches
#   5. reports anomalies: walls with no room on either side (a stand
#      missing its room), gaps that hit a Closed wall, stretches under
#      the minimum, and overlapping pairs in one corridor
# ------------------------------------------------------------------

OPEN_TYPE = "Open Wall - RX"
VENUE_TYPE = "RX - Generic Venue Wall"
CLOSED_TYPE = "Closed Wall - RX"

OPPOSITE_TYPES = {OPEN_TYPE, VENUE_TYPE}
WALL_TYPES = {OPEN_TYPE, VENUE_TYPE, CLOSED_TYPE}

ROOM_PROBE_M = 0.1
EPS_M = 0.002
SEARCH_LIMIT_M = 30.0
MERGE_TOL_MM = 10.0
MIN_STRETCH_MM = 500.0
FT_PER_M = 1.0 / 0.3048
MM_PER_FT = 304.8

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


def room_at(point):
    try:
        room = doc.GetRoomAtPoint(point)
        return room if isinstance(room, Room) else None
    except Exception:
        return None


# ---------------------------------------------------------------- setup

views3d = [
    v
    for v in FilteredElementCollector(doc).OfClass(View3D).ToElements()
    if not v.IsTemplate and not v.IsSectionBoxActive
]
if not views3d:
    views3d = [
        v for v in FilteredElementCollector(doc).OfClass(View3D).ToElements() if not v.IsTemplate
    ]
if not views3d:
    raise Exception("No 3D view available for ray casting; create one and rerun.")

v3d = views3d[0]
log("Ray view: %s" % v3d.Name)
log("")

walls = [
    w
    for w in FilteredElementCollector(doc, doc.ActiveView.Id)
    .OfCategory(BuiltInCategory.OST_Walls)
    .WhereElementIsNotElementType()
    .ToElements()
    if isinstance(w, Wall) and w.WallType.Name in WALL_TYPES
]
log("Walls of the configured types in this view: %d" % len(walls))

opts = Options()
opts.ComputeReferences = True
opts.DetailLevel = ViewDetailLevel.Fine
intersector = ReferenceIntersector(ElementClassFilter(Wall), FindReferenceTarget.Face, v3d)

# ------------------------------------------------- 1. faces and classification

faces = []
for wall in walls:
    loc = wall.Location
    if not isinstance(loc, LocationCurve):
        continue
    curve = loc.Curve
    p0 = curve.GetEndPoint(0)
    p1 = curve.GetEndPoint(1)
    direction = (p1 - p0).Normalize()
    mid = curve.Evaluate(0.5, True)
    bbox = wall.get_BoundingBox(None)
    z_mid = (bbox.Min.Z + bbox.Max.Z) / 2.0
    centre = XYZ(mid.X, mid.Y, z_mid)

    wall_faces = []
    for body in wall.get_Geometry(opts):
        solid = body if isinstance(body, Solid) else None
        if solid is None:
            continue
        for raw in solid.Faces:
            face = raw if isinstance(raw, PlanarFace) else None
            if face is None:
                continue
            normal = face.FaceNormal
            if abs(normal.Z) > 1e-6:
                continue
            if abs(normal.DotProduct(direction)) > 0.01:
                continue  # end cap
            if face.Reference is None:
                continue
            offset = (face.Origin - centre).DotProduct(normal)
            probe_pt = centre + normal * (abs(offset) + ROOM_PROBE_M * FT_PER_M)
            start_pt = centre + normal * (abs(offset) + EPS_M * FT_PER_M)
            has_room = room_at(probe_pt) is not None
            wall_faces.append(
                {
                    "wall": wall,
                    "type": wall.WallType.Name,
                    "face": face,
                    "ref": face.Reference,
                    "normal": normal,
                    "origin": face.Origin,
                    "start": XYZ(start_pt.X, start_pt.Y, z_mid),
                    "facing": "stand" if has_room else "aisle",
                    "p0": p0,
                    "p1": p1,
                }
            )
    faces.extend(wall_faces)

# walls with no room on either side: a stand whose room is missing or
# does not touch its walls
by_wall = {}
for f in faces:
    by_wall.setdefault(eid(f["wall"].Id), []).append(f)
no_room = [
    wid
    for wid, fs in by_wall.items()
    if len(fs) == 2
    and all(f["facing"] == "aisle" for f in fs)
    and all(f["type"] != VENUE_TYPE for f in fs)  # venue walls never bound a room
]

aisle_faces = [f for f in faces if f["type"] == OPEN_TYPE and f["facing"] == "aisle"]
stand_faces = [f for f in faces if f["facing"] == "stand"]
log("Long faces: %d (aisle-facing Open Wall: %d, stand-facing: %d)" % (len(faces), len(aisle_faces), len(stand_faces)))
log("Walls with no room on either side (check these stands): %s" % (no_room if no_room else "none"))
log("")

# ------------------------------------------------- 2. rays and pairing

pairs = {}
excluded = []
both_sides = set()
for src in aisle_faces:
    hits = intersector.Find(src["start"], src["normal"])
    hit = None
    for cand in hits:
        if cand.Proximity > SEARCH_LIMIT_M * FT_PER_M:
            break
        if cand.GetReference().ElementId == src["wall"].Id:
            continue
        hit = cand
        break
    if hit is None:
        excluded.append((src, "nothing", 0.0))
        continue
    hit_id = hit.GetReference().ElementId
    hit_el = doc.GetElement(hit_id)
    hit_type = hit_el.WallType.Name if isinstance(hit_el, Wall) else str(hit_el.Category.Name)
    hit_pt = src["start"] + src["normal"] * hit.Proximity
    if hit_type not in OPPOSITE_TYPES or not isinstance(hit_el, Wall):
        excluded.append((src, hit_type, hit.Proximity))
        continue

    key = tuple(sorted((eid(src["wall"].Id), eid(hit_id))))
    if key in pairs:
        both_sides.add(key)  # the opposite face also reads as aisle-facing
        continue

    # canonical frame: nc is the perpendicular pointing to one fixed
    # half-plane, da runs along the walls
    nc = src["normal"] if (src["normal"].Y > 0 or (abs(src["normal"].Y) < 1e-9 and src["normal"].X > 0)) else src["normal"].Negate()
    da = XYZ(-nc.Y, nc.X, 0.0)
    if da.X < -1e-9 or (abs(da.X) < 1e-9 and da.Y < 0):
        da = da.Negate()

    c_src = src["origin"].DotProduct(nc)
    c_hit = hit_pt.DotProduct(nc)
    s_src = sorted(
        [src["p0"].DotProduct(da), src["p1"].DotProduct(da)]
    )
    hit_curve = hit_el.Location.Curve if isinstance(hit_el.Location, LocationCurve) else None
    if hit_curve is None:
        excluded.append((src, "non-linear hit", hit.Proximity))
        continue
    s_hit = sorted(
        [hit_curve.GetEndPoint(0).DotProduct(da), hit_curve.GetEndPoint(1).DotProduct(da)]
    )
    s0 = max(s_src[0], s_hit[0])
    s1 = min(s_src[1], s_hit[1])
    if s1 - s0 <= 1e-6:
        excluded.append((src, "no axial overlap", hit.Proximity))
        continue

    lo, hi = sorted([c_src, c_hit])
    sig = (
        round(nc.X, 3),
        round(nc.Y, 3),
        int(round(mm(lo))),
        int(round(mm(hi))),
    )
    pairs[key] = {
        "sig": sig,
        "s0": s0,
        "s1": s1,
        "width": hi - lo,
        "src": src,
        "hit_type": hit_type,
        "hit_id": eid(hit_id),
        "hit_ref": hit.GetReference(),
    }

log("Pairs kept: %d (of which seen from both sides: %d)" % (len(pairs), len(both_sides)))
for p in sorted(pairs.values(), key=lambda x: (x["sig"], x["s0"])):
    src = p["src"]
    log(
        "  corridor %-22s span %7.3f-%7.3f m  width %6.3f m  wall %s -> %s %s"
        % (
            "%s y=%s" % ("X" if abs(p["sig"][0]) < 1e-3 else "Y", p["sig"][2]),
            p["s0"] * 0.3048,
            p["s1"] * 0.3048,
            p["width"] * 0.3048,
            eid(src["wall"].Id),
            p["hit_type"][:12],
            p["hit_id"],
        )
    )
log("")

log("Gaps not dimensioned (source Open Wall face -> what it hit):")
if not excluded:
    log("  none")
for src, what, dist in excluded[:40]:
    log("  wall %s -> %s at %sm" % (eid(src["wall"].Id), what, round(dist * 0.3048, 3)))
if len(excluded) > 40:
    log("  ... %d more" % (len(excluded) - 40))
log("")

# ------------------------------------------------- 3. stretches

corridors = {}
for p in pairs.values():
    corridors.setdefault(p["sig"], []).append(p)

stretches = []
overlaps = []
for sig, ivs in corridors.items():
    ivs.sort(key=lambda x: x["s0"])
    current = None
    for iv in ivs:
        if current is None:
            current = dict(iv)
            continue
        if iv["s0"] < current["s1"] - 1e-6:
            overlaps.append((sig, current, iv))
        if (
            iv["s0"] <= current["s1"] + 1e-6
            and abs(iv["width"] - current["width"]) * MM_PER_FT <= MERGE_TOL_MM
        ):
            current["s1"] = max(current["s1"], iv["s1"])
        else:
            stretches.append(current)
            current = dict(iv)
    if current is not None:
        stretches.append(current)

kept = []
dropped = []
for st in stretches:
    if mm(st["s1"] - st["s0"]) < MIN_STRETCH_MM:
        dropped.append(st)
    else:
        kept.append(st)

log("Stretches: %d constant-width, %d dropped under %g mm" % (len(kept), len(dropped), MIN_STRETCH_MM))
for st in sorted(kept, key=lambda x: (x["sig"], x["s0"])):
    log(
        "  %-22s %7.3f-%7.3f m  width %6.3f m  from wall %s"
        % (
            "%s y=%s" % ("X" if abs(st["sig"][0]) < 1e-3 else "Y", st["sig"][2]),
            st["s0"] * 0.3048,
            st["s1"] * 0.3048,
            st["width"] * 0.3048,
            eid(st["src"]["wall"].Id),
        )
    )
if dropped:
    log("Dropped (too short):")
    for st in dropped:
        log(
            "  %-22s %7.3f-%7.3f m  %6.1f mm"
            % (
                "%s y=%s" % ("X" if abs(st["sig"][0]) < 1e-3 else "Y", st["sig"][2]),
                st["s0"] * 0.3048,
                st["s1"] * 0.3048,
                mm(st["s1"] - st["s0"]),
            )
        )
if overlaps:
    log("Overlapping pairs in one corridor (anomaly, %d):" % len(overlaps))
    for sig, a, b in overlaps[:20]:
        log("  %s: wall %s and wall %s overlap" % (sig, eid(a["src"]["wall"].Id), eid(b["src"]["wall"].Id)))

OUT = report  # noqa: F841
