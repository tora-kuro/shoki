#!/usr/bin/env node
// Pixel-level diff between two PNGs.
// Usage: node pixelmatch-diff.js <a.png> <b.png> <out-diff.png>
// Stdout: single-line JSON { diffPixels, totalPixels, diffPercent }

const fs = require('fs');
const path = require('path');
const { PNG } = require('pngjs');
const pixelmatch = require('pixelmatch');

const [, , aPath, bPath, outPath] = process.argv;

if (!aPath || !bPath || !outPath) {
  console.error('Usage: pixelmatch-diff.js <a.png> <b.png> <out-diff.png>');
  process.exit(2);
}

for (const p of [aPath, bPath]) {
  if (!fs.existsSync(p)) {
    console.error(`File not found: ${p}`);
    process.exit(2);
  }
}

const imgA = PNG.sync.read(fs.readFileSync(aPath));
const imgB = PNG.sync.read(fs.readFileSync(bPath));

if (imgA.width !== imgB.width || imgA.height !== imgB.height) {
  console.error(
    `Dimension mismatch: a=${imgA.width}x${imgA.height} b=${imgB.width}x${imgB.height}. Resize the app screenshot to match the Figma screenshot before diffing.`
  );
  process.exit(2);
}

const { width, height } = imgA;
const diff = new PNG({ width, height });

const numDiff = pixelmatch(imgA.data, imgB.data, diff.data, width, height, {
  threshold: 0.1,
});

fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, PNG.sync.write(diff));

const total = width * height;
process.stdout.write(
  JSON.stringify({
    diffPixels: numDiff,
    totalPixels: total,
    diffPercent: ((numDiff / total) * 100).toFixed(2),
  }) + '\n'
);
