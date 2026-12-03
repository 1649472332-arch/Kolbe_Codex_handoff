import sys, numpy as np
sys.path.insert(0, __file__.rsplit('\\', 1)[0])
from stlutil import load

def thickness_map(t, step=0.25, ext=(34, 38)):
    xs = np.arange(-ext[0], ext[0], step) + step / 2; ys = np.arange(-ext[1], ext[1], step) + step / 2
    X, Y = np.meshgrid(xs, ys); H = np.zeros_like(X)
    for tri in t:
        a, b, c = tri
        n_z = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(n_z) < 1e-12: continue
        x0, x1 = min(tri[:, 0]), max(tri[:, 0]); y0, y1 = min(tri[:, 1]), max(tri[:, 1])
        ix = (xs >= x0) & (xs <= x1); iy = (ys >= y0) & (ys <= y1)
        if not ix.any() or not iy.any(): continue
        px, py = np.meshgrid(xs[ix], ys[iy])
        d = n_z
        l1 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / d
        l2 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / d
        l3 = 1 - l1 - l2
        inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        z = l1 * a[2] + l2 * b[2] + l3 * c[2]
        # outward normal z sign: top faces (+) add z, bottom faces (-) subtract z
        contrib = np.where(inside, np.sign(d) * z, 0)
        H[np.ix_(iy, ix)] += contrib
    return xs, ys, H

if __name__ == '__main__':
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    a, b, out = sys.argv[1], sys.argv[2], sys.argv[3]
    xs, ys, Ha = thickness_map(load(a)); _, _, Hb = thickness_map(load(b))
    D = Ha - Hb
    print('max |diff|', np.abs(D).max(), 'area>0.05:', (np.abs(D) > 0.05).sum() * 0.0625, 'vol diff', D.sum() * 0.0625)
    fig, ax = plt.subplots(1, 3, figsize=(15, 5.5))
    for k, (M, tt) in enumerate([(Ha, 'A'), (Hb, 'B'), (D, 'A-B')]):
        im = ax[k].imshow(M, origin='lower', extent=[xs[0], xs[-1], ys[0], ys[-1]], cmap='viridis' if k < 2 else 'RdBu')
        ax[k].set_title(tt); plt.colorbar(im, ax=ax[k])
    plt.tight_layout(); plt.savefig(out)
