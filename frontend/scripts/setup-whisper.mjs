#!/usr/bin/env node
/** Place Whisper WASM and the English base model at same-origin paths.
 * Usage: node scripts/setup-whisper.mjs
 * Looks for WHISPER_WASM and WHISPER_MODEL env paths, or copies from ./vendor/whisper if present.
 */
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const wasmSrc = process.env.WHISPER_WASM || path.join(root, "vendor/whisper/stream.wasm");
const modelSrc = process.env.WHISPER_MODEL || path.join(root, "vendor/whisper/base.en.q5_1.bin");
const wasmDest = path.join(root, "public/wasm/stream.wasm");
const modelDest = path.join(root, "public/models/base.en.q5_1.bin");

function copyIfPresent(src, dest) {
  if (!fs.existsSync(src)) {
    console.log(`missing ${src}`);
    return false;
  }
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.copyFileSync(src, dest);
  console.log(`wrote ${dest}`);
  return true;
}

const wasmOk = copyIfPresent(wasmSrc, wasmDest);
const modelOk = copyIfPresent(modelSrc, modelDest);
if (!wasmOk || !modelOk) {
  console.log("Whisper files are optional. Soul talk falls back to browser speech until they are hosted.");
  process.exit(0);
}
