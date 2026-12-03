import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';

const root = path.dirname(fileURLToPath(import.meta.url));
const dependencies = process.argv[2] || root;
const require = createRequire(path.join(path.resolve(dependencies), 'package.json'));
const {chromium} = require('playwright');
const generated = path.join(root, 'generated');
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || undefined,
  args: ['--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader'],
});
try {
  const page = await browser.newPage({acceptDownloads: true, viewport: {width: 1500, height: 1060}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const requests = [];
  page.on('request', request => requests.push(request.url()));

  await page.setContent(fs.readFileSync(path.join(generated, 'Kolbe100_preview.html'), 'utf8'));
  const canvas = page.locator('canvas');
  await canvas.waitFor();
  const meshCount = await page.locator('#geometry').evaluate(el => JSON.parse(el.textContent).length);
  const verification = JSON.parse(fs.readFileSync(path.join(generated, 'validation.json')));
  assert.equal(meshCount, verification.solid_count);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await canvas.screenshot({path: path.join(generated, 'Assembly.png')});

  await page.locator('#hardware').uncheck();
  await page.locator('#explode').fill('1');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await canvas.screenshot({path: path.join(generated, 'Exploded.png')});

  await page.locator('#reset').click();
  assert.equal(await page.locator('#explode').inputValue(), '0');
  assert.equal(await page.locator('#hardware').isChecked(), true);
  const received = page.waitForEvent('download');
  await page.locator('#download').click();
  const download = await received;
  assert.equal(download.suggestedFilename(), 'Kolbe100.stl');
  assert(fs.readFileSync(await download.path()).equals(fs.readFileSync(path.join(generated, 'Kolbe100.stl'))));
  assert.deepEqual(errors, []);
  assert.deepEqual(requests.filter(url => /^https?:/.test(url)), []);
  console.log('WebGL preview, 61 component meshes, explode/reset, and byte-for-byte STL download passed.');
} finally {
  await browser.close();
}
