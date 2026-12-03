"""Embed the actual binary STL and local Three.js in one offline HTML file."""
import base64
import json
import struct
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
module, license_path, mesh_path = map(Path, sys.argv[1:])
stl = (root / "renders" / "kolbe_5.stl").read_bytes()
groups = [(color, len(triangles)) for _, color, triangles in json.loads(mesh_path.read_text())]
assert sum(n for _, n in groups) == struct.unpack_from("<I", stl, 80)[0]
template = (root / "scripts" / "viewer.html").read_text()
javascript = "/*\n" + license_path.read_text() + "\n*/\n" + module.read_text()
assert "</script" not in javascript.lower()
page = template.replace("@@THREE@@", javascript).replace("@@GROUPS@@", json.dumps(groups))
page = page.replace("@@STL@@", base64.b64encode(stl).decode("ascii"))
(root / "renders" / "kolbe_5_viewer.html").write_text(page)
