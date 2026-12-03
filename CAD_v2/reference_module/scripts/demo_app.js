import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';

const data = window.__KOLBE_DATA__;
const manifest = data.manifest;

// Decode base64 binary STL -> BufferGeometry
const loader = new STLLoader();
const geoCache = new Map();
for (const [stlPath, b64] of Object.entries(data.stls)) {
  const bin = atob(b64);
  const buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  const g = loader.parse(buf.buffer);
  g.computeVertexNormals();
  geoCache.set(stlPath, g);
}

// Scene setup (Y up, Z stack axis)
const viewport = document.getElementById('viewport');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(viewport.clientWidth, viewport.clientHeight);
renderer.localClippingEnabled = true;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
viewport.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#eef2f6');

const camera = new THREE.PerspectiveCamera(36, viewport.clientWidth / viewport.clientHeight, 0.5, 2000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;

// Lighting
scene.add(new THREE.HemisphereLight('#ffffff', '#b8c6d4', 1.1));
const key = new THREE.DirectionalLight('#ffffff', 1.25);
key.position.set(120, 160, 140);
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
scene.add(key);
const fill = new THREE.DirectionalLight('#dce8f5', 0.65);
fill.position.set(-140, 80, -100);
scene.add(fill);
const rim = new THREE.DirectionalLight('#fff5e8', 0.4);
rim.position.set(0, -120, 80);
scene.add(rim);

// Subtle grid floor
const grid = new THREE.GridHelper(320, 32, '#cbd5df', '#dde4ec');
grid.position.set(0, -68, 30);
scene.add(grid);

// Clipping plane (cuts along X or Z)
const clipPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 200);
let clipEnabled = false;

const MAT_STYLES = {
  front_endplate: { color: '#333d47', roughness: 0.55, metalness: 0.12 },
  frame:          { color: '#6b9ab8', roughness: 0.35, metalness: 0.05, translucent: true, opacity: 0.55 },
  ref_module:     { color: '#1f8f82', roughness: 0.32, metalness: 0.05, translucent: true, opacity: 0.65 },
  ref_electrode:  { color: '#e68a2e', roughness: 0.28, metalness: 0.15 },
  electrode:      { color: '#cfd6dc', roughness: 0.30, metalness: 0.72 },
  gland:          { color: '#2e5446', roughness: 0.72, metalness: 0.05 },
  gasket:         { color: '#24282c', roughness: 0.80, metalness: 0.05 },
  gasket_end:     { color: '#24282c', roughness: 0.80, metalness: 0.05 },
  bolt:           { color: '#b4bcc4', roughness: 0.28, metalness: 0.78 },
  washer:         { color: '#b4bcc4', roughness: 0.28, metalness: 0.78 },
  hex_nut:        { color: '#aeb6be', roughness: 0.30, metalness: 0.75 },
  locator_pin:    { color: '#d5dce2', roughness: 0.22, metalness: 0.85 },
};

const meshes = new Map();
const rootGroup = new THREE.Group();
scene.add(rootGroup);

function deg2rad(d) { return d * Math.PI / 180; }

for (const inst of manifest.instances) {
  const st = MAT_STYLES[inst.part] || { color: '#8899aa', roughness: 0.5, metalness: 0.1 };
  const mat = new THREE.MeshStandardMaterial({
    color: st.color,
    roughness: st.roughness,
    metalness: st.metalness,
    transparent: !!st.translucent,
    opacity: st.translucent ? st.opacity : 1.0,
    side: THREE.DoubleSide,
    clippingPlanes: [],
  });
  const mesh = new THREE.Mesh(geoCache.get(inst.stl), mat);
  mesh.userData = { inst, baseStyle: st };
  mesh.castShadow = !st.translucent;
  mesh.receiveShadow = true;

  // Crisp edge overlay for frames & ref_module
  if (inst.part === 'frame' || inst.part === 'ref_module' || inst.part === 'front_endplate') {
    const edges = new THREE.EdgesGeometry(geoCache.get(inst.stl), 28);
    const lineMat = new THREE.LineBasicMaterial({
      color: inst.part === 'ref_module' ? '#0d4a43' : '#1e2c38',
      transparent: true,
      opacity: inst.part === 'front_endplate' ? 0.22 : 0.38,
      clippingPlanes: [],
    });
    const line = new THREE.LineSegments(edges, lineMat);
    mesh.add(line);
    mesh.userData.edgeLine = line;
  }

  rootGroup.add(mesh);
  meshes.set(inst.id, mesh);
}

// State
let explodeT = 0.0;
let selectedId = null;
let isoMode = 'ghost'; // 'ghost' | 'hide'
let translucentFrames = true;
let showRefElectrode = true;

function applyTransforms() {
  for (const inst of manifest.instances) {
    const m = meshes.get(inst.id);
    const a = inst.translation, b = inst.exploded_translation;
    m.position.set(
      a[0] + (b[0] - a[0]) * explodeT,
      a[1] + (b[1] - a[1]) * explodeT,
      a[2] + (b[2] - a[2]) * explodeT
    );
    const sa = inst.scale, sb = inst.exploded_scale;
    m.scale.set(
      sa[0] + (sb[0] - sa[0]) * explodeT,
      sa[1] + (sb[1] - sa[1]) * explodeT,
      sa[2] + (sb[2] - sa[2]) * explodeT
    );
    const ra = inst.rotation_deg;
    m.rotation.set(deg2rad(ra[0]), deg2rad(ra[1]), deg2rad(ra[2]), 'XYZ');
  }
  const pct = Math.round(explodeT * 100);
  document.getElementById('explodeVal').textContent = pct + '%';
  document.getElementById('explodeSlider').value = String(pct);
  const stackT = (manifest.derived.total_stack_t + (manifest.derived.free_total_stack_t - manifest.derived.total_stack_t) * explodeT).toFixed(1);
  document.getElementById('stackThickBadge').textContent = explodeT > 0.01 ? `爆炸展开 ${pct}%` : `合拢总厚 ${stackT} mm`;
}

function applyAppearance() {
  const planes = clipEnabled ? [clipPlane] : [];
  for (const [id, m] of meshes.entries()) {
    const { inst, baseStyle, edgeLine } = m.userData;
    const isRefEl = inst.part === 'ref_electrode';
    if (isRefEl && !showRefElectrode) {
      m.visible = false;
      continue;
    }
    const isSel = selectedId === id;
    const isOther = selectedId && !isSel;
    if (isOther && isoMode === 'hide') {
      m.visible = false;
      continue;
    }
    m.visible = true;
    const mat = m.material;
    mat.clippingPlanes = planes;
    if (edgeLine) edgeLine.material.clippingPlanes = planes;

    if (isOther && isoMode === 'ghost') {
      mat.transparent = true;
      mat.opacity = 0.12;
      mat.depthWrite = false;
      mat.emissive.set('#000000');
      if (edgeLine) edgeLine.material.opacity = 0.06;
    } else {
      const wantTrans = translucentFrames && !!baseStyle.translucent;
      mat.transparent = wantTrans;
      mat.opacity = wantTrans ? baseStyle.opacity : 1.0;
      mat.depthWrite = !wantTrans;
      mat.emissive.set(isSel ? '#1d4d5e' : '#000000');
      mat.emissiveIntensity = isSel ? 0.35 : 0;
      if (edgeLine) edgeLine.material.opacity = isSel ? 0.75 : (inst.part === 'front_endplate' ? 0.22 : 0.38);
    }
  }
}

// Camera animation
let camAnim = null;
function flyTo(pos, target, ms = 420) {
  camAnim = {
    t0: performance.now(), ms,
    p0: camera.position.clone(), p1: pos.clone(),
    c0: controls.target.clone(), c1: target.clone(),
  };
}

function fitAll() {
  const box = new THREE.Box3();
  for (const m of meshes.values()) if (m.visible) box.expandByObject(m);
  if (box.isEmpty()) return;
  const c = box.getCenter(new THREE.Vector3());
  const s = box.getSize(new THREE.Vector3());
  const r = Math.max(s.x, s.y, s.z) * 0.95;
  flyTo(new THREE.Vector3(c.x + r * 1.15, c.y + r * 0.72, c.z + r * 1.25), c);
}

function focusPart(id) {
  const m = meshes.get(id);
  if (!m) return;
  const box = new THREE.Box3().setFromObject(m);
  const c = box.getCenter(new THREE.Vector3());
  const s = box.getSize(new THREE.Vector3());
  const r = Math.max(s.x, s.y, s.z, 35) * 1.35;
  flyTo(new THREE.Vector3(c.x - r * 0.65, c.y + r * 0.75, c.z + r * 1.1), c);
}

// Selection UI
function updateInfoCard() {
  const card = document.getElementById('infoCard');
  if (!selectedId) {
    card.innerHTML = `
      <div class="card-title">完整装配 · 含参比电极模块</div>
      <div class="kv"><span>层序</span><b>前板 | G1 | 框1 | G2 | 框2 | G3 | 参比模块 | G4 | 后板</b></div>
      <div class="kv"><span>合拢总厚</span><b>65.6 mm（自由 66.4 mm）</b></div>
      <div class="kv"><span>参比模块</span><b>66.5 × 74.5 × 12.0 mm（取代框3）</b></div>
      <div class="kv"><span>阶梯贯通孔</span><b>上 Ø9.0×12 mm → 下 Ø6.0×9.25 mm（X=-10.5）</b></div>
      <div class="kv"><span>夹紧螺栓</span><b>8 × M6×80 + 外置螺母</b></div>
    `;
    return;
  }
  const inst = meshes.get(selectedId).userData.inst;
  const d = inst.nominal_dims_mm.map(v => Number(v.toFixed(2))).join(' × ');
  const extra = inst.id === 'ref_module'
    ? `<div class="note">基于「无槽·仅电极区」加厚至 12.0 mm；顶部 X=-10.5、Z=6.0 开 上 Ø9×12 mm → 下 Ø6×9.25 mm 贯通孔至 28×28 电极区，前后壁厚各 1.5 mm，避开顶部 M6 螺杆（间隙 3.0 mm）与后端板顶筋（Z 间隙 0.3 mm）。</div>`
    : inst.id === 'ref_electrode'
    ? `<div class="note">示意件（上 Ø8.8 + 下 Ø5.8），用于确认插入深度与顶部 M6 螺杆 / 后端板凸筋避让。</div>`
    : '';
  card.innerHTML = `
    <div class="card-title">${inst.display_name.zh}</div>
    <div class="kv"><span>英文名</span><b>${inst.display_name.en}</b></div>
    <div class="kv"><span>名义尺寸</span><b>${d} mm</b></div>
    <div class="kv"><span>材质</span><b>${inst.material}</b></div>
    ${extra}
  `;
}

function selectPart(id, doFly = true) {
  selectedId = id;
  document.querySelectorAll('.chip').forEach(el => el.classList.toggle('active', el.dataset.id === id));
  applyAppearance();
  updateInfoCard();
  if (id && doFly) focusPart(id);
}

// Build sidebar chips
const stackChips = document.getElementById('stackChips');
for (const id of manifest.groups.stack) {
  const inst = meshes.get(id).userData.inst;
  const btn = document.createElement('button');
  btn.className = 'chip' + (id === 'ref_module' ? ' highlight-ref' : '');
  btn.dataset.id = id;
  btn.innerHTML = `<strong>${inst.display_name.zh}</strong><span>${inst.nominal_dims_mm[2]} mm</span>`;
  btn.onclick = () => selectPart(selectedId === id ? null : id);
  stackChips.appendChild(btn);
}

// Wire controls
document.getElementById('explodeSlider').addEventListener('input', e => {
  explodeT = Number(e.target.value) / 100;
  applyTransforms();
});
document.getElementById('btnExplode').onclick = () => { explodeT = 1; applyTransforms(); fitAll(); };
document.getElementById('btnCollapse').onclick = () => { explodeT = 0; applyTransforms(); fitAll(); };
document.getElementById('btnShowAll').onclick = () => { selectPart(null, false); fitAll(); };
document.getElementById('btnReset').onclick = () => {
  explodeT = 0; clipEnabled = false;
  document.getElementById('clipToggle').checked = false;
  document.getElementById('clipControls').style.display = 'none';
  applyTransforms(); selectPart(null, false); fitAll();
};
document.getElementById('btnFocusRef').onclick = () => {
  selectPart('ref_module', false);
  const m = meshes.get('ref_module');
  const box = new THREE.Box3().setFromObject(m);
  const c = box.getCenter(new THREE.Vector3());
  flyTo(new THREE.Vector3(c.x - 42, c.y + 52, c.z + 48), new THREE.Vector3(c.x - 8, c.y + 18, c.z));
};
document.getElementById('btnDownloadStl').onclick = () => {
  const bin = atob(data.stls['stls/ref_module.stl']);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
  const a = document.createElement('a');
  a.href = url; a.download = 'ref_module_12mm_9to6.stl'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
document.getElementById('btnGhost').onclick = () => {
  isoMode = 'ghost';
  document.getElementById('btnGhost').classList.add('active');
  document.getElementById('btnHide').classList.remove('active');
  applyAppearance();
};
document.getElementById('btnHide').onclick = () => {
  isoMode = 'hide';
  document.getElementById('btnHide').classList.add('active');
  document.getElementById('btnGhost').classList.remove('active');
  applyAppearance();
};
document.getElementById('transToggle').onchange = e => { translucentFrames = e.target.checked; applyAppearance(); };
document.getElementById('refElToggle').onchange = e => { showRefElectrode = e.target.checked; applyAppearance(); };

// Section cut controls (default: cut through Z=37.0 midplane of ref_module or X=-11.5 bore axis!)
const clipSlider = document.getElementById('clipSlider');
const clipAxis = document.getElementById('clipAxis');
function updateClipPlane() {
  const v = Number(clipSlider.value);
  document.getElementById('clipVal').textContent = v.toFixed(1) + ' mm';
  if (clipAxis.value === 'z') clipPlane.set(new THREE.Vector3(0, 0, -1), v);
  else clipPlane.set(new THREE.Vector3(-1, 0, 0), v);
}
document.getElementById('clipToggle').onchange = e => {
  clipEnabled = e.target.checked;
  document.getElementById('clipControls').style.display = clipEnabled ? 'block' : 'none';
  updateClipPlane();
  applyAppearance();
};
clipAxis.onchange = () => {
  if (clipAxis.value === 'z') { clipSlider.min = 0; clipSlider.max = 68; clipSlider.value = 39; }
  else { clipSlider.min = -40; clipSlider.max = 40; clipSlider.value = -10.5; }
  updateClipPlane();
};
clipSlider.oninput = updateClipPlane;

// 3D click-to-select
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let downXY = null;
renderer.domElement.addEventListener('pointerdown', e => { downXY = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', e => {
  if (!downXY || Math.hypot(e.clientX - downXY[0], e.clientY - downXY[1]) > 5) return;
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects([...meshes.values()].filter(m => m.visible), false);
  if (hits.length) selectPart(hits[0].object.userData.inst.id, false);
});

function syncSize() {
  const w = Math.max(200, viewport.clientWidth);
  const h = Math.max(300, viewport.clientHeight);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
}
window.addEventListener('resize', syncSize);
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(syncSize).observe(viewport);
syncSize();

// Init
applyTransforms();
applyAppearance();
updateInfoCard();
fitAll();

function animate(now) {
  requestAnimationFrame(animate);
  if (camAnim) {
    const u = Math.min(1, (now - camAnim.t0) / camAnim.ms);
    const e = 1 - Math.pow(1 - u, 3);
    camera.position.lerpVectors(camAnim.p0, camAnim.p1, e);
    controls.target.lerpVectors(camAnim.c0, camAnim.c1, e);
    if (u >= 1) camAnim = null;
  }
  controls.update();
  renderer.render(scene, camera);
}
requestAnimationFrame(animate);
