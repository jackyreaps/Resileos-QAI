const KEY = "resileos.ui.state";

export type UiState = {
  recents: string[];
  favorites: string[];
  lastPath: string;
  tipsDismissed: boolean;
};

const EMPTY: UiState = { recents: [], favorites: [], lastPath: "/", tipsDismissed: false };

export function readUiState(): UiState {
  if (typeof window === "undefined") return EMPTY;
  try {
    return { ...EMPTY, ...(JSON.parse(window.localStorage.getItem(KEY) || "{}") as Partial<UiState>) };
  } catch {
    return EMPTY;
  }
}

export function writeUiState(patch: Partial<UiState>): UiState {
  const next = { ...readUiState(), ...patch };
  if (typeof window !== "undefined") {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  }
  return next;
}

function canonicalPath(path: string): string {
  if (path === "/cinema" || path === "/cinema/") return "/studio/cinema";
  return path;
}

export function rememberVisit(path: string): UiState {
  const current = readUiState();
  const nextPath = canonicalPath(path);
  const recents = [nextPath, ...current.recents.map(canonicalPath).filter((item) => item !== nextPath)].slice(0, 8);
  return writeUiState({ recents, lastPath: nextPath });
}

export function toggleFavorite(path: string): UiState {
  const current = readUiState();
  const favorites = current.favorites.includes(path)
    ? current.favorites.filter((item) => item !== path)
    : [path, ...current.favorites].slice(0, 12);
  return writeUiState({ favorites });
}
