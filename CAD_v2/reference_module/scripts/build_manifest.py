import hashlib, json, math, os, struct
import numpy as np
from stlutil import load, volume, save_binary

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STLS = os.path.join(ROOT, 'stls')

def sha256_file(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()

def ensure_binary(p):
    d = open(p, 'rb').read()
    if d[:5] == b'solid' and b'facet' in d[:300]:
        t = load(p)
        save_binary(t, p)

def transform_bbox(local_bbox, trans, scale, rot_deg):
    lo, hi = np.array(local_bbox[0]), np.array(local_bbox[1])
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    corners = corners * np.array(scale)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    # OpenSCAD rotate([rx, ry, rz]) = Rz * Ry * Rx
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    Ry = np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    Rz = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    R = Rz @ Ry @ Rx
    pts = (corners @ R.T) + np.array(trans)
    return [pts.min(0).tolist(), pts.max(0).tolist()]

def main():
    files_meta = {}
    for name in sorted(os.listdir(STLS)):
        if not name.endswith('.stl'):
            continue
        p = os.path.join(STLS, name)
        ensure_binary(p)
        t = load(p)
        v = t.reshape(-1, 3)
        uniq = np.unique(np.round(v, 5), axis=0)
        files_meta[f'stls/{name}'] = {
            'components': 1,
            'local_bbox_mm': [v.min(0).tolist(), v.max(0).tolist()],
            'sha256': sha256_file(p),
            'triangles': int(len(t)),
            'vertices': int(len(uniq)),
            'volume_mm3': float(volume(t)),
        }

    # Stack geometry constants (must match kolbe_ref_stack.scad)
    plate_t = 20.0
    plate_h = 21.8
    frame_w, frame_h, frame_t = 66.5, 74.5, 5.6
    ref_t = 12.0
    gasket_t = 0.8
    seal_gap = 0.6
    washer_t = 1.6
    nut_h = 5.0
    bolt_h = 80.0
    pin_d, pin_len, pin_inset = 4.0, 8.0, 5.8
    pin_refs = [[-29.0, 20.0], [29.0, -17.0]]
    pin_points = [[p[0]*(1-2/math.hypot(*p)), p[1]*(1-2/math.hypot(*p))] for p in pin_refs]
    bolt_points = [[46,50],[0,50],[-46,50],[-46,0],[-46,-50],[0,-50],[46,-50],[46,0]]
    explode_gap = 14.0
    cell_pitch = 43.0

    # Compressed Z coordinates
    z_g1 = plate_t                                      # 20.0
    z_f1 = z_g1 + seal_gap                              # 20.6
    z_g2 = z_f1 + frame_t                               # 26.2
    z_f2 = z_g2 + seal_gap                              # 26.8
    z_g3 = z_f2 + frame_t                               # 32.4
    z_ref = z_g3 + seal_gap                             # 33.0
    z_g4 = z_ref + ref_t                                # 41.0
    plate_spacing = z_g4 + seal_gap + plate_t           # 61.6
    free_spacing = 2*plate_t + 2*frame_t + ref_t + 4*gasket_t  # 62.4

    # Exploded Z coordinates
    ez_g1 = plate_h + explode_gap                       # 35.8
    ez_f1 = ez_g1 + gasket_t + explode_gap              # 50.6
    ez_f2 = ez_f1 + cell_pitch                          # 93.6
    ez_ref = ez_f2 + cell_pitch                         # 136.6
    ez_g4 = ez_ref + ref_t + explode_gap                # 158.6
    rear_ex = ez_g4 + gasket_t + explode_gap + plate_h  # 195.2

    instances = []
    def add(id_, part, stl, trans, scale, ex_trans, zh, en, mat, nom_dim, act_dim, group, seq=-1, hw=-1, rot=(0,0,0)):
        lb = files_meta[stl]['local_bbox_mm']
        instances.append({
            'id': id_,
            'part': part,
            'stl': stl,
            'display_name': {'zh': zh, 'en': en},
            'material': mat,
            'group': group,
            'sequence_index': seq,
            'hardware_index': hw,
            'translation': list(trans),
            'scale': list(scale),
            'rotation_deg': list(rot),
            'exploded_translation': list(ex_trans),
            'exploded_scale': [1, 1, 1],
            'exploded_rotation_deg': list(rot),
            'mirror': [False, False, False],
            'nominal_dims_mm': list(nom_dim),
            'assembled_dims_mm': list(act_dim),
            'local_bbox_mm': lb,
            'assembled_bbox_mm': transform_bbox(lb, trans, scale, rot),
            'exploded_bbox_mm': transform_bbox(lb, ex_trans, [1,1,1], rot),
        })

    # Stack (front to rear)
    add('front_endplate', 'front_endplate', 'stls/front_endplate.stl',
        [0,0,0], [1,1,1], [0,0,0], '前端板', 'Front endplate', 'polymer',
        [112,120,plate_h], [112,120,plate_h], 'stack', seq=0)
    add('gasket_1', 'gasket_end', 'stls/gasket_end.stl',
        [0,0,z_g1], [1,1,seal_gap/gasket_t], [0,0,ez_g1], '端部垫片1', 'End gasket 1', 'EPDM',
        [66,74,gasket_t], [66,74,seal_gap], 'stack', seq=1)

    for idx, (zf, ezf) in enumerate([(z_f1, ez_f1), (z_f2, ez_f2)], start=1):
        base_seq = 2 + 4*(idx-1)
        add(f'frame_{idx}', 'frame', 'stls/frame.stl',
            [0,0,zf], [1,1,1], [0,0,ezf], f'通用框{idx}', f'Universal frame {idx}', 'polymer',
            [frame_w,frame_h,frame_t], [frame_w,frame_h,frame_t], 'stack', seq=base_seq)
        add(f'electrode_{idx}', 'electrode', 'stls/electrode.stl',
            [0,0,zf], [1,1,1], [0,0,ezf+12], f'框内电极{idx}', f'In-frame electrode {idx}', 'titanium',
            [30,58,1], [30,58,1], 'stack', seq=base_seq+1)
        add(f'gland_{idx}', 'gland', 'stls/gland.stl',
            [0,0,zf], [1,1,1], [0,7,ezf+21], f'极耳密封块{idx}', f'Tab seal insert {idx}', 'EPDM',
            [10,4.6,2.5], [10,4.6,2.5], 'stack', seq=base_seq+2)
        add(f'gasket_{idx+1}', 'gasket', 'stls/gasket.stl',
            [0,0,zf+frame_t], [1,1,seal_gap/gasket_t], [0,0,ezf+30], f'中间垫片{idx+1}', f'Intermediate gasket {idx+1}', 'EPDM',
            [66,74,gasket_t], [66,74,seal_gap], 'stack', seq=base_seq+3)

    # Reference electrode module (replaces Frame 3) + schematic reference electrode
    add('ref_module', 'ref_module', 'stls/ref_module.stl',
        [0,0,z_ref], [1,1,1], [0,0,ez_ref], '参比电极模块 (12mm)', 'Reference module (12mm)', 'reference_module',
        [frame_w,frame_h,ref_t], [frame_w,frame_h,ref_t], 'stack', seq=10)
    add('ref_electrode', 'ref_electrode', 'stls/ref_electrode.stl',
        [0,0,z_ref], [1,1,1], [0,22,ez_ref], '参比电极示意', 'Reference electrode (schematic)', 'reference_electrode',
        [8.8,58.25,8.8], [8.8,58.25,8.8], 'stack', seq=11)

    # G4 (flipped) and Rear endplate (flipped)
    add('gasket_4', 'gasket_end', 'stls/gasket_end.stl',
        [0,0,z_g4+seal_gap], [1,1,seal_gap/gasket_t], [0,0,ez_g4+gasket_t], '端部垫片4', 'End gasket 4', 'EPDM',
        [66,74,gasket_t], [66,74,seal_gap], 'stack', seq=12, rot=(0,180,0))
    add('rear_endplate', 'front_endplate', 'stls/front_endplate.stl',
        [0,0,plate_spacing], [1,1,1], [0,0,rear_ex], '后端板（同款翻面）', 'Rear endplate (flipped)', 'polymer',
        [112,120,plate_h], [112,120,plate_h], 'stack', seq=13, rot=(0,180,0))

    # Locator pins
    for rear in (False, True):
        for i, p in enumerate(pin_points):
            xy = [-p[0], p[1]] if rear else [p[0], p[1]]
            z = (plate_spacing - plate_t + pin_inset) if rear else (plate_t - pin_inset)
            ez = (rear_ex - plate_h - 3) if rear else (plate_h + 3)
            add(f'{"rear" if rear else "front"}_pin_{i+1}', 'locator_pin', 'stls/locator_pin.stl',
                [xy[0],xy[1],z], [1,1,1], [xy[0],xy[1],ez],
                f'{"后端" if rear else "前端"}短销{i+1}', f'{"Rear" if rear else "Front"} pin {i+1}',
                'steel', [pin_d,pin_d,pin_len], [pin_d,pin_d,pin_len], 'locators', hw=i,
                rot=(0,180,0) if rear else (0,0,0))

    # Bolts (M6x80), washers, nuts
    for i, bp in enumerate(bolt_points):
        add(f'bolt_{i+1}', 'bolt', 'stls/bolt.stl',
            [bp[0],bp[1],-washer_t], [1,1,1], [bp[0],bp[1],-2*explode_gap-washer_t-bolt_h-i*2],
            f'螺栓 M6×80 #{i+1}', f'Bolt M6×80 #{i+1}', 'steel', [10,10,bolt_h+6], [10,10,bolt_h+6], 'bolts', hw=i)
        add(f'washer_{i+1}', 'washer', 'stls/washer.stl',
            [bp[0],bp[1],-washer_t], [1,1,1], [bp[0],bp[1],-explode_gap-washer_t-i*2],
            f'前垫圈{i+1}', f'Front washer {i+1}', 'steel', [12,12,washer_t], [12,12,washer_t], 'washers', hw=i)
        add(f'rear_washer_{i+1}', 'washer', 'stls/washer.stl',
            [bp[0],bp[1],plate_spacing], [1,1,1], [bp[0],bp[1],rear_ex+explode_gap+i*2],
            f'后垫圈{i+1}', f'Rear washer {i+1}', 'steel', [12,12,washer_t], [12,12,washer_t], 'washers', hw=i)
        add(f'nut_{i+1}', 'hex_nut', 'stls/hex_nut.stl',
            [bp[0],bp[1],plate_spacing+washer_t], [1,1,1], [bp[0],bp[1],rear_ex+2*explode_gap+washer_t+i*2],
            f'外置螺母{i+1}', f'Hex nut {i+1}', 'steel', [10/math.cos(math.pi/6),10,nut_h], [10/math.cos(math.pi/6),10,nut_h], 'nuts', hw=i)

    manifest = {
        'schema_version': 1,
        'units': 'mm',
        'axis': {'stack': '+Z', 'up': '+Y'},
        'seal_mode': 'flat_gasket',
        'gasket_material': 'EPDM',
        'source_sha256': sha256_file(os.path.join(ROOT, 'kolbe_ref_stack.scad')),
        'parameters': {
            'work_frame_count': 2,
            'ref_module_t_mm': ref_t,
            'ref_bore_x_mm': -10.5,
            'ref_bore_z_mm': 6.0,
            'ref_bore_outer_d_mm': 9.0,
            'ref_bore_outer_depth_mm': 12.0,
            'ref_bore_inner_d_mm': 6.0,
            'ref_bore_inner_length_mm': 9.25,
            'frame_t_mm': frame_t,
            'endplate_t_mm': plate_t,
            'gasket_t_mm': gasket_t,
            'gasket_compression_ratio': 0.25,
            'bolt_length_mm': bolt_h,
        },
        'derived': {
            'total_stack_t': plate_spacing,
            'free_total_stack_t': free_spacing,
            'seal_gap': seal_gap,
            'bolt_length_mm': bolt_h,
        },
        'groups': {
            'stack': [x['id'] for x in instances if x['group'] == 'stack'],
            'locators': [x['id'] for x in instances if x['group'] == 'locators'],
            'bolts': [x['id'] for x in instances if x['group'] == 'bolts'],
            'washers': [x['id'] for x in instances if x['group'] == 'washers'],
            'nuts': [x['id'] for x in instances if x['group'] == 'nuts'],
        },
        'files': files_meta,
        'instances': instances,
    }

    out_path = os.path.join(ROOT, 'stack_manifest.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # Also refresh output copy as binary STL
    import shutil
    old_out = os.path.abspath(os.path.join(ROOT, '..', '..', 'output', '参比电极模块_8mm_6to3.2孔.stl'))
    if os.path.exists(old_out):
        os.remove(old_out)
    shutil.copy2(os.path.join(STLS, 'ref_module.stl'),
                 os.path.abspath(os.path.join(ROOT, '..', '..', 'output', '参比电极模块_12mm_上9下6孔.stl')))

    # Clearance checks
    # 1. Ø9 ref bore at (X=-10.5, Z=33.0+6.0=39.0) vs top center M6 bolt at (X=0, Y=50)
    bolt_gap_x = abs(-10.5 - 0.0) - 4.5 - 3.0
    # 2. Ø9 ref bore max Z (39.0+4.5=43.5) vs rear endplate top rail tip Z (z_ref+ref_t+0.6-1.8 = 43.8)
    rail_gap_z = (z_ref + ref_t + seal_gap - 1.8) - (z_ref + ref_t / 2.0 + 4.5)
    # 3. Minimum wall thickness around Ø9 bore in Z
    wall_z = (ref_t - 9.0) / 2.0
    # 4. Distance from Ø9 bore to upper-left locator hole (-27.354, 18.865, Ø4.3)
    loc_gap_x = abs(-10.5 - (-27.354)) - 4.5 - 2.15
    print(f'Manifest written: {out_path} ({len(instances)} instances, stack={plate_spacing:.1f} mm, free={free_spacing:.1f} mm)')
    print(f'Clearance checks:')
    print(f'  Wall around Ø9 bore in Z:           {wall_z:.2f} mm (front & rear)')
    print(f'  Ø9 tube to top center M6 bolt:      {bolt_gap_x:.2f} mm')
    print(f'  Ø9 tube to rear endplate top rail:  {rail_gap_z:.2f} mm (in Z, full clearance)')
    print(f'  Ø9 bore to upper-left locator hole: {loc_gap_x:.2f} mm')
    assert wall_z >= 1.5 - 1e-6 and bolt_gap_x >= 3.0 - 1e-6 and rail_gap_z > 0.2 and loc_gap_x > 5.0

if __name__ == '__main__':
    main()
