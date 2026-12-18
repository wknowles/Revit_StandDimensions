#!/usr/bin/env python3
"""Stub-run dynamo/aisle_dimensions.py against Test_Event's dumped geometry.

Fakes just enough of the Revit API (common, persistence, transactions) to
execute the real script twice inside plain Python and check:
  - run 1 creates 7 dimensions for the 7 aisles
  - run 2 creates 0 and deletes 0 (reconcile keeps everything)
  - a run after deleting a wall drops the affected dimension only

Usage: python3 prototype/stub_run.py
"""

import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import aisle_detector as proto  # noqa: E402

FT = 1.0 / 0.3048
TYPE_NAMES = {"O": "Open Wall - RX", "C": "Closed Wall - RX", "V": "RX - Generic Venue Wall"}


class Id(object):
    def __init__(self, v):
        self.Value = v


class XYZ(object):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = x, y, z


class BBox(object):
    def __init__(self, x0, y0, x1, y1, z0=0.0, z1=9.0):
        self.Min = XYZ(x0, y0, z0)
        self.Max = XYZ(x1, y1, z1)


class Curve(object):
    def __init__(self, p0, p1):
        self.p0, self.p1 = p0, p1

    def GetEndPoint(self, i):
        return self.p0 if i == 0 else self.p1


class LocationCurve(object):
    def __init__(self, curve):
        self.Curve = curve


class Param(object):
    def __init__(self, value=None):
        self.value = value

    def AsString(self):
        return self.value

    def Set(self, value):
        self.value = value


class Wall(object):
    def __init__(self, wid, tname, x0, y0, x1, y1):
        self.Id = Id(wid)
        self.UniqueId = "uid-%d" % wid
        self.WallType = types.SimpleNamespace(Name=tname)
        self.Location = LocationCurve(Curve(XYZ(x0, y0), XYZ(x1, y1)))
        self.Width = 0.005 * FT
        self._bbox = BBox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

    def get_BoundingBox(self, view):
        return self._bbox


class Segment(object):
    def __init__(self, a, b):
        self._c = Curve(a, b)

    def GetCurve(self):
        return self._c


class Room(object):
    def __init__(self, x0, x1, y0, y1):
        self.Area = 1.0 * FT * FT
        a, b, c, d = XYZ(x0, y0), XYZ(x1, y0), XYZ(x1, y1), XYZ(x0, y1)
        self._loops = [[Segment(a, b), Segment(b, c), Segment(c, d), Segment(d, a)]]

    def GetBoundarySegments(self, opts):
        return self._loops


class DimensionType(object):
    def __init__(self, name, did):
        self.Name = name
        self.Id = Id(did)


class Dimension(object):
    def __init__(self, did, line, refs, dim_type=None):
        self.Id = Id(did)
        self.line = line
        self.DimensionType = dim_type
        self.References = list(refs.items) if refs is not None else []
        self._comment = Param(None)
        self.moved = XYZ()

    def ChangeTypeId(self, tid):
        pass

    def get_Parameter(self, bip):
        return self._comment

    def LookupParameter(self, name):
        return None

    def get_BoundingBox(self, view):
        xs = [self.line.p0.X, self.line.p1.X]
        ys = [self.line.p0.Y, self.line.p1.Y]
        padx = 0.0 if abs(xs[0] - xs[1]) < 1e-9 else 0.0
        pady = 0.0 if abs(ys[0] - ys[1]) < 1e-9 else 0.0
        # text sits beside the line: give horizontal dims height, vertical dims width
        if abs(xs[0] - xs[1]) < 1e-9:  # vertical line
            padx = 0.6
        else:
            pady = 0.6
        m = self.moved
        return BBox(min(xs) - padx + m.X, min(ys) - pady + m.Y,
                    max(xs) + padx + m.X, max(ys) + pady + m.Y)


class Reference(object):
    def __init__(self, s=None, el_id=None):
        self.s = s
        self.ElementId = Id(el_id if el_id is not None else 0)

    @staticmethod
    def ParseFromStableRepresentation(doc, s):
        try:
            uid_part = s.split(":")[0]
            el_id = int(uid_part.split("-")[1])
        except Exception:
            el_id = 0
        return Reference(s, el_id)


class ReferenceArray(object):
    def __init__(self):
        self.items = []

    def Append(self, r):
        self.items.append(r)
        return True


class Line(object):
    def __init__(self, p0, p1):
        self.p0, self.p1 = p0, p1

    @staticmethod
    def CreateBound(p0, p1):
        return Line(p0, p1)


class Transaction(object):
    def __init__(self, doc, name):
        self.doc = doc

    def Start(self):
        pass

    def Commit(self):
        pass

    def RollBack(self):
        pass


class ElementTransformUtils(object):
    @staticmethod
    def MoveElement(doc, dim_id, delta):
        for d in doc.dims:
            if d.Id.Value == dim_id.Value:
                d.moved = XYZ(d.moved.X + delta.X, d.moved.Y + delta.Y, 0.0)
                return


class BuiltInCategory(object):
    OST_Walls = "walls"
    OST_Rooms = "rooms"
    OST_Dimensions = "dimensions"


class BuiltInParameter(object):
    ALL_MODEL_INSTANCE_COMMENTS = "comments"


class SpatialElementBoundaryOptions(object):
    pass


class FilteredElementCollector(object):
    def __init__(self, doc, view_id=None):
        self.doc = doc
        self.kind = None

    def OfCategory(self, cat):
        self.kind = cat
        return self

    def OfClass(self, cls):
        self.kind = cls
        return self

    def WhereElementIsNotElementType(self):
        return self

    def ToElements(self):
        if self.kind == BuiltInCategory.OST_Walls:
            return list(self.doc.walls)
        if self.kind == BuiltInCategory.OST_Rooms:
            return list(self.doc.rooms)
        if self.kind == BuiltInCategory.OST_Dimensions:
            return list(self.doc.dims)
        if self.kind == DimensionType:
            return list(self.doc.dim_types)
        return []


class ViewPlan(object):
    pass


class Doc(object):
    def __init__(self):
        view = ViewPlan()
        view.Name = "Floor Plan"
        view.ViewType = "FloorPlan"
        view.IsTemplate = False
        view.Id = Id(1)
        self.ActiveView = view
        self.Create = types.SimpleNamespace(NewDimension=self.new_dim)
        self.walls, self.rooms, self.dims = [], [], []
        self.dim_types = [DimensionType("Aisle Widths", 900)]
        self.next_id = 500000

    def new_dim(self, view, line, refs, dim_type=None):
        if abs(line.p0.X - line.p1.X) < 1e-9 and abs(line.p0.Y - line.p1.Y) < 1e-9:
            raise Exception("zero length")
        self.next_id += 1
        d = Dimension(self.next_id, line, refs, dim_type)
        self.dims.append(d)
        return d

    def Delete(self, dim_id):
        self.dims = [d for d in self.dims if d.Id.Value != dim_id.Value]


DOC = Doc()


def build_model():
    for wid, kind, x0, y0, x1, y1 in proto.WALLS:
        DOC.walls.append(Wall(wid, TYPE_NAMES[kind], x0 * FT, y0 * FT, x1 * FT, y1 * FT))
    for x0, x1, y0, y1 in proto.ROOMS:
        DOC.rooms.append(Room(x0 * FT, x1 * FT, y0 * FT, y1 * FT))


def install_stubs():
    clr = types.ModuleType("clr")
    clr.AddReference = lambda name: None
    sys.modules["clr"] = clr

    for name in ("Autodesk", "Autodesk.Revit"):
        sys.modules[name] = types.ModuleType(name)
    db = types.ModuleType("Autodesk.Revit.DB")
    for obj in (XYZ, BBox, Curve, LocationCurve, Param, Wall, Room, DimensionType, Dimension,
                Reference, ReferenceArray, Line, Transaction, ElementTransformUtils,
                BuiltInCategory, BuiltInParameter, SpatialElementBoundaryOptions,
                FilteredElementCollector, ViewPlan):
        setattr(db, obj.__name__, obj)
    arch = types.ModuleType("Autodesk.Revit.DB.Architecture")
    arch.Room = Room
    sys.modules["Autodesk.Revit.DB"] = db
    sys.modules["Autodesk.Revit.DB.Architecture"] = arch

    rs = types.ModuleType("RevitServices")
    pers = types.ModuleType("RevitServices.Persistence")
    pers.DocumentManager = types.SimpleNamespace(
        Instance=types.SimpleNamespace(CurrentDBDocument=DOC)
    )
    sys.modules["RevitServices"] = rs
    sys.modules["RevitServices.Persistence"] = pers


def run_script():
    install_stubs()
    path = os.path.join(ROOT, "dynamo", "aisle_dimensions.py")
    with open(path) as fh:
        code = fh.read()
    env = {"__name__": "__main__"}
    exec(compile(code, path, "exec"), env)
    return env


def main():
    build_model()
    env1 = run_script()
    rep1 = env1["OUT"]
    created = [l for l in rep1 if l.startswith("created dimension")]
    print("RUN 1: %d dimensions created" % len(created))
    for l in created:
        print("  " + l)

    env2 = run_script()
    rep2 = env2["OUT"]
    created2 = [l for l in rep2 if l.startswith("created dimension")]
    deleted2 = [l for l in rep2 if l.startswith("deleted") and not l.startswith("deleted stale dimension %s")]
    print("RUN 2: created %d, total dims %d" % (len(created2), len(DOC.dims)))
    for l in rep2:
        if l.startswith(("Existing stamped", "Stretches: ")):
            print("  " + l)

    # delete one aisle-bounding wall (386402) and re-run: its dimension should go
    DOC.walls = [w for w in DOC.walls if w.Id.Value != 386402]
    env3 = run_script()
    rep3 = env3["OUT"]
    created3 = [l for l in rep3 if l.startswith("created dimension")]
    deleted3 = [l for l in rep3 if l.startswith("deleted stale")]
    print("RUN 3 (after removing wall 386402): created %d, deleted %d, total dims %d" % (
        len(created3), len(deleted3), len(DOC.dims)))
    for l in rep3:
        if l.startswith(("Existing stamped", "Stretches: ")):
            print("  " + l)
    for l in rep3:
        if l.startswith("  Aisle-facing") or l.startswith("Open walls with both"):
            print("  " + l)


if __name__ == "__main__":
    main()
