import json, math, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from stlutil import load

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
RENDERS = os.path.join(ROOT, 'renders')
os.makedirs(RENDERS, exist_ok=True)

def shade_tris(tris, color, light=(0.35, -0.45, 0.82)):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    L = np.array(light, dtype=float); L /= np.linalg.norm(L)
    s = 0.35 + 0.65 * np.abs(n @ L)
    base = np.array(matplotlib.colors.to_rgb(color))
    return np.clip(base[None] * s[:, None], 0, 1)

def draw_mesh(ax, tris, color='#6c98b5', elev=30, azim=-60, title=''):
    pc = Poly3DCollection(tris, facecolors=shade_tris(tris, color), edgecolor='none')
    ax.add_collection3d(pc)
    mn, mx = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    c = (mn + mx) / 2; r = (mx - mn).max() / 2
    ax.set_xlim(c[0]-r, c[0]+r); ax.set_ylim(c[1]-r, c[1]+r); ax.set_zlim(c[2]-r, c[2]+r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev, azim); ax.set_axis_off()
    if title: ax.set_title(title, fontsize=11, pad=6)

def render_ref_module_sheet():
    tris = load(os.path.join(ROOT, 'stls', 'ref_module.stl'))
    fig = plt.figure(figsize=(15, 5.2), dpi=130)

    # 1. Front-top isometric view
    ax1 = fig.add_subplot(1, 3, 1, projection='3d')
    draw_mesh(ax1, tris, '#5b9bd5', elev=35, azim=-55, title='参比电极模块 (12 mm) · 轴测图')

    # 2. Top edge view looking into Ø9 bore
    ax2 = fig.add_subplot(1, 3, 2, projection='3d')
    draw_mesh(ax2, tris, '#5b9bd5', elev=18, azim=72, title='顶部 Ø9 进孔视角 (X=-10.5, Z=6.0)')

    # 3. 2D mid-plane (Z=6.0) cross-section diagram with exact dimensions
    ax3 = fig.add_subplot(1, 3, 3)
    # Draw outer contour
    fw, fh, r = 66.5, 74.5, 3.25
    from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
    ax3.add_patch(FancyBboxPatch((-fw/2+r, -fh/2+r), fw-2*r, fh-2*r,
                                 boxstyle=f'round,pad={r},rounding_size={r}',
                                 facecolor='#cfe0ee', edgecolor='#2b4c65', lw=1.4))
    # 28x28 window + 1x20 side gaps
    ax3.add_patch(Rectangle((-14, -12), 28, 28, facecolor='white', edgecolor='#2b4c65', lw=1.2))
    ax3.add_patch(Rectangle((-16, -8), 2, 20, facecolor='white', edgecolor='#2b4c65', lw=1.0))
    ax3.add_patch(Rectangle((14, -8), 2, 20, facecolor='white', edgecolor='#2b4c65', lw=1.0))
    # Remove internal seam lines
    ax3.add_patch(Rectangle((-14.2, -7.8), 0.4, 19.6, facecolor='white', edgecolor='none'))
    ax3.add_patch(Rectangle((13.8, -7.8), 0.4, 19.6, facecolor='white', edgecolor='none'))
    # Locator holes
    for p in [[-27.354, 18.865], [27.354, 18.865], [27.275, -15.989], [-27.275, -15.989]]:
        ax3.add_patch(Circle(p, 2.15, facecolor='white', edgecolor='#2b4c65', lw=1.0))
    # Stepped bore: Ø9 (Y=25.25..37.25) -> Ø6 (Y=16..25.25) at X=-10.5
    rx = -10.5
    ax3.add_patch(Rectangle((rx-4.5, 25.25), 9.0, 12.1, facecolor='#fff4e6', edgecolor='#d95319', lw=1.6))
    ax3.add_patch(Rectangle((rx-3.0, 15.9), 6.0, 9.4, facecolor='#fff4e6', edgecolor='#d95319', lw=1.6))
    ax3.plot([rx, rx], [14, 41], '--', color='#d95319', lw=0.9)
    # Annotations
    ax3.annotate('上 Ø9.0 × 深12.0 mm\n(X = -10.5, Z = 6.0)', xy=(rx+4.5, 31.5), xytext=(4, 30.5),
                 fontsize=9, color='#b83b00', fontweight='bold',
                 arrowprops=dict(arrowstyle='->', color='#d95319', lw=1.2))
    ax3.annotate('下 Ø6.0 × 长9.25 mm\n贯通至 28×28 电极区', xy=(rx+3.0, 20.5), xytext=(4, 21.0),
                 fontsize=9, color='#b83b00', fontweight='bold',
                 arrowprops=dict(arrowstyle='->', color='#d95319', lw=1.2))
    ax3.text(0, 2, '28×28 电极区\n(厚 12.0 mm)', ha='center', va='center', fontsize=9, color='#3a556a')
    ax3.set_xlim(-38, 38); ax3.set_ylim(-41, 43); ax3.set_aspect('equal')
    ax3.set_xlabel('X (mm)'); ax3.set_ylabel('Y (mm)')
    ax3.set_title('中平面剖面 (Z = 6.0 mm) · 上9下6阶梯孔', fontsize=11, pad=6)
    ax3.grid(alpha=0.25, ls=':')

    out = os.path.join(RENDERS, 'ref_module_preview.png')
    plt.tight_layout(); plt.savefig(out); plt.close(fig)
    print('Saved', out)

def xform(tris, trans, scale, rot_deg):
    pts = tris * np.array(scale)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sx = math.cos(rx), math.sin(rx); cy, sy = math.cos(ry), math.sin(ry); cz, sz = math.cos(rz), math.sin(rz)
    R = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]]) @ np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]) @ np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    return (pts @ R.T) + np.array(trans)

def render_stack_preview():
    m = json.load(open(os.path.join(ROOT, 'stack_manifest.json'), encoding='utf-8'))
    cache = {f: load(os.path.join(ROOT, f)) for f in m['files']}
    colors = {
        'front_endplate': '#3b444f',
        'frame': '#7ba3bd',
        'ref_module': '#2f8f83',
        'ref_electrode': '#e08b2c',
        'electrode': '#c5ccd1',
        'gland': '#3b574d',
        'gasket': '#282c30',
        'gasket_end': '#282c30',
        'bolt': '#aeb6bd',
        'washer': '#aeb6bd',
        'hex_nut': '#aeb6bd',
        'locator_pin': '#d0d5da',
    }
    fig = plt.figure(figsize=(14, 6), dpi=130)
    for col, (mode, title, elev, azim) in enumerate([
        ('assembled', '合拢装配（总厚 65.6 mm，M6×80 螺栓）', 22, -55),
        ('exploded', '爆炸视图（参比模块取代框3）', 20, -65),
    ], start=1):
        ax = fig.add_subplot(1, 2, col, projection='3d')
        all_pts = []
        for inst in m['instances']:
            t = cache[inst['stl']]
            tr = inst['exploded_translation'] if mode == 'exploded' else inst['translation']
            sc = inst['exploded_scale'] if mode == 'exploded' else inst['scale']
            rt = inst['exploded_rotation_deg'] if mode == 'exploded' else inst['rotation_deg']
            # Map (X, Y, Z) -> (Z, X, Y) so stack runs left-to-right and +Y is up!
            tw = xform(t, tr, sc, rt)
            tw_plot = tw[:, :, [2, 0, 1]]
            all_pts.append(tw_plot.reshape(-1, 3))
            alpha = 0.88 if inst['part'] in ('frame', 'ref_module') else 1.0
            fc = shade_tris(tw_plot, colors.get(inst['part'], '#888888'))
            ax.add_collection3d(Poly3DCollection(tw_plot, facecolors=fc, edgecolor='none', alpha=alpha))
        pts = np.vstack(all_pts)
        mn, mx = pts.min(0), pts.max(0); c = (mn + mx) / 2; r = (mx - mn).max() / 2 * 0.92
        ax.set_xlim(c[0]-r, c[0]+r); ax.set_ylim(c[1]-r, c[1]+r); ax.set_zlim(c[2]-r, c[2]+r)
        ax.set_box_aspect((1, 1, 1)); ax.view_init(elev, azim); ax.set_axis_off()
        ax.set_title(title, fontsize=11, pad=6)
    out = os.path.join(RENDERS, 'stack_assembly_preview.png')
    plt.tight_layout(); plt.savefig(out); plt.close(fig)
    print('Saved', out)

if __name__ == '__main__':
    render_ref_module_sheet()
    render_stack_preview()
