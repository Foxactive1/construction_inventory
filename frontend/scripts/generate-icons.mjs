// Generates the PWA icons (PNG) at build time so no binary assets live
// in Git. Pure Node: minimal PNG encoder (zlib is built in) + a tiny
// per-pixel rasterizer mirroring the app's hard-hat mark.
import { deflateSync } from "node:zlib";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const outDir = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "icons");
mkdirSync(outDir, { recursive: true });

const BG = [11, 16, 22];
const PANEL = [18, 34, 43];
const TEAL = [45, 212, 191];
const ORANGE = [245, 158, 11];
const ORANGE_DARK = [217, 119, 6];

function inRoundedRect(x, y, x0, y0, x1, y1, r) {
  if (x < x0 || x > x1 || y < y0 || y > y1) return false;
  const cx = Math.min(Math.max(x, x0 + r), x1 - r);
  const cy = Math.min(Math.max(y, y0 + r), y1 - r);
  return (x - cx) ** 2 + (y - cy) ** 2 <= r * r || (x >= x0 + r && x <= x1 - r) || (y >= y0 + r && y <= y1 - r);
}

function pixel(u, v, maskable) {
  // u,v in 0..512 design space
  const m = maskable ? 90 : 48;
  if (!inRoundedRect(u, v, m, m, 512 - m, 512 - m, 72)) return BG;
  const inner = inRoundedRect(u, v, m + 10, m + 10, 512 - m - 10, 512 - m - 10, 62);
  if (!inner) return TEAL;
  const cx = 256;
  // stacked boxes (teal outlines)
  for (const dx of [-62, 62]) {
    const x0 = cx + dx - 52, x1 = cx + dx + 52, y0 = 367, y1 = 419;
    const outer = inRoundedRect(u, v, x0, y0, x1, y1, 8);
    const hole = inRoundedRect(u, v, x0 + 9, y0 + 9, x1 - 9, y1 - 9, 5);
    if (outer && !hole) return TEAL;
  }
  // brim
  if (inRoundedRect(u, v, cx - 195, 281, cx + 195, 325, 22)) return ORANGE_DARK;
  // ridge
  if (inRoundedRect(u, v, cx - 30, 106, cx + 30, 200, 14)) return ORANGE_DARK;
  // dome (upper half ellipse)
  const dx = (u - cx) / 145;
  const dy = (v - 295) / 155;
  if (v <= 295 && dx * dx + dy * dy <= 1) {
    // grooves
    for (const gx of [-78, 78]) {
      const t = (v - 178) / 111;
      const lineX = cx + gx + gx * 0.18 * Math.max(0, Math.min(1, t));
      if (v >= 178 && Math.abs(u - lineX) <= 6.5) return ORANGE_DARK;
    }
    return ORANGE;
  }
  return PANEL;
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([len, body, crc]);
}
function encodePng(size, maskable) {
  const raw = Buffer.alloc(size * (1 + size * 3));
  let o = 0;
  for (let y = 0; y < size; y++) {
    raw[o++] = 0; // filter: none
    for (let x = 0; x < size; x++) {
      const [r, g, b] = pixel(((x + 0.5) / size) * 512, ((y + 0.5) / size) * 512, maskable);
      raw[o++] = r; raw[o++] = g; raw[o++] = b;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // color type RGB
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

for (const [name, size, maskable] of [
  ["icon-192.png", 192, false],
  ["icon-512.png", 512, false],
  ["maskable-512.png", 512, true],
  ["apple-touch-icon.png", 180, false],
]) {
  writeFileSync(join(outDir, name), encodePng(size, maskable));
}
console.log("PWA icons generated in public/icons/");
