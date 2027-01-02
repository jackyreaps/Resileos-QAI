import type { ScaleLevel } from "./store";

export type SpatialPlace = {
  level: ScaleLevel;
  projectId: string;
  soulId: string;
  tool: string;
  href: string;
};

export const PROJECTS = [
  { id: "souls", name: "Souls", blurb: "Talk with a character", href: "/souls" },
  { id: "chat", name: "Chat", blurb: "Ask and save facts", href: "/chat" },
  { id: "studio", name: "Studio", blurb: "Pictures and panels", href: "/studio" },
  { id: "cinema", name: "Cinema", blurb: "Timeline, mix, and preview", href: "/studio/cinema" },
  { id: "compute", name: "Compute", blurb: "Shard dispatch and settlement", href: "/compute" },
  { id: "guard", name: "Guard", blurb: "Residual guard window", href: "/guard" },
  { id: "tuner", name: "Tuner", blurb: "Dream-cycle suggestions", href: "/tuner" },
  { id: "docs", name: "Docs", blurb: "Guides and the API", href: "/docs" },
  { id: "commons", name: "Commons", blurb: "Share and remix a hub", href: "/commons" },
  { id: "worlds", name: "World Forge", blurb: "Public worlds and remixes", href: "/worlds" },
  { id: "academy", name: "Academy", blurb: "Trials and guilds", href: "/academy" },
  { id: "hubs", name: "Hubs", blurb: "Starter memories", href: "/hubs" },
  { id: "video", name: "Video", blurb: "Plan a short clip", href: "/video" },
  { id: "game", name: "Play", blurb: "A small world you can walk", href: "/game" },
  { id: "characters", name: "Characters", blurb: "Agents and approvals", href: "/characters" },
  { id: "crawler", name: "Archive", blurb: "Read archive scrolls", href: "/crawler" },
  { id: "files", name: "Files", blurb: "Your private uploads", href: "/files" },
  { id: "proof", name: "Receipts", blurb: "Check a shared proof", href: "/proof" },
  { id: "pricing", name: "Pricing", blurb: "Plans and credit pack", href: "/pricing" },
] as const;

export const SOUL_TOOLS = [
  { id: "talk", name: "Talk", href: (id: string) => `/souls/${id}` },
  { id: "text", name: "Type", href: (id: string) => `/souls/${id}/text` },
  { id: "history", name: "History", href: (id: string) => `/souls/${id}/history` },
  { id: "chronicle", name: "Chronicle", href: (id: string) => `/souls/${id}/chronicle` },
  { id: "studio", name: "Studio", href: (id: string) => `/souls/${id}/studio` },
  { id: "video", name: "Video", href: (id: string) => `/souls/${id}/video` },
  { id: "world", name: "World", href: (id: string) => `/souls/${id}/world` },
  { id: "game", name: "Play", href: (id: string) => `/souls/${id}/game` },
] as const;

export function placeFromPath(pathname: string): SpatialPlace {
  const path = pathname.split("?")[0] || "/";
  const parts = path.split("/").filter(Boolean);

  if (parts[0] === "souls" && parts[1]) {
    const soulId = decodeURIComponent(parts[1]);
    const tool = parts[2] || "talk";
    const level: ScaleLevel = tool === "talk" ? 3 : tool === "game" ? 5 : 4;
    return { level, projectId: "souls", soulId, tool, href: path };
  }
  if (parts[0] === "souls") {
    return { level: 2, projectId: "souls", soulId: "", tool: "talk", href: "/souls" };
  }
  if (parts[0] === "projects" && parts[1]) {
    return { level: 1, projectId: parts[1], soulId: "", tool: "", href: path };
  }
  if (parts[0] === "projects") {
    return { level: 1, projectId: "souls", soulId: "", tool: "", href: "/projects" };
  }
  if (parts[0] === "game") {
    return { level: 5, projectId: "game", soulId: "", tool: "game", href: "/game" };
  }
  if (parts[0] === "video") {
    return { level: 4, projectId: "video", soulId: "", tool: "video", href: "/video" };
  }
  if (parts[0] === "studio" && parts[1] === "cinema") {
    return { level: 4, projectId: "cinema", soulId: "", tool: "cinema", href: "/studio/cinema" };
  }
  if (parts[0] === "studio") {
    return { level: 4, projectId: "studio", soulId: "", tool: "studio", href: "/studio" };
  }
  if (parts[0] === "chat") {
    return { level: 3, projectId: "chat", soulId: "", tool: "talk", href: "/chat" };
  }
  if (!parts.length) {
    return { level: 0, projectId: "souls", soulId: "", tool: "", href: "/" };
  }
  const project = PROJECTS.find((item) => item.href === `/${parts[0]}`);
  return {
    level: 1,
    projectId: project?.id || parts[0],
    soulId: "",
    tool: "",
    href: path,
  };
}

export function hrefForLevel(level: ScaleLevel, place: SpatialPlace): string {
  if (level <= 0) return "/";
  if (level === 1) return "/projects";
  if (level === 2) return "/souls";
  const soulId = place.soulId;
  if (level === 3) return soulId ? `/souls/${soulId}` : "/souls";
  if (level === 4) {
    if (soulId) return `/souls/${soulId}/${place.tool && place.tool !== "talk" && place.tool !== "game" ? place.tool : "studio"}`;
    if (place.projectId === "video") return "/video";
    if (place.projectId === "cinema") return "/studio/cinema";
    return "/studio";
  }
  return soulId ? `/souls/${soulId}/game` : "/game";
}

export function siblingHrefs(place: SpatialPlace, soulIds: string[]): string[] {
  if (place.level <= 0) return PROJECTS.map((item) => item.href);
  if (place.level === 1) return PROJECTS.map((item) => item.href);
  if (place.level === 2) return soulIds.map((id) => `/souls/${id}`);
  if (place.level === 3 && place.soulId) {
    return soulIds.map((id) => `/souls/${id}`);
  }
  if (place.soulId) {
    return SOUL_TOOLS.filter((tool) => tool.id !== "talk").map((tool) => tool.href(place.soulId));
  }
  return ["/studio", "/video", "/game"];
}
