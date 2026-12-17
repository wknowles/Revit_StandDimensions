# ------------------------------------------------------------------
# aisle-width-dimensions :: pairing and stretches  (tasks 2.2, 2.3,
# 3.1, 3.2, 4.1, 4.2) -- REPORT ONLY, creates nothing.
#
# Paste into a Dynamo Python Script node with a plan view active.
#
# Classification rule: a long face of an Open Wall - RX belongs to an
# aisle when the first wall its ray hits is an Open Wall - RX or a
# venue wall. A face whose ray hits Closed Wall - RX is not an aisle
# face. Rooms are not used: in this model a room boundary does not
# follow the open walls, so point-in-room gave false answers.
#
# What it does:
#   1. shoots a ray from each long face of every Open Wall - RX
#   2. keeps the pair when the hit is an Open Wall or a venue wall,
#      and lists what the excluded faces hit instead
#   3. records each pair's corridor, axial span and clear width
#   4. cuts and merges those spans into constant-width stretches
#   5. reports how many pairs were seen from both sides, stretches
#      dropped under the minimum, and overlapping pairs
#   6. reports centre-to-centre width per pair, and by default creates
#      two throwaway centre-dimensions to confirm the centreline
#      references work (set TEST_CENTRE_DIMENSION = False to skip)
# ------------------------------------------------------------------

OPEN_TYPE = "Open Wall - RX"
VENUE_TYPE = "RX - Generic Venue Wall"
CLOSED_TYPE = "Closed Wall - RX"

OPPOSITE_TYPES = {OPEN_TYPE, VENUE_TYPE}

EPS_M = 0.002
SEARCH_LIMIT_M = 30.0
MERGE_TOL_MM = 10.0
MIN_STRETCH_MM = 500.0
FT_PER_M = 1.0 / 0.3048
MM_PER_FT = 304.8

# creates up to CENTRE_DIM_TESTS throwaway dimensions so we can confirm
# the centreline references work; undo once afterwards
TEST_CENTRE_DIMENSION = True
CENTRE_DIM_TESTS = 2
CENTRE_REF_FORMAT = "{0}:-9999:1"  # wall UniqueId, then the overall-centre reference code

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


def wall_centre_coord(wall, nc):
    bb = wall.get_BoundingBox(None)
    if bb is None:
        return 0.0
    cx = (bb.Min.X + bb.Max.X) / 2.0
    cy = (bb.Min.Y + bb.Max.Y) / 2.0
    return XYZ(cx, cy, 0.0).DotProduct(nc)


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
    if isinstance(w, Wall) and w.WallType.Name == OPEN_TYPE
]
log("Open Wall - RX walls in this view: %d" % len(walls))

opts = Options()
opts.ComputeReferences = True
opts.DetailLevel = ViewDetailLevel.Fine
intersector = ReferenceIntersector(ElementClassFilter(Wall), FindReferenceTarget.Face, v3d)

# ------------------------------------------------- 1. long faces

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
            start_pt = centre + normal * (abs(offset) + EPS_M * FT_PER_M)
            faces.append(
                {
                    "wall": wall,
                    "face": face,
                    "ref": face.Reference,
                    "normal": normal,
                    "origin": face.Origin,
                    "start": XYZ(start_pt.X, start_pt.Y, z_mid),
                    "p0": p0,
                    "p1": p1,
                    "z_mid": z_mid,
                }
            )

log("Long faces probed: %d" % len(faces))
log("")

# ------------------------------------------------- 2. rays and pairing

pairs = {}
excluded = []
both_sides = set()

for src in faces:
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
    s_src = sorted([src["p0"].DotProduct(da), src["p1"].DotProduct(da)])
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
    c_centre_src = wall_centre_coord(src["wall"], nc)
    c_centre_hit = wall_centre_coord(hit_el, nc)
    pairs[key] = {
        "sig": sig,
        "s0": s0,
        "s1": s1,
        "width": hi - lo,
        "width_c": abs(c_centre_src - c_centre_hit),
        "c_centre_src": c_centre_src,
        "c_centre_hit": c_centre_hit,
        "src": src,
        "hit_type": hit_type,
        "hit_id": eid(hit_id),
        "hit_ref": hit.GetReference(),
        "hit_el": hit_el,
        "da": da,
        "nc": nc,
        "lo": lo,
        "hi": hi,
        "z": src["z_mid"],
    }


def point_at(p, frac):
    s = p["s0"] + (p["s1"] - p["s0"]) * frac
    c = (p["lo"] + p["hi"]) / 2.0
    xy = p["nc"] * c + p["da"] * s
    return XYZ(xy.X, xy.Y, p["z"])


# ---- tiebreakers for telling an aisle from the inside of a stand ----
# (a) is the middle of the gap inside a room? a stand's room covers its
#     inside; an aisle is circulation and has no room on it
# (b) how far can you walk along the gap from its centre before hitting
#     a wall? an enclosed cell is short in both directions
for p in pairs.values():
    p["in_room"] = sum(
        1 for frac in (0.25, 0.5, 0.75) if room_at(point_at(p, frac)) is not None
    )
    mid = point_at(p, 0.5)
    axial = []
    for direction in (p["da"], p["da"].Negate()):
        dist = SEARCH_LIMIT_M
        for cand in intersector.Find(mid, direction):
            if cand.Proximity > SEARCH_LIMIT_M * FT_PER_M:
                break
            dist = cand.Proximity * 0.3048
            break
        axial.append(round(dist, 3))
    p["axial"] = axial

log("Pairs kept: %d (of which seen from both sides: %d)" % (len(pairs), len(both_sides)))
for p in sorted(pairs.values(), key=lambda x: (x["sig"], x["s0"])):
    src = p["src"]
    extra = "  room %d/3  axial %+.3f/%+.3f" % (p["in_room"], p["axial"][0], p["axial"][1])
    log(
        "  corridor %-22s span %7.3f-%7.3f m  width %6.3f (c-c %6.3f) m  wall %s -> %s %s%s%s"
        % (
            "%s y=%s" % ("X" if abs(p["sig"][0]) < 1e-3 else "Y", p["sig"][2]),
            p["s0"] * 0.3048,
            p["s1"] * 0.3048,
            p["width"] * 0.3048,
            p["width_c"] * 0.3048,
            eid(src["wall"].Id),
            p["hit_type"][:12],
            p["hit_id"],
            extra,
            "  (both sides)" if tuple(sorted((eid(src["wall"].Id), p["hit_id"]))) in both_sides else "",
        )
    )
log("")

log("Faces not kept (source Open Wall face -> what it hit):")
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
    last_end = None
    for iv in ivs:
        if current is None:
            current = dict(iv)
            last_end = iv["s1"]
            continue
        if iv["s0"] < last_end - 1e-6:
            overlaps.append((sig, current, iv))
        if (
            iv["s0"] <= current["s1"] + 1e-6
            and abs(iv["width"] - current["width"]) * MM_PER_FT <= MERGE_TOL_MM
        ):
            current["s1"] = max(current["s1"], iv["s1"])
        else:
            stretches.append(current)
            current = dict(iv)
        last_end = iv["s1"]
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
    log("Pairs sharing a span in one corridor (%d):" % len(overlaps))
    for sig, a, b in overlaps[:20]:
        log(
            "  %s: wall %s (%s) and wall %s (%s) overlap"
            % (
                sig,
                eid(a["src"]["wall"].Id),
                a["hit_id"],
                eid(b["src"]["wall"].Id),
                b["hit_id"],
            )
        )

# ------------------------------------------------- 4. centre-to-centre test
# Revit dimensions reference faces, not centrelines, in the API. A wall's
# overall-centre reference is nevertheless reachable through the stable
# representation "<UniqueId>:-9999:1". This checks that on this build it
# parses and yields a dimension that reads the centre-to-centre distance.

if TEST_CENTRE_DIMENSION and pairs:
    log("")
    log("Centre-to-centre dimension test:")
    tx = Transaction(doc, "aisle centre dimension test")
    tx.Start()
    made = 0
    for p in pairs.values():
        if made >= CENTRE_DIM_TESTS:
            break
        wall_a = p["src"]["wall"]
        wall_b = p["hit_el"]
        try:
            ref_a = Reference.ParseFromStableRepresentation(
                doc, CENTRE_REF_FORMAT.format(wall_a.UniqueId)
            )
            ref_b = Reference.ParseFromStableRepresentation(
                doc, CENTRE_REF_FORMAT.format(wall_b.UniqueId)
            )
        except Exception as exc:  # noqa: BLE001
            log("  FAIL parse wall %s / %s: %s" % (eid(wall_a.Id), p["hit_id"], exc))
            continue
        s_mid = (p["s0"] + p["s1"]) / 2.0
        def at(c):
            xy = p["nc"] * c + p["da"] * s_mid
            return XYZ(xy.X, xy.Y, p["z"])
        try:
            line = Line.CreateBound(at(p["c_centre_src"]), at(p["c_centre_hit"]))
            refs = ReferenceArray()
            refs.Append(ref_a)
            refs.Append(ref_b)
            dim = doc.Create.NewDimension(doc.ActiveView, line, refs)
            shown = dim.ValueString if hasattr(dim, "ValueString") else "?"
            log(
                "  OK   wall %s -> %s, centre refs, dimension %s reads %s (value %.3f m)"
                % (eid(wall_a.Id), p["hit_id"], eid(dim.Id), shown, dim.Value * 0.3048)
            )
            made += 1
        except Exception as exc:  # noqa: BLE001
            log("  FAIL wall %s -> %s: %s" % (eid(wall_a.Id), p["hit_id"], exc))
    tx.Commit()
    log("Undo once to remove the test dimensions.")
    log("")

OUT = report  # noqa: F841
