import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const __dir = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dir, '..');
const scratchBuild = 'C:/Users/16494/.gemini/antigravity/brain/7b9adc59-4839-4be6-90e7-4c886e2a5afe/scratch/demo_build';
const require = createRequire(path.join(scratchBuild, 'package.json'));
const esbuild = require('esbuild');

const manifest = JSON.parse(fs.readFileSync(path.join(root, 'stack_manifest.json'), 'utf8'));
const stls = {};
for (const stlPath of Object.keys(manifest.files)) {
  stls[stlPath] = fs.readFileSync(path.join(root, stlPath)).toString('base64');
}

const bundled = await esbuild.build({
  entryPoints: [path.join(__dir, 'demo_app.js')],
  bundle: true,
  minify: true,
  format: 'iife',
  write: false,
  nodePaths: [path.join(scratchBuild, 'node_modules')],
});
const appJs = bundled.outputFiles[0].text;

const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kolbe 电解池 · 参比电极模块组装演示</title>
<style>
:root{font-family:"Microsoft YaHei",Inter,system-ui,sans-serif;color:#223240;background:#eef2f6;font-size:13px}
*{box-sizing:border-box}body{margin:0;height:100vh;min-height:540px;display:flex;flex-direction:column;overflow:hidden}
header{height:56px;flex-shrink:0;background:#fff;border-bottom:1px solid #d5dfe6;display:flex;align-items:center;justify-content:space-between;padding:0 16px}
.brand{display:flex;align-items:center;gap:10px}
.mark{width:32px;height:32px;border-radius:8px;background:#1f5a6e;color:#fff;display:grid;place-items:center;font-weight:700;font-size:16px}
header h1{margin:0;font-size:15px}
header p{margin:2px 0 0;font-size:11px;color:#6c808e}
.badge{font-size:11px;color:#1b6b61;background:#e6f4f1;border:1px solid #b8dfd9;padding:4px 10px;border-radius:999px;font-weight:600;white-space:nowrap}
.main{flex:1;display:flex;min-height:420px}
aside{width:270px;flex-shrink:0;background:#fafcfd;border-right:1px solid #d5dfe6;padding:10px;overflow-y:auto;display:flex;flex-direction:column;gap:8px}
@media (max-width:700px){aside{width:210px;padding:8px}header p{display:none}}
.btn-row{display:flex;gap:6px}
button{min-height:36px;border:1px solid #cdd8e0;background:#fff;color:#223847;border-radius:7px;padding:6px 10px;cursor:pointer;font:inherit;font-size:12px}
button:hover{background:#eef5fa;border-color:#88a8bc}
button.active{background:#d9ecf5;border-color:#4f8ca8;color:#12455d;font-weight:600}
button.primary{background:#1f8f82;border-color:#19776c;color:#fff;font-weight:600}
button.primary:hover{background:#18786d}
.btn-row button{flex:1}
.card{background:#fff;border:1px solid #dce5ec;border-radius:9px;padding:11px 12px}
.card-title{font-weight:700;font-size:13px;margin-bottom:8px;color:#183344}
.kv{display:flex;justify-content:space-between;gap:8px;font-size:12px;margin:4px 0;line-height:1.4}
.kv span{color:#6a7e8c;flex-shrink:0}
.kv b{text-align:right;font-weight:600;color:#243846}
.note{margin-top:8px;padding-top:8px;border-top:1px dashed #dce5ec;font-size:11.5px;color:#3d5563;line-height:1.5}
.sec-title{font-size:11px;font-weight:700;color:#6b7f8c;letter-spacing:.6px;margin-top:2px}
.chips{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.chip{text-align:left;padding:7px 8px;line-height:1.3;min-height:42px}
.chip strong{display:block;font-size:11.5px;font-weight:600}
.chip span{font-size:10px;color:#728592}
.chip.highlight-ref{border-color:#5bb5a9;background:#effaf8}
.chip.active{background:#d9ecf5;border-color:#4f8ca8}
.toggle-row{display:flex;align-items:center;justify-content:space-between;font-size:12px;margin:4px 0}
.stage{flex:1;display:flex;flex-direction:column;min-width:0;position:relative}
#viewport{flex:1;min-height:360px;cursor:grab}
#viewport:active{cursor:grabbing}
.hint{position:absolute;top:12px;left:16px;background:rgba(255,255,255,.86);backdrop-filter:blur(4px);padding:5px 10px;border-radius:6px;font-size:11.5px;color:#4f6472;border:1px solid #dce5ec;pointer-events:none}
.transport{height:60px;flex-shrink:0;background:#fff;border-top:1px solid #d5dfe6;padding:0 18px;display:flex;align-items:center;gap:12px}
.transport input[type=range]{flex:1;accent-color:#1f8f82}
.pct{width:42px;text-align:right;font-weight:700;color:#1f5a6e}
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="mark">K</div>
    <div>
      <h1>Kolbe 电解池 · 参比电极模块组装演示</h1>
      <p>12 mm 参比电极模块（取代框3） · 顶部 上 Ø9 → 下 Ø6 阶梯贯通孔 · 离线 3D 模型</p>
    </div>
  </div>
  <div class="badge" id="stackThickBadge">合拢总厚 65.6 mm</div>
</header>
<div class="main">
  <aside>
    <div class="btn-row">
      <button id="btnShowAll">全部显示</button>
      <button id="btnReset">复位</button>
    </div>
    <button id="btnFocusRef" class="primary">聚焦：参比电极模块 &amp; 阶梯孔</button>
    <button id="btnDownloadStl">下载参比模块 STL（12mm 上9下6）</button>
    <div class="card" id="infoCard"></div>
    <div class="btn-row">
      <button id="btnGhost" class="active">淡化其他</button>
      <button id="btnHide">仅看选中</button>
    </div>
    <div class="card">
      <label class="toggle-row"><span>框体半透明（可透视内部孔道）</span><input type="checkbox" id="transToggle" checked></label>
      <label class="toggle-row"><span>显示参比电极示意件</span><input type="checkbox" id="refElToggle" checked></label>
      <label class="toggle-row"><span>启用剖切（查看 上Ø9→下Ø6 孔）</span><input type="checkbox" id="clipToggle"></label>
      <div id="clipControls" style="display:none;margin-top:8px;padding-top:8px;border-top:1px solid #e6edf2">
        <div class="toggle-row">
          <span>剖切方向</span>
          <select id="clipAxis">
            <option value="z" selected>沿 Z 剖切（看阶梯孔全貌）</option>
            <option value="x">沿 X 剖切（看 1.5mm 前后壁厚）</option>
          </select>
        </div>
        <div class="toggle-row"><span>剖切位置</span><b id="clipVal">39.0 mm</b></div>
        <input type="range" id="clipSlider" min="0" max="68" step="0.5" value="39" style="width:100%;accent-color:#1f8f82">
      </div>
    </div>
    <div class="sec-title">叠层顺序（前 → 后）</div>
    <div class="chips" id="stackChips"></div>
  </aside>
  <div class="stage">
    <div class="hint">左键拖拽旋转 · 滚轮缩放 · 右键平移 · 单击零件选中</div>
    <div id="viewport"></div>
    <div class="transport">
      <button id="btnExplode">展开</button>
      <input type="range" id="explodeSlider" min="0" max="100" value="0">
      <span class="pct" id="explodeVal">0%</span>
      <button id="btnCollapse">合拢</button>
    </div>
  </div>
</div>
<script>window.__KOLBE_DATA__=${JSON.stringify({ manifest, stls })};</script>
<script>${appJs}</script>
</body>
</html>`;

const outMain = path.join(root, 'assembly_demo.html');
const outCopy = path.resolve(root, '..', '..', 'output', 'Kolbe_参比电极模块_组装演示.html');
fs.writeFileSync(outMain, html, 'utf8');
fs.copyFileSync(outMain, outCopy);
console.log('Built HTML:', outMain, (Buffer.byteLength(html) / 1024).toFixed(1), 'KB');
console.log('Copied to:', outCopy);
