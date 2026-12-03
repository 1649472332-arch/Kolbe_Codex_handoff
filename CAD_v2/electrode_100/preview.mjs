import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';

const root = path.dirname(fileURLToPath(import.meta.url));
const dependencies = process.argv[2] || root;
const require = createRequire(path.join(path.resolve(dependencies), 'package.json'));
const {build} = require('esbuild');
const result = await build({
  stdin: {resolveDir: path.resolve(dependencies), contents: `
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';

const scene = new THREE.Scene();
scene.background = new THREE.Color('#eaf0f6');
const stage = document.querySelector('main');
const camera = new THREE.PerspectiveCamera(35, 1, 1, 4000);
camera.position.set(435, 320, -560);
const renderer = new THREE.WebGLRenderer({antialias: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
stage.append(renderer.domElement);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0, 50);
controls.update();
scene.add(new THREE.HemisphereLight(0xffffff, 0x808a91, 2.1));
const key = new THREE.DirectionalLight(0xffffff, 2.4);
key.position.set(200, 320, -300);
scene.add(key);

const offsets = {
  FrontTube: -220, FrontBlind: -220, FrontBacking: -160, FrontInsulator: -118,
  FrontPin1: -95, FrontPin2: -95, Gasket1: -75, Frame1: -44, Electrode1: -27,
  Gland1: -27, Gasket2: 0, Frame2: 30, Electrode2: 49, Gland2: 49, Gasket3: 75,
  RearPin1: 95, RearPin2: 95, RearInsulator: 118, RearBacking: 160,
  RearTube: 220, RearBlind: 220,
};
const parts = JSON.parse(document.querySelector('#geometry').textContent).map(part => {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(part.points.flat(), 3));
  geo.setIndex(part.triangles.flat());
  const faceted = geo.toNonIndexed();
  faceted.computeVertexNormals();
  const mesh = new THREE.Mesh(faceted, new THREE.MeshStandardMaterial({
    color: new THREE.Color(...part.color), side: THREE.DoubleSide, roughness: 0.67
  }));
  scene.add(mesh);
  const z = part.points.reduce((sum, point) => sum + point[2], 0) / part.points.length;
  return {mesh, offset: offsets[part.name] ?? 2.4 * (z - 50), hardware: /^(Bolt|Nut|FrontWasher|RearWasher)/.test(part.name)};
});
const slider = document.querySelector('#explode');
const hardware = document.querySelector('#hardware');
function place() {
  for (const part of parts) {
    part.mesh.position.z = Number(slider.value) * part.offset;
    part.mesh.visible = !part.hardware || hardware.checked;
  }
}
slider.addEventListener('input', place);
hardware.addEventListener('change', place);
document.querySelector('#reset').onclick = () => {
  slider.value = 0;
  hardware.checked = true;
  controls.reset();
  place();
};
document.querySelector('#download').onclick = () => {
  const binary = Uint8Array.from(atob(document.querySelector('#stl').textContent), char => char.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([binary], {type: 'model/stl'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'Kolbe100.stl';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
new ResizeObserver(() => {
  camera.aspect = stage.clientWidth / stage.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(stage.clientWidth, stage.clientHeight);
}).observe(stage);
place();
renderer.setAnimationLoop(() => renderer.render(scene, camera));
`},
  bundle: true, write: false, minify: true, format: 'iife',
});
const generated = path.join(root, 'generated');
const geometry = fs.readFileSync(path.join(root, 'mesh-work.json'), 'utf8');
const stl = fs.readFileSync(path.join(generated, 'Kolbe100.stl')).toString('base64');
fs.writeFileSync(path.join(generated, 'Kolbe100_preview.html'), `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kolbe 100 × 100 mm 装配</title>
<style>
* { box-sizing:border-box } body { margin:0; height:100dvh; display:flex; flex-direction:column;
font:14px system-ui,sans-serif; background:#eaf0f6; color:#152f43 }
header { background:white; padding:14px 20px; border-bottom:1px solid #cad6e1 }
h1 { font-size:20px; margin:0 0 5px } p { margin:0; color:#496275 }
main { flex:1; min-height:0; touch-action:none } canvas { display:block }
footer { display:flex; flex-wrap:wrap; align-items:center; gap:12px; background:white; padding:12px 20px }
label { display:flex; align-items:center; gap:8px } button { font:inherit; color:inherit; padding:7px 12px;
background:#f4f8fb; border:1px solid #b4c8d8; border-radius:4px; cursor:pointer }
</style></head><body>
<header><h1>Kolbe 100 × 100 mm 电解池</h1><p>工程评审 · 拖动旋转，滚动缩放</p></header>
<main aria-label="装配的交互式 CAD 网格"></main>
<footer><label>爆炸视图<input type="range" id="explode" min="0" max="1" step="0.01" value="0"></label>
<label><input type="checkbox" id="hardware" checked>贯穿紧固件</label>
<button id="reset">复位</button><button id="download">下载装配 STL</button></footer>
<script type="application/json" id="geometry">${geometry}</script>
<script type="application/octet-stream" id="stl">${stl}</script>
<script>${result.outputFiles[0].text}</script></body></html>`);
