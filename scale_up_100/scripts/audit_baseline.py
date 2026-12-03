"""Measure Rev A and the six output module meshes without changing the baseline."""
import hashlib
import io
import json
import struct
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def triangles(data):
    if len(data) == 84+50*struct.unpack_from("<I", data, 80)[0]:
        return [tuple(row[i:i+3] for i in (3, 6, 9))
                for row in struct.iter_unpack("<12fH", data[84:])]
    points = [tuple(map(float, line.split()[1:])) for line in io.BytesIO(data)
              if line.lstrip().startswith(b"vertex ")]
    return list(zip(points[::3], points[1::3], points[2::3]))


def measure(data, sections=()):
    faces = triangles(data)
    points = [p for face in faces for p in face]
    bounds = [[round(min(axis), 5), round(max(axis), 5)] for axis in zip(*points)]
    return {"sha256": sha(data), "triangles": len(faces), "xyz_minmax_mm": bounds,
            "bbox_size_mm": [round(b-a, 5) for a, b in bounds],
            "sections_xy_bounding_boxes_mm": {z: section(faces, z) for z in sections}}


def section(faces, z):
    graph = defaultdict(set)
    for face in faces:
        hits = []
        for a, b in zip(face, face[1:] + face[:1]):
            if (a[2] < z < b[2]) or (b[2] < z < a[2]):
                t = (z-a[2])/(b[2]-a[2])
                hits.append(tuple(round(a[i]+t*(b[i]-a[i]), 5) for i in (0, 1)))
        if len(set(hits)) == 2:
            a, b = hits
            graph[a].add(b)
            graph[b].add(a)
    assert all(len(adjacent) == 2 for adjacent in graph.values()), z
    unseen = set(graph)
    loops = []
    while unseen:
        todo = [unseen.pop()]
        points = []
        while todo:
            p = todo.pop()
            points.append(p)
            neighbors = graph[p] & unseen
            unseen.difference_update(neighbors)
            todo.extend(neighbors)
        loops.append([[min(values), max(values)] for values in zip(*points)])
    return sorted(loops)


package = OUT / "Kolbe_RevA_design_package.zip"
pdf = (OUT / "pdf" / "Kolbe_design_review.pdf").read_bytes()
with zipfile.ZipFile(package) as archive:
    assert archive.testzip() is None
    assert pdf == archive.read("output/pdf/Kolbe_design_review.pdf")
    result = {
        "RevA_zip_sha256": sha(package.read_bytes()),
        "standalone_and_packaged_pdf_sha256": sha(pdf),
        "RevA_models": {name: measure(archive.read(name)) for name in archive.namelist()
                        if name.startswith("models/") and name.endswith(".stl")},
        "RevA_drawing_render_validation_files": {
            name: sha(archive.read(name)) for name in archive.namelist()
            if name.startswith(("drawings/", "renders/", "validation/")) and not name.endswith("/")
        },
    }
paths = sorted((OUT / "六款流道模块").glob("*.stl"))
assert len(paths) == 6
modules = {p.name: measure(p.read_bytes(), (1, 4)) for p in paths}
combined = measure((OUT / "六款流道模块_合排.stl").read_bytes(), (1, 4))
assert sum(m["triangles"] for m in modules.values()) == combined["triangles"]
result["standalone_modules"] = modules
result["combined_layout"] = combined
Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
