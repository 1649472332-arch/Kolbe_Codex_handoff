"""Create review drawings from the extracted CAD edges."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "generated"
P = json.loads((ROOT / "parameters.json").read_text())
REPORT = json.loads((OUT / "validation.json").read_text())
TITLE = "KOLBE / 100 × 100 mm ELECTROLYSIS CELL"
STATUS = "ENGINEERING REVIEW  •  DIMENSIONS IN mm  •  NO FABRICATION RELEASE"


def page(heading, rows, cols):
    fig, axes = plt.subplots(rows, cols, figsize=(13, 9), squeeze=False)
    fig.patch.set_facecolor("#f8fafc")
    fig.text(0.06, 0.955, TITLE, fontsize=12, color="#1b5772", weight="bold")
    fig.text(0.06, 0.906, heading, fontsize=24, color="#132f42", weight="bold")
    fig.text(0.06, 0.035, STATUS, fontsize=9, color="#7b4926", weight="bold")
    fig.subplots_adjust(left=0.07, right=0.95, top=0.84, bottom=0.11, wspace=0.30, hspace=0.34)
    return fig, list(axes.flat)


def dimension(ax, a, b, at, label, vertical=False):
    color = "#20617d"
    for end in (a, b):
        x, y = end
        if vertical:
            ax.plot([x, at], [y, y], color=color, lw=0.45)
        else:
            ax.plot([x, x], [y, at], color=color, lw=0.45)
    ends = ((at, a[1]), (at, b[1])) if vertical else ((a[0], at), (b[0], at))
    ax.annotate("", xy=ends[0], xytext=ends[1],
                arrowprops={"arrowstyle": "<->", "color": color, "lw": 0.65, "shrinkA": 0, "shrinkB": 0})
    x, y = np.mean(ends, axis=0)
    ax.text(x-2 if vertical else x, y+2 if not vertical else y, label,
            rotation=90 if vertical else 0, fontsize=8, color=color,
            ha="right" if vertical else "center", va="center" if vertical else "bottom",
            bbox={"facecolor": "#f8fafc", "pad": 1, "edgecolor": "none"})


def view(ax, name, heading, coords=(0, 1)):
    edges = json.loads((ROOT / f"{name}-work.json").read_text())
    ax.add_collection(LineCollection([np.asarray(edge)[:, coords] for edge in edges],
                                     colors="#254055", linewidths=0.7))
    ax.autoscale()
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(heading, loc="left", fontsize=12, color="#132f42", weight="bold")


def note(ax, heading, lines):
    ax.axis("off")
    ax.text(0, 0.93, heading, weight="bold", color="#132f42", fontsize=13)
    for index, line in enumerate(lines):
        ax.text(0, 0.81-index*0.105, line, fontsize=9.3, color="#254055")


with PdfPages(OUT / "Review_drawings.pdf") as pdf:
    fig, (side, notes) = page("01 / Assembly and interfaces", 1, 2)
    view(side, "side", "Side projection • Z horizontal", (2, 1))
    stack = REPORT["compressed_stack_mm"]
    dimension(side, (0, -121), (stack, -121), -137, f"{stack:.1f}")
    side.set_xlim(-56, stack+56)
    side.set_ylim(-150, 133)
    note(notes, "Interfaces and stack", [
        "Front backing 32 | wet insulator 12 | terminal seal 0.6",
        "Frame 1 (5.6) | middle seal 0.6 | frame 2 (5.6)",
        "Terminal seal 0.6 | wet insulator 12 | rear backing 32",
        "Free axial stack 101.6  /  working electrode separation 5.2",
        "10 × M8 × 115 with two washers and external nuts",
        "Inlet front −Y • outlet rear +Y • other ports blind",
        "Four bores Ø32, sleeve Ø40 • tube ID/OD 32/42",
        "Tube, cap and joint envelopes only. Connections TBD.",
    ])
    pdf.savefig(fig)
    plt.close(fig)

    fig, (front, frame, electrode, gasket) = page("02 / Plate, frame, electrode and seal", 2, 2)
    view(front, "front", "Backing (2) • t32 • clearance view")
    dimension(front, (-102, -121), (102, -121), -136, "204")
    dimension(front, (-102, -121), (-102, 121), -116, "242", vertical=True)
    front.text(0, -160, "Ø9 bolts  •  Ø42 sleeve clearance at Y ±74", ha="center", fontsize=8)
    front.set(xlim=(-136, 120), ylim=(-171, 130))
    view(frame, "frame", "Frame 1 • t5.6 • from seat face")
    dimension(frame, (-72, -97), (72, -97), -110, "144")
    dimension(frame, (-72, -97), (-72, 97), -85, "194", vertical=True)
    frame.text(0, -130, "98 × 98 window • 36 inlet/outlet pockets • 2 × 3 bypass", ha="center", fontsize=8)
    frame.set(xlim=(-103, 92), ylim=(-141, 105))
    view(electrode, "electrode", "Electrode 1 • t1 • electrode 2 tab mirrored")
    dimension(electrode, (-50, -48), (50, -48), -60, "100")
    dimension(electrode, (-50, -48), (-50, 52), -63, "100", vertical=True)
    dimension(electrode, (44, 52), (44, 114), 60, "62", vertical=True)
    dimension(electrode, (24, 114), (44, 114), 122, "20")
    electrode.set(xlim=(-86, 82), ylim=(-68, 136))
    view(gasket, "gasket", "Middle gasket • 0.8 free (0.6 assembled)")
    dimension(gasket, (-71.5, -96.5), (71.5, -96.5), -110, "143")
    dimension(gasket, (-71.5, -96.5), (-71.5, 96.5), -85, "193", vertical=True)
    gasket.text(0, -130, "Terminal seals use the same OD with 2 × Ø36 ports.", ha="center", fontsize=8)
    gasket.set(xlim=(-103, 92), ylim=(-141, 105))
    pdf.savefig(fig)
    plt.close(fig)
