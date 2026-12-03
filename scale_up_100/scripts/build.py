"""Generate nominal FreeCAD parts, assemblies, review meshes, and CAD checks."""
import csv
import itertools
import json
import math
import re
import struct
import sys
from pathlib import Path

import FreeCAD as App
import MeshPart
import Part

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / "design.json").read_text())
V = App.Vector
EPS = 1e-6
Z = V(0, 0, 1)
BOLTS = [(side * P["rod_x"], sign * y)
         for side, sign, y in itertools.product((-1, 1), (-1, 1), P["rod_y"])]
COLORS = {"frame": "#bbc6cb", "anode": "#be7e31", "cathode": "#788e9c",
          "endplate": "#344355", "insulator": "#e6b451", "seal": "#c3423e",
          "rod": "#a3a8ad", "washer": "#b9c2c6", "nut": "#8493a0",
          "pin": "#bbad84", "branch": "#55a7ad", "header": "#2d737f",
          "main_tube": "#55a7ad"}


def rounded_wire(size, r, z=0):
    h, c = size / 2, size / 2 - r
    q = r / math.sqrt(2)
    corners = [
        ((c, -h), (c+q, -c-q), (h, -c)),
        ((h, c), (c+q, c+q), (c, h)),
        ((-c, h), (-c-q, c+q), (-h, c)),
        ((-h, -c), (-c-q, -c-q), (-c, -h)),
    ]
    arcs = [tuple(V(x, y, z) for x, y in corner) for corner in corners]
    edges = []
    for index, (a, b, c) in enumerate(arcs):
        edges += [Part.Arc(a, b, c).toShape(), Part.makeLine(c, arcs[(index+1) % 4][0])]
    return Part.Wire(edges)


def rounded(size, radius, thickness):
    return Part.Face(rounded_wire(size, radius)).extrude(Z * thickness)


def box(x, y, z, origin):
    return Part.makeBox(x, y, z, V(*origin))


def bore(diameter, length, origin, axis=Z):
    return Part.makeCylinder(diameter / 2, length, V(*origin), axis)


def move(shape, x=0, y=0, z=0):
    result = shape.copy()
    result.translate(V(x, y, z))
    return result


def drill_mounts(shape, thickness, blind=False):
    tools = [bore(P["rod_clearance"], thickness, (x, y, 0)) for x, y in BOLTS]
    pin_length = P["pin_seat"] if blind else thickness
    depth = thickness - pin_length
    tools += [bore(P["pin_clearance"], pin_length, (x, y, depth)) for x, y in P["pin_points"]]
    return shape.cut(tools).removeSplitter()


def frame_and_seal():
    f, g, w, d, s, r = (P[k] for k in
                         ("frame", "gap", "groove_w", "groove_d", "seal_center", "seal_r"))
    frame = drill_mounts(rounded(f, P["frame_r"], g), g)
    window = rounded(P["window"], P["window_r"], g)
    groove = rounded(s+w, r+w/2, d).cut(rounded(s-w, r-w/2, d))
    through = bore(P["branch_id"], f, (0, -f/2, g/2), V(0, 1, 0))
    frame = frame.cut([window, groove, move(groove, z=g-d), through]).removeSplitter()
    # Area-preserving ellipse swept around the tangent-continuous centerline.
    section_center = V(s/2, -s/2+r, d/2)
    ellipse = Part.Ellipse(section_center + V(P["seal_cs"]**2/(2*d), 0, 0),
                           section_center + V(0, 0, d/2), section_center)
    seal = rounded_wire(s, r).makePipeShell([Part.Wire([ellipse.toShape()])], True, False)
    return frame, seal, window, groove, through


def electrode(side):
    half = P["electrode"] / 2
    reach = P["ear_tip"] - half
    x = half if side == 1 else -P["ear_tip"]
    foil = rounded(P["electrode"], P["electrode_r"], P["foil"])
    ear = box(reach, P["ear_width"], P["foil"], (x, -P["ear_width"]/2, 0))
    return foil.fuse(ear).cut(bore(P["ear_hole"], P["foil"],
                               (side*(P["ear_tip"]-P["ear_hole_setback"]), 0, 0))).removeSplitter()


def plate(kind):
    f, t = P["frame"], P[kind]
    body = rounded(f, P["frame_r"], t)
    for x in (-f/2, f/2-P["notch_depth"]):
        body = body.cut(box(P["notch_depth"], P["notch_w"], t, (x, -P["notch_w"]/2, 0)))
    return drill_mounts(body, t, blind=(kind == "endplate"))


def tube(id_, od, length, origin, direction):
    return bore(od, length, origin, direction).cut(bore(id_, length, origin, direction))


def hardware(stack, active):
    rise = P["washer_t"] + P["nut_t"] + P["rod_projection"]
    washer = tube(P["rod_clearance"], P["washer_od"], P["washer_t"], (0, 0, 0), Z)
    radius = P["nut_af"] / math.sqrt(3)
    points = [V(radius * math.cos(i*math.pi/3), radius * math.sin(i*math.pi/3), 0)
              for i in range(6)]
    nut = Part.Face(Part.makePolygon(points + points[:1])).extrude(Z * P["nut_t"])
    nut = nut.cut(bore(P["rod"], P["nut_t"], (0, 0, 0)))
    for x, y in BOLTS:
        yield "rod", bore(P["rod"], stack+2*rise, (x, y, -rise))
        for z in (-P["washer_t"], stack):
            yield "washer", move(washer, x, y, z)
        for z in (-P["washer_t"]-P["nut_t"], stack+P["washer_t"]):
            yield "nut", move(nut, x, y, z)
    for x, y in P["pin_points"]:
        z = P["endplate"] - P["pin_engagement"]
        yield "pin", bore(P["pin"], active+2*(P["insulator"]+P["pin_engagement"]), (x, y, z))


def plumbing(axes):
    half = P["frame"]/2
    width = P["header_w"]
    low, high = axes[0]-P["header_end_margin"], axes[-1]+P["header_end_margin"]
    length = high-low
    for side in (-1, 1):
        direction = V(0, side, 0)
        face = side * (half + P["branch_length"])
        center = face + side * width/2
        for z in axes:
            yield "branch", tube(P["branch_id"], P["branch_od"], P["branch_length"],
                                 (0, side*half, z), direction)
        header = box(width, width, length, (-width/2, center-width/2, low))
        main_open = low if side == -1 else high
        main_axis = V(0, 0, -side)
        main_bore = bore(P["header_id"], length-P["header_blind_web"], (0, center, main_open), main_axis)
        branches = [bore(P["branch_id"], width/2, (0, face, z), direction) for z in axes]
        void = main_bore.fuse(branches)
        assert len(void.Solids) == 1 and void.isValid(), "Header bores must communicate"
        yield "header", header.cut(void).removeSplitter()
        yield "main_tube", tube(P["header_id"], P["main_tube_od"], P["main_tube_length"],
                                (0, center, main_open), -main_axis)


def geometric_checks(frame, seal, window, groove, through):
    p = P
    gap, d = p["gap"], p["groove_d"]
    assert all(n >= 3 and n % 2 for n in p["electrode_counts"])
    assert p["electrode"] == 100
    assert p["pin_engagement"] < p["pin_seat"] < p["endplate"]
    assert p["pin"] < p["pin_clearance"] and p["rod"] < p["rod_clearance"]
    seal_volume = seal.Volume
    metrics = {
        "window_to_inner_groove_xy_mm": (p["seal_center"]-p["groove_w"]-p["window"])/2,
        "foil_past_outer_groove_xy_mm": (p["electrode"]-p["seal_center"]-p["groove_w"])/2,
        "bore_to_groove_floor_mm": (gap-p["branch_id"])/2-d,
        "groove_to_groove_web_mm": gap-2*d,
        "branch_to_branch_od_clearance_mm": gap+p["foil"]-p["branch_od"],
        "rod_hole_to_frame_edge_mm": p["frame"]/2-p["rod_x"]-p["rod_clearance"]/2,
        "rod_hole_to_electrode_body_mm": p["rod_x"]-(p["electrode"]+p["rod_clearance"])/2,
        "washer_to_ear_y_mm": min(p["rod_y"])-(p["ear_width"]+p["washer_od"])/2,
        "branch_to_frame_face_mm": (gap-p["branch_od"])/2,
        "pin_to_blind_bottom_mm": p["pin_seat"]-p["pin_engagement"],
    }
    assert min(metrics.values()) > EPS, metrics
    assert p["ear_tip"] > p["frame"]/2
    assert p["seal_cs"]**2/d < p["groove_w"]
    assert abs(groove.common(seal).Volume-seal_volume) < EPS, "Seal must fit groove"
    assert frame.common(seal).Volume < EPS
    assert through.common(groove).Volume < EPS
    assert through.common(move(groove, z=gap-d)).Volume < EPS
    assert through.common(window).Volume > EPS
    assert frame.common(through).Volume < EPS
    target_area_ratio = window.Volume/gap/(50**2-(4-math.pi)*3**2)
    actual_area_ratio = p["branch_id"]**2  # Rev A branch diameter is 1 mm.
    assert actual_area_ratio >= 0.998*target_area_ratio
    assert p["header_id"]**2 >= (max(p["electrode_counts"])-1)*p["branch_id"]**2
    return metrics


def assemble(n, shapes, exploded=False):
    p = P
    step = p["explode_spacing"] if exploded else 0
    pitch = p["foil"] + p["gap"]
    base = p["endplate"] + p["insulator"]
    active = n*pitch-p["gap"]
    stack = 2*base+active
    items = [("endplate", shapes["endplate"]), ("insulator", move(shapes["insulator"], z=p["endplate"]+step))]
    axes = []
    for i in range(n):
        z = base+i*pitch+(2+2*i)*step
        kind = "cathode" if i % 2 == 0 else "anode"
        items.append((kind, move(shapes[kind], z=z)))
        if i < n-1:
            fz = z+p["foil"]+step
            items.extend([("frame", move(shapes["frame"], z=fz)),
                          ("seal", move(shapes["seal"], z=fz-(step/3))),
                          ("seal", move(shapes["seal"], z=fz+p["gap"]-p["groove_d"]+(step/3)))])
            axes.append(fz+p["gap"]/2)
    top = base+active+(2*n+1)*step
    upper = shapes["endplate"].copy()
    upper.rotate(V(0, 0, p["endplate"]/2), V(0, 1, 0), 180)
    items.extend([("insulator", move(shapes["insulator"], z=top)),
                  ("endplate", move(upper, z=top+p["insulator"]+step))])
    if not exploded:
        items.extend(hardware(stack, active))
        items.extend(plumbing(axes))
    return items, stack


def write_cad(name, items, directory):
    doc = App.newDocument(name)
    objects = []
    for kind, shape in items:
        obj = doc.addObject("Part::Feature", kind.title().replace("_", ""))
        obj.Label = f"{kind.replace('_', ' ').title()} {len(objects)+1:02d}"
        obj.Shape = shape
        rgb = tuple(int(COLORS[kind][i:i+2], 16)/255 for i in (1, 3, 5))
        if obj.ViewObject:
            obj.ViewObject.ShapeColor = rgb
        objects.append(obj)
    doc.recompute()
    doc.saveAs(str(directory / f"{name}.FCStd"))
    step_path = directory / f"{name}.step"
    Part.export(objects, str(step_path))
    content = step_path.read_bytes()
    step_path.write_bytes(re.sub(rb"[ \t]+(?=\r?$)", b"", content, flags=re.MULTILINE))
    readback = Part.read(str(step_path))
    assert readback.isValid() and len(readback.Solids) == len(items), name
    assert abs(readback.Volume-sum(s.Volume for _, s in items)) < 0.01, name
    App.closeDocument(doc.Name)


def mesh_payload(items, name, directory, stl=None):
    payload = []
    triangles = []
    for kind, shape in items:
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.09, AngularDeflection=0.28,
                                     Relative=False)
        assert mesh.isSolid(), kind
        coords = [[[round(coord, 5) for coord in pt] for pt in facet.Points]
                  for facet in mesh.Facets]
        payload.append([kind, COLORS[kind], coords])
        if stl:
            triangles.extend((facet.Normal, facet.Points) for facet in mesh.Facets)
    (directory / f"{name}.json").write_text(json.dumps(payload, separators=(",", ":")))
    if stl:
        with stl.open("wb") as file:
            file.write(b"Kolbe 100 mm engineering review".ljust(80, b"\0"))
            file.write(struct.pack("<I", len(triangles)))
            for n, points in triangles:
                file.write(struct.pack("<12fH", *n, *(coord for pt in points for coord in pt), 0))
    return sum(len(c) for _, _, c in payload)


def interference(items):
    for i, (kind, a) in enumerate(items):
        assert a.isValid() and len(a.Solids) == 1 and a.Volume > 0, (i, kind)
        for j, (other, b) in enumerate(items[:i]):
            bb1, bb2 = a.BoundBox, b.BoundBox
            if all(min(getattr(bb1, ax+"Max"), getattr(bb2, ax+"Max")) -
                   max(getattr(bb1, ax+"Min"), getattr(bb2, ax+"Min")) > EPS for ax in "XYZ"):
                overlap = a.common(b).Volume
                assert overlap < 1e-4, (i, j, kind, other, overlap)


def main():
    for folder in ("assemblies", "parts", "drawings", "validation", "renders"):
        (ROOT / folder).mkdir(exist_ok=True)
    mesh_dir = Path(sys.argv[1])
    mesh_dir.mkdir(parents=True, exist_ok=True)
    frame, seal, window, groove, through = frame_and_seal()
    shapes = {"frame": frame, "seal": seal, "anode": electrode(1), "cathode": electrode(-1),
              "insulator": plate("insulator"), "endplate": plate("endplate")}
    metrics = geometric_checks(frame, seal, window, groove, through)
    for kind in ("anode", "cathode"):
        footprint = rounded(P["seal_center"]+P["groove_w"],
                            P["seal_r"]+P["groove_w"]/2, P["foil"])
        assert abs(shapes[kind].common(footprint).Volume-footprint.Volume) < EPS
    foil_size = (P["electrode"]/2+P["ear_tip"], P["electrode"], P["foil"])
    sizes = {"anode": foil_size, "cathode": foil_size,
             "frame": (P["frame"], P["frame"], P["gap"]),
             "endplate": (P["frame"], P["frame"], P["endplate"]),
             "insulator": (P["frame"], P["frame"], P["insulator"])}
    for kind, expected in sizes.items():
        bounds = shapes[kind].BoundBox
        assert all(abs(actual-e) < EPS for actual, e in zip((bounds.XLength, bounds.YLength, bounds.ZLength), expected))
    for kind, shape in shapes.items():
        write_cad(kind, [(kind, shape)], ROOT / "parts")
    variants = []
    for n in P["electrode_counts"]:
        name = f"kolbe_{n}"
        items, stack = assemble(n, shapes)
        interference(items)
        stack_shapes = [shape for kind, shape in items if kind in ("frame", "anode", "cathode", "endplate", "insulator")]
        assert abs(Part.makeCompound(stack_shapes).BoundBox.ZLength-stack) < EPS
        write_cad(name, items, ROOT / "assemblies")
        with (ROOT / "drawings" / f"BOM_{n}.csv").open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            bom(writer, items)
        stl = (ROOT / "renders" / "kolbe_5.stl") if n == 5 else None
        triangles = mesh_payload(items, name, mesh_dir, stl)
        bounds = Part.makeCompound([shape for _, shape in items]).BoundBox
        variants.append({"electrodes": n, "channels": n-1, "physical_stack_mm": round(stack, 2),
                         "envelope_mm": [round(v, 3) for v in (bounds.XLength, bounds.YLength, bounds.ZLength)],
                         "valid_solids_and_step_readback_count": len(items), "mesh_triangles": triangles,
                         "positive_volume_interferences": 0})
    exploded, _ = assemble(5, shapes, exploded=True)
    write_cad("kolbe_5_exploded", exploded, ROOT / "assemblies")
    mesh_payload(exploded, "kolbe_5_exploded", mesh_dir)
    mesh_payload([("frame", frame)], "frame", mesh_dir)
    negatives = {}
    for key, bad in {"electrode_counts": [4], "branch_id": 3, "groove_w": 16,
                     "rod_x": 43, "electrode": 90}.items():
        before = P[key]
        P[key] = bad
        try:
            geometric_checks(frame, seal, window, groove, through)
        except AssertionError:
            negatives[key] = "rejected"
        finally:
            P[key] = before
    assert len(negatives) == 5
    report = {"status": P["status"], "freecad": App.Version()[:3], "nominal_clearances_mm": metrics,
              "negative_inputs": negatives, "variants": variants,
              "scope": "Nominal CAD solids, STEP round-trip, mesh closure, geometry only"}
    (ROOT / "validation" / "geometry.json").write_text(json.dumps(report, indent=2)+"\n")


def bom(writer, items):
    p = P
    descriptions = {
        "anode": f'{p["electrode"]} square x {p["foil"]}, tab +X',
        "cathode": f'{p["electrode"]} square x {p["foil"]}, tab -X',
        "frame": f'{p["frame"]} square x {p["gap"]}, {p["window"]} window, paired grooves and Y bores',
        "seal": f'{p["seal_center"]} square R{p["seal_r"]}, free CS {p["seal_cs"]}, compressed to {p["groove_d"]}',
        "endplate": f'{p["frame"]} square x {p["endplate"]}; two blind pin seats',
        "insulator": f'{p["frame"]} square x {p["insulator"]}',
        "rod": f'M{p["rod"]} nominal, smooth envelope',
        "nut": f'M{p["rod"]} nominal, AF{p["nut_af"]} x {p["nut_t"]}, smooth envelope',
        "washer": f'OD{p["washer_od"]} x ID{p["rod_clearance"]} x {p["washer_t"]}',
        "pin": f'OD{p["pin"]}',
        "branch": f'ID{p["branch_id"]} x OD{p["branch_od"]} x L{p["branch_length"]}',
        "header": f'{p["header_w"]} square, ID{p["header_id"]} main gallery',
        "main_tube": f'ID{p["header_id"]} x OD{p["main_tube_od"]} x L{p["main_tube_length"]} envelope',
    }
    writer.writerow(["item", "qty", "nominal geometry (mm)", "model length (mm)", "selection status"])
    for kind in dict.fromkeys(k for k, _ in items):
        group = [shape for key, shape in items if key == kind]
        length = round(group[0].BoundBox.ZLength, 2) if kind in ("pin", "rod", "header", "main_tube") else ""
        writer.writerow([kind, len(group), descriptions[kind], length, "material/interface TBD"])
    writer.writerow(["external pump, reservoir, separator, leads, fittings, insulation sleeves and header supports",
                     "TBD", "system interfaces", "", "TBD, omitted from CAD package"])


if __name__ == "__main__":
    main()
