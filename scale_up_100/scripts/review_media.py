"""Create engineering-review drawings and render the actual CAD tessellations."""
import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / "design.json").read_text())
MESH = Path(sys.argv[1])
INK = "#1a3041"
BLUE = "#177b8a"
ORANGE = "#ae542d"
FOOT = "100 mm Kolbe  |  Engineering review  |  Nominal millimetres  |  DO NOT FABRICATE"


def rasterize(projected, depths, colors):
    """Orthographic triangle rasterization with per-pixel visibility."""
    lower = projected.reshape(-1, 2).min(axis=0)
    extent = projected.reshape(-1, 2).max(axis=0) - lower
    scale = 1100 / max(extent)
    points = (projected-lower)*scale + 3
    width, height = np.ceil(extent*scale).astype(int)+7
    pixels = np.empty((height, width, 3), dtype=np.uint8)
    pixels[:] = (242, 245, 246)
    z_buffer = np.full((height, width), -np.inf)
    for triangle, depth, color in zip(points, depths, colors):
        base, b, c = triangle
        u, v = b-base, c-base
        determinant = u[0]*v[1]-u[1]*v[0]
        if abs(determinant) < 1e-8:
            continue
        x0, y0 = np.floor(triangle.min(axis=0)).astype(int)
        x1, y1 = np.ceil(triangle.max(axis=0)).astype(int)+1
        y, x = np.ogrid[y0:y1, x0:x1]
        x, y = x+.5-base[0], y+.5-base[1]
        beta = (x*v[1]-y*v[0])/determinant
        gamma = (u[0]*y-u[1]*x)/determinant
        alpha = 1-beta-gamma
        z = alpha*depth[0]+beta*depth[1]+gamma*depth[2]
        window = z_buffer[y0:y1, x0:x1]
        visible = (alpha >= -1e-9) & (beta >= -1e-9) & (gamma >= -1e-9) & (z > window)
        window[visible] = z[visible]
        pixels[y0:y1, x0:x1][visible] = np.rint(color*255).astype(np.uint8)
    return pixels


def draw_render(name, elevation, azimuth):
    objects = json.loads((MESH / f"{name}.json").read_text())
    xyz = np.concatenate([t for _, _, t in objects])
    rgb = np.concatenate([np.tile(to_rgb(c), (len(t), 1)) for _, c, t in objects])
    az, el = np.deg2rad([azimuth, elevation])
    line = np.array([np.cos(el)*np.cos(az), np.cos(el)*np.sin(az), np.sin(el)])
    horizontal = np.array([-np.sin(az), np.cos(az), 0])
    up = np.cross(line, horizontal)
    projected = xyz @ np.stack([horizontal, up]).T
    depth = xyz @ line
    normal = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    length = np.maximum(np.linalg.norm(normal, axis=1), 1e-12)
    lighting = 0.58+0.42*np.clip((normal @ np.array([0.27, -0.34, 0.9]))/length, 0, 1)
    pixels = rasterize(projected, depth, rgb*lighting[:, None])
    fig, ax = plt.subplots(figsize=(9, 7), facecolor="#f2f5f6")
    ax.imshow(pixels, origin="lower", interpolation="antialiased")
    ax.axis("off")
    titles = {"kolbe_3": "3 electrodes / 2 channels", "kolbe_5": "5 electrodes / 4 channels",
              "kolbe_7": "7 electrodes / 6 channels", "kolbe_5_exploded": "5 electrodes / exploded core",
              "frame": "Flow frame / face groove and window"}
    fig.text(.08, .93, titles[name], fontsize=18, weight="bold", color=INK)
    fig.text(.08, .05, FOOT, fontsize=9, color=INK)
    fig.savefig(ROOT / "renders" / f"{name}.png", dpi=165)
    plt.close(fig)


def page(title, subtitle):
    fig = plt.figure(figsize=(14, 9), facecolor="white")
    fig.text(.06, .92, title, color=INK, fontsize=24, weight="bold")
    fig.text(.06, .88, subtitle, color=INK, fontsize=12)
    fig.text(.06, .055, FOOT, color=ORANGE, fontsize=10, weight="bold")
    ax = fig.add_axes([.07, .12, .58, .69], aspect="equal")
    ax.axis("off")
    return fig, ax


def rounded(ax, size, radius, color=INK, **kwargs):
    ax.add_patch(FancyBboxPatch((-size/2, -size/2), size, size,
                              boxstyle=f"round,pad=0,rounding_size={radius}",
                              edgecolor=color, facecolor="none", **kwargs))


def circle(ax, x, y, radius, color=INK):
    ax.add_patch(Circle((x, y), radius, edgecolor=color, facecolor="none", lw=1.2))


def notes(fig, groups):
    for i, (title, lines) in enumerate(groups):
        top = .78-i*.174
        fig.text(.69, top, title, fontsize=13, color=BLUE, weight="bold")
        fig.text(.69, top-.025, "\n".join(lines), fontsize=10.5, color=INK, va="top", linespacing=1.55)


def hdim(ax, x1, x2, y, text):
    ax.annotate("", (x1, y), (x2, y), arrowprops={"arrowstyle": "<->", "color": INK, "lw": .9})
    ax.text((x1+x2)/2, y+2, text, ha="center", va="bottom", color=INK, fontsize=9)
    ax.vlines([x1, x2], y-2, y+2, color=INK, lw=.6)


def hardware_plan(ax, pin=False):
    for sign in (-1, 1):
        for y in P["rod_y"]:
            for ys in (-1, 1):
                circle(ax, sign*P["rod_x"], ys*y, P["rod_clearance"]/2)
    for x, y in P["pin_points"]:
        circle(ax, x, y, P["pin_clearance"]/2, ORANGE)


def frame_page():
    fig, ax = page("Flow frame and seal", "01   |   Face plan   |   XY origin on window centre")
    f, w, s, gw = (P[k] for k in ("frame", "window", "seal_center", "groove_w"))
    rounded(ax, f, P["frame_r"])
    rounded(ax, w, P["window_r"])
    for sign in (-1, 1):
        rounded(ax, s+sign*gw, P["seal_r"]+sign*gw/2, BLUE)
        ys = np.array([w/2, f/2])*sign
        for x in (-P["branch_id"]/2, P["branch_id"]/2):
            ax.plot([x, x], ys, linestyle="--", color=ORANGE, lw=.8)
    hardware_plan(ax)
    hdim(ax, -f/2, f/2, -86, f"{f} OUTER")
    hdim(ax, -w/2, w/2, -14, f"{w} WINDOW")
    ax.set(xlim=(-90, 90), ylim=(-90, 85))
    notes(fig, [
        ("Frame plan", [f"{f} square, R{P['frame_r']}, thickness {P['gap']}",
                         f"{w} square opening, R{P['window_r']}"]),
        ("Two face grooves", [f"Centreline {s} square, R{P['seal_r']}",
                              f"Each groove {gw} wide × {P['groove_d']} deep",
                              f"Seal free cross-section Ø{P['seal_cs']}"]),
        ("Side ports", [f"2 × Ø{P['branch_id']}, X = 0",
                         f"Y = ±{f/2:g}, local Z = {P['gap']/2:g}", "Dashed lines indicate bore"]),
        ("Dry hardware", ["8 × Ø9, X = ±65; Y = ±19, ±57",
                          "2 × Ø3.2, X = ±48; Y = +63"]),
    ])
    return fig


def electrode_page():
    fig, ax = page("Electrodes and backing plates", "02   |   Face plan   |   Electrode overlaid with backing outline")
    e, f, tip, ear = (P[k] for k in ("electrode", "frame", "ear_tip", "ear_width"))
    h, half = e/2, f/2
    for sign in (1, -1):
        x = h if sign == 1 else -tip
        color = ORANGE if sign == 1 else BLUE
        ax.add_patch(Rectangle((x, -ear/2), tip-h, ear, fill=False, ec=color, ls="-" if sign == 1 else "--"))
        circle(ax, sign*(tip-P["ear_hole_setback"]), 0, P["ear_hole"]/2, color)
        notch_x = half-P["notch_depth"] if sign == 1 else -half
        ax.add_patch(Rectangle((notch_x, -P["notch_w"]/2), P["notch_depth"], P["notch_w"],
                               edgecolor=INK, facecolor="white", lw=.8))
        ax.plot([notch_x, notch_x+P["notch_depth"]], [P["notch_w"]/2]*2, color=INK, lw=.8)
    rounded(ax, f, P["frame_r"], lw=.8, linestyle=":")
    rounded(ax, e, P["electrode_r"], ORANGE, lw=1.2)
    hardware_plan(ax)
    hdim(ax, -h, h, -41, f"{e} BODY")
    hdim(ax, -h, tip, -86, f"{h+tip:g} ANODE INCLUDING TAB")
    ax.set(xlim=(-105, 105), ylim=(-92, 88))
    notes(fig, [
        ("A and C electrodes", [f"{e} square, R{P['electrode_r']}, thickness {P['foil']}",
                                f"Tab width {ear}; A +X / C −X",
                                f"Tip X = ±{tip}; Ø{P['ear_hole']} at X = ±{tip-P['ear_hole_setback']}"]),
        ("Backing", [f"{f} square R{P['frame_r']} common XY footprint",
                      f"End plate {P['endplate']} thick; insulator {P['insulator']} thick",
                      f"Dry clearance notch {P['notch_w']} × {P['notch_depth']} each side"]),
        ("Pin and tie rod", ["8 × Ø9 through for M8 envelope",
                               "2 × Ø3.2 through frame / insulator",
                               "End plate pin seats blind, 2 deep"]),
        ("Electrical interface", ["Dry-side leads and clamp selection TBD",
                                   "Verify tab temperature, contact and insulation"]),
    ])
    return fig


def section_page():
    fig, ax = page("Wetted section and axial stack", "03   |   YZ centre section   |   Y and Z shown at independent scales")
    ax.set_aspect("auto")
    half, win, gap, seal, gw, d = P["frame"]/2, P["window"]/2, P["gap"], P["seal_center"]/2, P["groove_w"], P["groove_d"]
    for sign in (-1, 1):
        lo = win if sign == 1 else -half
        ax.add_patch(Rectangle((lo, 0), half-win, gap, fc="#bdcbd3", ec=INK))
        ax.add_patch(Rectangle((lo, (gap-P["branch_id"])/2), half-win, P["branch_id"], fc="white", ec=BLUE))
        for z in (0, gap-d):
            ax.add_patch(Rectangle((sign*seal-gw/2, z), gw, d, fc="#d25744", ec=ORANGE))
        ax.text(sign*(win+half)/2, gap/2, "Ø1.5", ha="center", va="center", color=BLUE)
    for z in (-P["foil"], gap):
        ax.add_patch(Rectangle((-P["electrode"]/2, z), P["electrode"], P["foil"], fc="#d5a457", ec=ORANGE))
    ax.text(0, 2, "75 mm wet window", ha="center", va="center", fontsize=12, color=BLUE)
    ax.text(0, -.85, "Electrode thickness 0.35", ha="center", fontsize=10, color=ORANGE)
    ax.text(0, 4.65, "Y = 0     |     Frame shown at local Z = 0 to 4", ha="center", fontsize=10, color=INK)
    ax.set(xlim=(-82, 82), ylim=(-1.5, 6))
    notes(fig, [
        ("Nominal webs", ["Bore crown to groove floor 0.50",
                           "Web between groove floors 2.50",
                           "Straight window-to-groove land 4.30"]),
        ("Nominal compression", ["0.75 model height, 25% squeeze",
                                  "Area-preserving compressed ellipse",
                                  "Seal material, tolerance and squeeze TBD"]),
        ("Stack segment", ["End plate 18 + insulator 7 at each end",
                            "Alternating C/A foil and 4 mm wet frames",
                            "Seal stays inside each face groove"]),
        ("3 / 5 / 7 electrodes", ["2 / 4 / 6 parallel liquid channels",
                                     "Core height 59.05 / 67.75 / 76.45",
                                     "Excludes rods, nuts and plumbing"]),
    ])
    return fig


def plumbing_page():
    fig, ax = page("External manifold envelope", "04   |   Schematic YZ topology  |  Five electrodes shown")
    ax.set_aspect("auto")
    for y in (-1, 1):
        ax.add_patch(Rectangle((y*3-.19, .6), .38, 3.8, ec=INK, fc="#e0eff1"))
        ax.plot([y*3, y*3], [.85 if y == 1 else 0, 5 if y == 1 else 4.15], color=BLUE, lw=2)
        opening = 5 if y == 1 else 0
        ax.text(y*3, opening+(0.24 if y == 1 else -.22),
                "OUTLET" if y == 1 else "INLET", ha="center", color=BLUE, weight="bold")
    for z in (1.2, 2.05, 2.9, 3.75):
        ax.plot([-3, 3], [z, z], color=BLUE, lw=1.5)
        ax.add_patch(Rectangle((-1.5, z-.18), 3, .36, fc="#e9eef0", ec=INK))
        ax.text(0, z, "parallel channel", color=INK, ha="center", va="center", fontsize=9)
    ax.set(xlim=(-3.8, 3.8), ylim=(-.45, 5.5))
    notes(fig, [
        ("Frame and branch", ["Opposed midplane Y bores, Ø1.5",
                              "Branch ID 1.5 × OD 3.5 × length 18",
                              "Branch pitch along Z = 4.35"]),
        ("Two axial headers", ["12 × 12 body with Ø4 axial gallery",
                               "Each Z end extends 4 past branch axis",
                               "Blind end wall 2; bore opens at other end"]),
        ("Main connection envelope", ["ID 4 × OD 8 × projected length 15",
                                       "Inlet opens at low Z; outlet at high Z",
                                       "Flow enters −Y and leaves +Y at the cell"]),
        ("Review interfaces", ["Provide supports and sealed connectors",
                               "Liquid distribution and gas handling TBD"]),
    ])
    return fig


def main():
    for view, angles in {"kolbe_3": (30, -53), "kolbe_5": (30, -53), "kolbe_7": (30, -53),
                         "kolbe_5_exploded": (22, -54), "frame": (44, -52)}.items():
        draw_render(view, *angles)
    with PdfPages(ROOT / "drawings" / "Kolbe_100_review.pdf") as pdf:
        for page_fn in (frame_page, electrode_page, section_page, plumbing_page):
            fig = page_fn()
            pdf.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    main()
