# ------------------------------------------------------------------
# aisle-width-dimensions :: plan dump (diagnostic, read-only)
#
# Why this exists: the midpoint-ray pairing reported 28 stretches on
# Test_Event while the model has 7 aisles (9, 5, 5, 4, 4, 3, 3 m).
# It misses aisles whose opposite wall is not directly across a wall
# midpoint (no 3 m or 4 m aisle came out) and it pairs across stand
# interiors and open space. The method needs redesigning, and to
# design it we need the plan geometry itself, not more ray samples.
#
# Paste into a Dynamo Python Script node with a plan view active.
# Prints:
#   WALL <id> <type> (x0,y0) -> (x1,y1)     plan endpoints, metres
#   ROOM <id> "<name>" area <m2>            placed rooms only
#     loop: (x,y) (x,y) ...                 boundary vertices, metres
# Coordinates are model coordinates converted from feet to metres.
# ------------------------------------------------------------------

MAX_WALLS = 500
MAX_ROOMS = 500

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


def xy(point):
    return "(%.3f, %.3f)" % (point.X * 0.3048, point.Y * 0.3048)


log("View: %s" % doc.ActiveView.Name)

walls = [
    w
    for w in FilteredElementCollector(doc, doc.ActiveView.Id)
    .OfCategory(BuiltInCategory.OST_Walls)
    .WhereElementIsNotElementType()
    .ToElements()
    if isinstance(w, Wall)
]
log("Walls in view: %d" % len(walls))
for wall in walls[:MAX_WALLS]:
    loc = wall.Location
    if not isinstance(loc, LocationCurve):
        continue
    curve = loc.Curve
    log(
        "WALL %s %s %s -> %s"
        % (
            eid(wall.Id),
            wall.WallType.Name,
            xy(curve.GetEndPoint(0)),
            xy(curve.GetEndPoint(1)),
        )
    )
if len(walls) > MAX_WALLS:
    log("... %d walls not printed" % (len(walls) - MAX_WALLS))

rooms = [
    r
    for r in FilteredElementCollector(doc)
    .OfCategory(BuiltInCategory.OST_Rooms)
    .WhereElementIsNotElementType()
    .ToElements()
    if isinstance(r, Room) and r.Area > 0.0
]
log("")
log("Placed rooms: %d" % len(rooms))
opts = SpatialElementBoundaryOptions()
for room in rooms[:MAX_ROOMS]:
    name_par = room.get_Parameter(BuiltInParameter.ROOM_NAME)
    name = name_par.AsString() if name_par is not None else ""
    number_par = room.get_Parameter(BuiltInParameter.ROOM_NUMBER)
    number = number_par.AsString() if number_par is not None else ""
    log(
        "ROOM %s %s \"%s\" area %.2f"
        % (eid(room.Id), number, name, room.Area * 0.09290304)
    )
    try:
        loops = room.GetBoundarySegments(opts)
    except Exception as exc:  # noqa: BLE001
        log("  loops unavailable: %s" % exc)
        continue
    for loop in loops:
        pts = [xy(seg.GetCurve().GetEndPoint(0)) for seg in loop]
        log("  loop: %s" % " ".join(pts))
if len(rooms) > MAX_ROOMS:
    log("... %d rooms not printed" % (len(rooms) - MAX_ROOMS))

OUT = report  # noqa: F841
