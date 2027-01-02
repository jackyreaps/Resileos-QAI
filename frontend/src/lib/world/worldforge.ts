/** Extension points for WorldForgeSocial (#82). Display layer does not edit or persist worlds. */

export type WorldLayer = {
  id: string;
  label: string;
  kind: "terrain" | "prop" | "portal" | "note";
  x: number;
  z: number;
};

const layers: WorldLayer[] = [];

export function registerWorldLayer(layer: WorldLayer): () => void {
  layers.push(layer);
  return () => {
    const index = layers.findIndex((row) => row.id === layer.id);
    if (index >= 0) layers.splice(index, 1);
  };
}

export function listWorldLayers(): WorldLayer[] {
  return [...layers];
}

export function worldForgeReady(): boolean {
  return layers.length > 0;
}
