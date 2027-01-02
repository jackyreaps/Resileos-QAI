import { create } from "zustand";

export type ScaleLevel = 0 | 1 | 2 | 3 | 4 | 5;

export const LEVEL_LABELS: Record<ScaleLevel, string> = {
  0: "All projects",
  1: "Project",
  2: "Souls",
  3: "Talk",
  4: "Tool",
  5: "Play",
};

type SpatialState = {
  level: ScaleLevel;
  projectId: string;
  soulId: string;
  tool: string;
  siblingIndex: number;
  setLevel: (level: number) => void;
  zoomIn: () => void;
  zoomOut: (steps?: number) => void;
  setProject: (projectId: string) => void;
  setSoul: (soulId: string) => void;
  setTool: (tool: string) => void;
  setSibling: (index: number) => void;
};

function clampLevel(value: number): ScaleLevel {
  return Math.max(0, Math.min(5, Math.round(value))) as ScaleLevel;
}

export const useSpatial = create<SpatialState>((set, get) => ({
  level: 0,
  projectId: "souls",
  soulId: "",
  tool: "studio",
  siblingIndex: 0,
  setLevel: (level) => set({ level: clampLevel(level) }),
  zoomIn: () => set({ level: clampLevel(get().level + 1) }),
  zoomOut: (steps = 1) => set({ level: clampLevel(get().level - steps) }),
  setProject: (projectId) => set({ projectId }),
  setSoul: (soulId) => set({ soulId }),
  setTool: (tool) => set({ tool }),
  setSibling: (siblingIndex) => set({ siblingIndex }),
}));

export function clampScale(value: number): ScaleLevel {
  return clampLevel(value);
}
