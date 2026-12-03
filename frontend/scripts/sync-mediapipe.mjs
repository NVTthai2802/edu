import fs from "node:fs";
import path from "node:path";

const sourceDir = path.resolve(process.cwd(), "node_modules/@mediapipe/hands");
const targetDir = path.resolve(process.cwd(), "public/mediapipe/hands");

if (!fs.existsSync(sourceDir)) {
  console.warn("[sync-mediapipe] @mediapipe/hands not installed yet, skipping.");
  process.exit(0);
}

fs.mkdirSync(targetDir, { recursive: true });

const allowedExt = new Set([".js", ".wasm", ".tflite", ".data", ".binarypb"]);
let copied = 0;

for (const entry of fs.readdirSync(sourceDir)) {
  const ext = path.extname(entry);
  if (!allowedExt.has(ext)) continue;
  const src = path.join(sourceDir, entry);
  const dst = path.join(targetDir, entry);
  fs.copyFileSync(src, dst);
  copied += 1;
}

console.log(`[sync-mediapipe] Copied ${copied} self-hosted MediaPipe runtime files to public/mediapipe/hands/`);
