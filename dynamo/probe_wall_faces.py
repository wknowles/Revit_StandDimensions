# ------------------------------------------------------------------
# aisle-width-dimensions :: probe  (tasks 1.1 and 1.2)
#
# Paste this whole file into a Dynamo "Python Script" node and run it
# with a plan view active. RevitPythonShell works too.
#
# It changes nothing except, at most, MAX_TEST_DIMENSIONS throwaway
# dimensions. Undo once afterwards to clear them.
#
# What it answers:
#   1. the exact wall type names in the model
#   2. which long faces of Open Wall - RX exist, with normals and offsets
#   3. what a ray from each face hits, how far, and whether the hit
#      carries a Reference that NewDimension accepts
#   4. how many gaps fall into each type pairing, which the bounding
#      rule of the spec is built on
# ------------------------------------------------------------------

WALL_TYPE_NAMES = ["Open Wall - RX", "Closed Wall - RX", "RX - Generic Venue Wall"]
MAX_WALLS = 200
MAX_TEST_DIMENSIONS = 2
SEARCH_LIMIT_M = 30.0
EPS_M = 0.002
FT_PER_M = 1.0 / 0.3048

import clr

clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")

from Autodesk.Revit.DB import *  # noqa: F403
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

doc = DocumentManager.Instance.CurrentDBDocument
report = []


def log(text=""):
    report.append(text)
    print(text)


def in_metres(feet):
    return round(feet * 0.3048, 3)


def element_id(el_id):
    # Revit 2027 removed IntegerValue; older versions have no Value
    return el_id.Value if hasattr(el_id, "Value") else el_id.IntegerValue


log("Revit %s" % doc.Application.VersionName)
log("Document: %s" % doc.Title)
log("Active view: %s (%s)" % (doc.ActiveView.Name, doc.ActiveView.ViewType))
log("")

# ---------------------------------------------------------------- 1
# wall type inventory: confirms the exact strings before anything else

type_names = sorted(
    {t.Name for t in FilteredElementCollector(doc).OfClass(WallType).ToElements()}
)
log("Wall types in the model (%d):" % len(type_names))
for name in type_names:
    log("  %s" % name)
missing = [n for n in WALL_TYPE_NAMES if n not in type_names]
log("Configured names not found: %s" % (missing if missing else "none"))
log("")

# ---------------------------------------------------------------- 2
# a 3D view for ray casting: ReferenceIntersector rejects anything
# else, and a section box would clip the rays, so prefer one without

v3d = None
for view in FilteredElementCollector(doc).OfClass(View3D).ToElements():
    if view.IsTemplate:
        continue
    if view.IsSectionBoxActive:
        continue
    v3d = view
    break
if v3d is None:
    for view in FilteredElementCollector(doc).OfClass(View3D).ToElements():
        if not view.IsTemplate:
            v3d = view
            break

can_ray = v3d is not None
if can_ray:
    log("Ray view: %s (section box active: %s)" % (v3d.Name, v3d.IsSectionBoxActive))
else:
    log("FATAL: no 3D view to ray cast from. Create one and rerun. Ray pass skipped.")
log("")

# ---------------------------------------------------------------- 3
# walls of the configured types, visible in the active view

walls = [
    w
    for w in FilteredElementCollector(doc, doc.ActiveView.Id)
    .OfCategory(BuiltInCategory.OST_Walls)
    .WhereElementIsNotElementType()
    .ToElements()
    if isinstance(w, Wall)
]
targets = [w for w in walls if w.WallType.Name in WALL_TYPE_NAMES]
if not can_ray:
    targets = []
log(
    "Walls visible in the view: %d, of the configured types: %d"
    % (len(walls), len(targets))
)
if len(targets) > MAX_WALLS:
    log("Truncating to the first %d." % MAX_WALLS)
    targets = targets[:MAX_WALLS]
log("")

opts = Options()
opts.ComputeReferences = True
opts.DetailLevel = ViewDetailLevel.Fine

intersector = None
if can_ray:
    intersector = ReferenceIntersector(
        ElementClassFilter(Wall), FindReferenceTarget.Face, v3d
    )

pair_counts = {}
face_rows = []
test_candidates = []
end_faces = 0
no_ref = 0

for wall in targets:
    loc = wall.Location
    if not isinstance(loc, LocationCurve):
        continue
    curve = loc.Curve
    direction = (curve.GetEndPoint(1) - curve.GetEndPoint(0)).Normalize()
    mid = curve.Evaluate(0.5, True)
    bbox = wall.get_BoundingBox(None)
    z_mid = (bbox.Min.Z + bbox.Max.Z) / 2.0
    centre = XYZ(mid.X, mid.Y, z_mid)

    for body in wall.get_Geometry(opts):
        solid = body if isinstance(body, Solid) else None
        if solid is None:
            continue
        for raw_face in solid.Faces:
            face = raw_face if isinstance(raw_face, PlanarFace) else None
            if face is None:
                continue
            normal = face.FaceNormal
            if abs(normal.Z) > 1e-6:
                continue  # horizontal face: top or bottom
            if abs(normal.DotProduct(direction)) > 0.01:
                end_faces += 1  # end cap, not a long face
                continue
            if face.Reference is None:
                no_ref += 1
                continue

            # which side of the location line this face sits on, so the
            # ray leaves the wall instead of entering it
            offset = (face.Origin - centre).DotProduct(normal)
            outward = normal if offset > 0 else normal.Negate()
            start = centre + outward * (abs(offset) + EPS_M * FT_PER_M)
            start = XYZ(start.X, start.Y, z_mid)

            hits = intersector.Find(start, outward)
            hit = None
            for candidate in hits:
                if candidate.Proximity > SEARCH_LIMIT_M * FT_PER_M:
                    break
                if candidate.GetReference().ElementId == wall.Id:
                    continue
                hit = candidate
                break

            side = "+" if offset > 0 else "-"
            if hit is None:
                note = "no hit within %gm" % SEARCH_LIMIT_M
                pair_counts[(wall.WallType.Name, "nothing")] = (
                    pair_counts.get((wall.WallType.Name, "nothing"), 0) + 1
                )
                face_rows.append((wall, side, offset, note))
                continue

            hit_id = hit.GetReference().ElementId
            hit_el = doc.GetElement(hit_id)
            if isinstance(hit_el, Wall):
                hit_type = hit_el.WallType.Name
            elif hit_el.Category is not None:
                hit_type = hit_el.Category.Name
            else:
                hit_type = "unknown"
            key = (wall.WallType.Name, hit_type)
            pair_counts[key] = pair_counts.get(key, 0) + 1
            note = "%s id %s, %gm" % (
                hit_type,
                element_id(hit_id),
                in_metres(hit.Proximity),
            )
            face_rows.append((wall, side, offset, note))
            if hit_type in WALL_TYPE_NAMES and len(test_candidates) < MAX_TEST_DIMENSIONS:
                test_candidates.append((wall, face, start, outward, hit, hit_type))

# ---------------------------------------------------------------- 4
# report

log(
    "Faces probed: %d (end caps skipped: %d, faces without a reference: %d)"
    % (len(face_rows), end_faces, no_ref)
)
log("")
log("%-10s %-18s %-3s %-9s %s" % ("wall", "type", "sd", "offset", "hit"))
for wall, side, offset, note in face_rows:
    log(
        "%-10s %-18s %-3s %-9.3f %s"
        % (element_id(wall.Id), wall.WallType.Name[:18], side, in_metres(offset), note)
    )
log("")

log("Gap pairings (source type -> hit type, count):")
for (src, dst), count in sorted(pair_counts.items()):
    log("  %-18s -> %-18s %d" % (src, dst, count))
log("")

# ---------------------------------------------------------------- 5
# task 1.2: does a dimension accept two ray-hit references?

log("Dimension test:")
if not isinstance(doc.ActiveView, ViewPlan):
    log("  SKIPPED: active view is %s, activate a plan view." % doc.ActiveView.ViewType)
elif not test_candidates:
    log("  SKIPPED: no pair of configured wall types was hit.")
else:
    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        for wall, face, start, outward, hit, hit_type in test_candidates:
            hit_point = start + outward * hit.Proximity
            references = ReferenceArray()
            references.Append(face.Reference)
            references.Append(hit.GetReference())
            try:
                line = Line.CreateBound(start, hit_point)
                dim = doc.Create.NewDimension(doc.ActiveView, line, references)
                value = dim.ValueString if hasattr(dim, "ValueString") else "?"
                log(
                    "  OK   wall %s -> %s, %gm, dimension %s reads %s"
                    % (
                        element_id(wall.Id),
                        hit_type,
                        in_metres(hit.Proximity),
                        element_id(dim.Id),
                        value,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                log(
                    "  FAIL wall %s -> %s, %gm: %s"
                    % (element_id(wall.Id), hit_type, in_metres(hit.Proximity), exc)
                )
    finally:
        TransactionManager.Instance.TransactionTaskDone()

log("")
log("Undo once to remove any test dimensions this created.")
OUT = report  # noqa: F841
