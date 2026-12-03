"""Build and verify the engineering-review assembly with FreeCAD's Python modules."""
import csv
import itertools
import json
import math
from pathlib import Path

import FreeCAD as App
import Import
import MeshPart
import Part

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "generated"
OUT.mkdir(exist_ok=True)
P = json.loads((ROOT / "parameters.json").read_text())
EPS = 0.01
V = App.Vector


def box(x, y, z, cx=0, cy=0, base=0):
    return Part.makeBox(x, y, z, V(cx-x/2, cy-y/2, base))


def cylinder(d, h, x, y, z):
    return Part.makeCylinder(d/2, h, V(x, y, z))


def rounded(w, h, radius, cy=0):
    horizontal = box(w-2*radius, h, 1, cy=cy)
    vertical = box(w, h-2*radius, 1, cy=cy)
    corners = [cylinder(2*radius, 1, x*(w/2-radius), cy+y*(h/2-radius), 0)
               for x, y in itertools.product((-1, 1), repeat=2)]
    return horizontal.fuse([vertical, *corners]).removeSplitter()


def at(shape, x=0, y=0, z=0):
    result = shape.copy()
    result.translate(V(x, y, z))
    return result


def extrude(profile, thickness, z=0):
    # The source profiles are unit-height solids. Scale only their height.
    matrix = App.Matrix()
    matrix.A33 = thickness
    return at(profile.transformGeometry(matrix), z=z)


def annulus(outer, inner, height, x, y, z):
    return cylinder(outer, height, x, y, z).cut(cylinder(inner, height+2*EPS, x, y, z-EPS))


def hexagon(af, height, x, y, z):
    radius = af / math.sqrt(3)
    points = [V(x+radius*math.cos(k*math.pi/3), y+radius*math.sin(k*math.pi/3), z)
              for k in range(6)]
    return Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, 0, height))


ew, eh, et = P["electrode_body"]
center = P["electrode_center_y"]
ww, wh, window_r = P["window"]
fw, fh, ft, fr = P["frame"]
gw, gh, gt, gr = P["gasket"]
sealed = round(gt*(1-P["gasket_compression"]), 8)
pw, ph = P["plate_xy"]
liner = P["insulating_plate_thickness"]
backing = P["backing_plate_thickness"]
end = liner + backing
seat_z = ft - et - P["gland_roof"]
tab_w, tab_len, tab_t = P["tab"]
gland_start, gland_end = P["gland_y"]
throat = tab_w + 2*P["tab_throat_clearance"]
body_top = center+eh/2
port_y, bore, channel = (P[k] for k in ("port_y", "port_bore_d", "channel_d"))
pin_d, pin_len, pin_embed, pin_depth, pin_slip, pin_slot = P["pin"]
front_pins = P["pin_points_front"]
rear_pins = [(-x, y) for x, y in front_pins]
bolt_d, bolt_len, bolt_clear, head_d, head_h = P["bolt"]
washer_id, washer_od, washer_t = P["washer"]
nut_id, nut_af, nut_t = P["nut"]
stack = 2*end + 2*ft + 3*sealed
stack_free = 2*end + 2*ft + 3*gt
frame_z = [end+sealed, end+2*sealed+ft]

doc = App.newDocument("Kolbe100Review")
instances = []
colors = {
    "backing": (0.30, 0.42, 0.54), "insulator": (0.86, 0.78, 0.59),
    "frame": (0.25, 0.54, 0.68), "seal": (0.20, 0.23, 0.25),
    "electrode": (0.83, 0.61, 0.26), "hardware": (0.65, 0.69, 0.71),
    "tube": (0.23, 0.61, 0.50),
}


def add(group, name, kind, shape, material, dimensions):
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape.removeSplitter()
    if App.GuiUp:
        obj.ViewObject.ShapeColor = colors[kind]
    group.addObject(obj)
    instances.append((obj, kind, material, dimensions))
    return obj


def group(name):
    return doc.addObject("App::DocumentObjectGroup", name)


def pin_cuts(pins, depth, z, slip=False):
    cuts = []
    for pts in pins:
        for index, (x, y) in enumerate(pts):
            if slip and index == 1:
                dx, dy = x-pts[0][0], y-pts[0][1]
                norm = math.hypot(dx, dy)
                slot = box(pin_slot, pin_slip, depth, base=z)
                slot.rotate(V(), V(0, 0, 1), math.degrees(math.atan2(dy, dx)))
                cuts.append(at(slot, x, y))
                for sign in (-1, 1):
                    cuts.append(cylinder(pin_slip, depth, x+sign*pin_slot/2*dx/norm,
                                         y+sign*pin_slot/2*dy/norm, z))
            else:
                cuts.append(cylinder(pin_slip if slip else pin_d, depth, x, y, z))
    return cuts


def port_cuts(d, height, z):
    return [cylinder(d, height, 0, y, z) for y in (-port_y, port_y)]


def frame_opening():
    window = rounded(ww, wh, window_r, center)
    half_bypass = (P["seat_land"]+P["side_bypass"]+EPS)/2
    bypasses = [box(2*half_bypass, eh-2*P["corner_land_length"], 1,
                    x*(ww/2+half_bypass-EPS), center) for x in (-1, 1)]
    # Straight tangent runs between the chamber and circular port pockets.
    ducts = [box(channel, abs(y-(center+sign*wh/2))+2*EPS, 1,
                 cy=(y+center+sign*wh/2)/2)
             for sign, y in [(-1, -port_y), (1, port_y)]]
    return window.fuse([*bypasses, *ducts, *port_cuts(channel, 1, 0)]).removeSplitter()


opening = frame_opening()
seat = rounded(ew+2*P["seat_clearance"], eh+2*P["seat_clearance"], 0.2, center)


def throat_solid(tab_x, y0, y1, height, z):
    return box(throat, y1-y0, height, cx=tab_x, cy=(y0+y1)/2, base=z)


def turn(shape, rear):
    if rear:
        shape.rotate(V(), V(0, 1, 0), 180)
        shape.translate(V(0, 0, stack))
    return shape


for rear in (False, True):
    side = "Rear" if rear else "Front"
    layer = group(side + "End")
    back = extrude(rounded(pw, ph, P["plate_corner_radius"]), backing)
    back = back.cut([*port_cuts(P["backing_port_clearance_d"], backing+2*EPS, -EPS),
                     *[cylinder(bolt_clear, backing+2*EPS, x, y, -EPS)
                       for x, y in P["bolt_points"]]])
    add(layer, side+"Backing", "backing", turn(back, rear), "Aluminium candidate", f"{pw}x{ph}x{backing}")
    sleeve_length = backing+P["sleeve_projection"]
    wet = extrude(rounded(pw, ph, P["plate_corner_radius"]), liner, backing)
    # External sleeves continue the insulating wetted boundary through the backing.
    wet = wet.fuse(port_cuts(P["sleeve_od"], sleeve_length+EPS, -P["sleeve_projection"]))
    guide_w, guide_h, guide_clear = P["guide"]
    guide_z = end-EPS
    for sign in (-1, 1):
        x = sign*(fw/2+guide_clear+guide_w/2)
        y = sign*(fh/2+guide_clear+guide_w/2)
        wet = wet.fuse([box(guide_w, fh-12, sealed+guide_h+EPS, cx=x, base=guide_z),
                        box(42, guide_w, sealed+guide_h+EPS, cy=y, base=guide_z)])
    wet = wet.cut([*port_cuts(bore, end+P["sleeve_projection"]+2*EPS,
                             -P["sleeve_projection"]-EPS),
                   *[cylinder(bolt_clear, liner+2*EPS, x, y, backing-EPS)
                     for x, y in P["bolt_points"]],
                   *pin_cuts([front_pins], pin_depth+EPS, end-pin_depth)])
    add(layer, side+"Insulator", "insulator", turn(wet, rear), "Insulating polymer TBD",
        f"{pw}x{ph}x{liner}, integral sleeve OD{P['sleeve_od']}")
    for index, (x, y) in enumerate(front_pins, 1):
        # Nominal line-to-line engagement, fit/tolerance to be reviewed.
        pin = cylinder(pin_d, pin_len, x, y, end-pin_embed)
        add(layer, f"{side}Pin{index}", "hardware", turn(pin, rear), "Steel candidate",
            f"D{pin_d}x{pin_len}")
    for y in (-port_y, port_y):
        joint = -P["sleeve_projection"]
        connected = (not rear and y < 0) or (rear and y > 0)
        if connected:
            tube_id, tube_od, tube_length = P["tube"]
            tube = annulus(tube_od, tube_id, tube_length, 0, y, joint-tube_length)
            add(layer, side+"Tube", "tube", turn(tube, rear), "Chemistry and fitting TBD",
                f"ID{tube_id}/OD{tube_od}x{tube_length} envelope")
        else:
            cap_od, cap_t = P["cap"]
            cap = cylinder(cap_od, cap_t, 0, y, joint-cap_t)
            add(layer, side+"Blind", "tube", turn(cap, rear), "Closure and seal TBD",
                f"D{cap_od}x{cap_t} envelope")

for index, (z, tab_x) in enumerate(zip(frame_z, P["tab_centers_x"]), 1):
    layer = group(f"WorkingFrame{index}")
    block = extrude(rounded(fw, fh, fr), ft)
    gland_cut = box(P["gland_width"], gland_end-gland_start, ft-seat_z+EPS,
                    cx=tab_x, cy=(gland_start+gland_end)/2, base=seat_z)
    cuts = [extrude(opening, ft+2*EPS, -EPS), extrude(seat, ft-seat_z+EPS, seat_z),
            *pin_cuts([front_pins, rear_pins], ft+2*EPS, -EPS, slip=True),
            throat_solid(tab_x, body_top-EPS, fh/2+EPS, ft-seat_z+EPS, seat_z), gland_cut]
    add(layer, f"Frame{index}", "frame", at(block.cut(cuts), z=z), "Insulating polymer TBD",
        f"{fw}x{fh}x{ft}")
    metal = box(ew, eh, et, cy=center, base=seat_z)
    tab = box(tab_w, tab_len+EPS, tab_t, cx=tab_x,
              cy=body_top+(tab_len-EPS)/2, base=seat_z)
    add(layer, f"Electrode{index}", "electrode", at(metal.fuse(tab), z=z), "Titanium candidate",
        f"{ew}x{eh}x{et}, tab {tab_w}x{tab_len}x{tab_t}")
    gland = box(P["gland_width"], gland_end-gland_start, ft-seat_z,
                cx=tab_x, cy=(gland_start+gland_end)/2, base=seat_z)
    gland = gland.cut(box(tab_w, gland_end-gland_start+2*EPS, tab_t,
                         cx=tab_x, cy=(gland_start+gland_end)/2, base=seat_z))
    add(layer, f"Gland{index}", "seal", at(gland, z=z), "EPDM candidate",
        f"{P['gland_width']}x{gland_end-gland_start}x{ft-seat_z:.1f}")

seals = group("Seals")
clearance = P["middle_gasket_clearance"]
# The free gasket cut is regenerated at stock thickness for the flat drawing.
def seal_shape(index, thickness):
    if index == 2:
        cut_z = -EPS
        center_to_port = [(center+sign*wh/2, sign*port_y) for sign in (-1, 1)]
        cuts = [
            extrude(rounded(ew+2*(P["seat_clearance"]+clearance),
                            eh+2*(P["seat_clearance"]+clearance), 0.2+clearance, center),
                    thickness+2*EPS, cut_z),
            box(ew+2*(P["side_bypass"]+clearance), eh-2*P["corner_land_length"]+2*clearance,
                thickness+2*EPS, cy=center, base=cut_z),
            *port_cuts(channel+2*clearance, thickness+2*EPS, cut_z),
            *[box(channel+2*clearance, abs(a-b)+2*clearance, thickness+2*EPS,
                  cy=(a+b)/2, base=cut_z) for a, b in center_to_port],
            throat_solid(P["tab_centers_x"][0], body_top-clearance, gland_start,
                         thickness+2*EPS, cut_z),
        ]
    else:
        cuts = port_cuts(channel, thickness+2*EPS, -EPS)
    return extrude(rounded(gw, gh, gr), thickness).cut(
        [*cuts, *pin_cuts([front_pins, rear_pins], thickness+2*EPS, -EPS, slip=True)])


for index, z in enumerate((end, frame_z[0]+ft, frame_z[1]+ft), 1):
    add(seals, f"Gasket{index}", "seal", at(seal_shape(index, sealed), z=z), "EPDM candidate",
        f"{gw}x{gh}x{gt} free, {sealed} assembled")

fasteners = group("ThroughFasteners")
for index, (x, y) in enumerate(P["bolt_points"], 1):
    stem = cylinder(bolt_d, bolt_len, x, y, -washer_t)
    head = cylinder(head_d, head_h, x, y, -washer_t-head_h)
    add(fasteners, f"Bolt{index}", "hardware", stem.fuse(head), "Steel grade TBD",
        f"M{bolt_d}x{bolt_len} simplified")
    for side, z in [("Front", -washer_t), ("Rear", stack)]:
        add(fasteners, f"{side}Washer{index}", "hardware",
            annulus(washer_od, washer_id, washer_t, x, y, z), "Steel grade TBD",
            f"ID{washer_id}/OD{washer_od}x{washer_t}")
    z = stack+washer_t
    nut = hexagon(nut_af, nut_t, x, y, z).cut(cylinder(nut_id, nut_t+2*EPS, x, y, z-EPS))
    add(fasteners, f"Nut{index}", "hardware", nut, "Steel grade TBD", f"M{bolt_d}, AF{nut_af}x{nut_t}")

doc.recompute()
objects = [obj for obj, *_ in instances]
assembly = Part.Compound([obj.Shape for obj in objects])

# CAD checks are confined to geometry and placement.
for obj in objects:
    assert len(obj.Shape.Solids) == 1 and obj.Shape.isValid(), obj.Name
pairs = 0
for left, right in itertools.combinations(objects, 2):
    if left.Shape.BoundBox.intersect(right.Shape.BoundBox):
        pairs += 1
        collision = left.Shape.common(right.Shape).Volume
        assert collision < 1e-5, (left.Name, right.Name, collision)

assert abs((frame_z[1]+seat_z)-(frame_z[0]+seat_z+et)-5.2) < 1e-8
assert pin_len-pin_embed > sealed and pin_len-pin_embed-sealed < ft
assert bolt_len-stack_free-2*washer_t-nut_t >= 2.5
assert (pw/2-max(abs(x) for x, _ in P["bolt_points"])-washer_od/2) >= 3
assert (ph/2-max(abs(y) for _, y in P["bolt_points"])-washer_od/2) >= 3
assert abs(P["tab_centers_x"][0])-P["gland_width"]/2 > (channel+2*clearance)/2
for i, z in enumerate(frame_z, 1):
    electrode = doc.getObject(f"Electrode{i}").Shape
    body = electrode.common(box(ew, eh, et, cy=center, base=z+seat_z))
    assert math.isclose(body.Volume, ew*eh*et, abs_tol=1e-6)

# Subtract solids in the internal swept domain, excluding the open dry perimeter.
# The resulting connected component must bridge the working gaps and both tubes.
fluid_domain = extrude(opening, 2*ft+3*sealed, end)
for rear, y in [(False, -port_y), (True, port_y)]:
    fluid_domain = fluid_domain.fuse(turn(cylinder(bore, end+P["sleeve_projection"]+
                                                   P["tube"][2], 0, y,
                                                   -P["sleeve_projection"]-P["tube"][2]), rear))
fluid = fluid_domain.cut([obj.Shape for obj in objects])
bridges = []
for solid in fluid.Solids:
    if (solid.BoundBox.ZMin < -P["sleeve_projection"] and
            solid.BoundBox.ZMax > stack+P["sleeve_projection"]):
        bridges.append(solid)
assert len(bridges) == 1, "Expected one connected fluid domain between tube ends"
for z in [frame_z[0]+ft+sealed/2, *[base+offset for base in frame_z for offset in (1, 4.8)]]:
    assert bridges[0].common(box(ww, wh, 0.1, cy=center, base=z-0.05)).Volume > 0

doc.saveAs(str(OUT / "Kolbe100.FCStd"))
Import.export(objects, str(OUT / "Kolbe100.step"))
reloaded = Part.read(str(OUT / "Kolbe100.step"))
assert reloaded.isValid() and len(reloaded.Solids) == len(objects)
assert math.isclose(reloaded.Volume, assembly.Volume, rel_tol=1e-6)

review = {
    "scope": "Engineering review, CAD geometry only",
    "solid_count": len(objects),
    "broad_phase_pairs_checked_for_overlap": pairs,
    "nominal_positive_volume_overlaps": 0,
    "compressed_stack_mm": stack,
    "free_stack_mm": stack_free,
    "frame_pitch_mm": ft+sealed,
    "interelectrode_clearance_mm": ft+sealed-et,
    "electrode_seat_z_mm": seat_z,
    "pin_engagement_beyond_gasket_mm": pin_len-pin_embed-sealed,
    "bolt_projection_after_nut_mm": bolt_len-stack-2*washer_t-nut_t,
    "free_stack_bolt_projection_mm": round(bolt_len-stack_free-2*washer_t-nut_t, 3),
    "port_area_ratio": (bore/9)**2,
    "connected_fluid_domains_bridging_tubes": len(bridges),
    "step_roundtrip_solid_count": len(reloaded.Solids),
}
(OUT / "validation.json").write_text(json.dumps(review, indent=2)+"\n")
with (OUT / "BOM.csv").open("w", newline="") as file:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(["Assembly item", "Zone", "Candidate material", "Nominal mm", "Qty"])
    counts = {}
    for obj, kind, material, dimensions in instances:
        family = obj.Name.rstrip("0123456789")
        key = (family, kind, material, dimensions)
        counts[key] = counts.get(key, 0) + 1
    for key, count in counts.items():
        writer.writerow([*key, count])

mesh = MeshPart.meshFromShape(Shape=assembly, LinearDeflection=0.15, AngularDeflection=0.2,
                              Relative=False)
mesh.write(str(OUT / "Kolbe100.stl"))
# Store the same tessellation per component for colored rendering and interaction.
mesh_data = []
for obj, kind, *_ in instances:
    part_mesh = MeshPart.meshFromShape(Shape=obj.Shape, LinearDeflection=0.15,
                                       AngularDeflection=0.2, Relative=False)
    points, facets = part_mesh.Topology
    assert part_mesh.isSolid(), obj.Name
    mesh_data.append({"name": obj.Name, "color": colors[kind],
                      "points": [[round(coord, 5) for coord in point] for point in points],
                      "triangles": facets})
(ROOT / "mesh-work.json").write_text(json.dumps(mesh_data, separators=(",", ":")))

# Export CAD edge projections for the review sheets.
for name, shape, direction in [
    ("front", doc.FrontBacking.Shape, V(0,0,1)),
    ("frame", doc.Frame1.Shape, V(0,0,1)),
    ("electrode", doc.Electrode1.Shape, V(0,0,1)),
    ("gasket", seal_shape(2, gt), V(0,0,1)),
    ("side", assembly, V(1,0,0)),
]:
    edges = []
    for edge in shape.Edges:
        edges.append([[round(v.x, 4), round(v.y, 4), round(v.z, 4)]
                      for v in edge.discretize(Deflection=0.08)])
    (ROOT / f"{name}-work.json").write_text(json.dumps(edges))
