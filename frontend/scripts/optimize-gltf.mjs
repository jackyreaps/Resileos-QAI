#!/usr/bin/env node
/** Draco/meshopt + texture resize for hub glTF assets. Safe to run with an empty folder. */
import { mkdirSync, readdirSync, existsSync } from "node:fs";
import { join } from "node:path";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { draco, meshopt, textureCompress } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptDecoder } from "meshoptimizer";

const root = join(process.cwd(), "public", "models");
const out = join(root, "optimized");
mkdirSync(out, { recursive: true });

if (!existsSync(root)) {
  console.log("No public/models folder yet.");
  process.exit(0);
}

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  "meshopt.encoder": MeshoptEncoder,
  "meshopt.decoder": MeshoptDecoder,
});

const files = readdirSync(root).filter((name) => name.endsWith(".glb") || name.endsWith(".gltf"));
if (!files.length) {
  console.log("No glTF files to optimize.");
  process.exit(0);
}

for (const file of files) {
  const document = await io.read(join(root, file));
  await document.transform(
    textureCompress({ targetFormat: "webp", resize: [1024, 1024] }),
    meshopt({ encoder: MeshoptEncoder }),
    draco(),
  );
  await io.write(join(out, file.replace(/\.gltf$/, ".glb")), document);
  console.log("optimized", file);
}
