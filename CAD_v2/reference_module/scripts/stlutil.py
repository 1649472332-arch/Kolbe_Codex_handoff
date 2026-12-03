import struct, sys, numpy as np

def load(f):
    d = open(f, 'rb').read()
    if d[:5] == b'solid' and b'facet' in d[:300]:
        v = [list(map(float, l.split()[1:4])) for l in d.decode().splitlines() if l.strip().startswith('vertex')]
        return np.array(v, dtype=np.float64).reshape(-1, 3, 3)
    n = struct.unpack('<I', d[80:84])[0]
    a = np.frombuffer(d[84:84 + n * 50], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
    return a['v'].reshape(-1, 3, 3).astype(np.float64)

def volume(t):
    return np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6

def save_binary(t, f):
    with open(f, 'wb') as o:
        o.write(b'binary STL'.ljust(80, b' ')); o.write(struct.pack('<I', len(t)))
        for tri in t.astype(np.float32):
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0]); l = np.linalg.norm(n)
            o.write(struct.pack('<3f', *(n / l if l else n))); o.write(tri.tobytes()); o.write(b'\0\0')

if __name__ == '__main__':
    for f in sys.argv[1:]:
        t = load(f); v = t.reshape(-1, 3)
        print(f, len(t), 'vol %.2f' % volume(t), 'bbox', np.round(v.min(0), 3), np.round(v.max(0), 3))
