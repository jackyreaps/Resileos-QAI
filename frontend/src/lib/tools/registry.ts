export type AppTool = {
  id: string;
  app: string;
  name: string;
  blurb: string;
  href?: string;
  shortcut?: string;
  api?: string;
  status: "live" | "soon";
};

const extra: AppTool[] = [];

export const APP_TOOLS: AppTool[] = [
  { id: "chat-ask", app: "chat", name: "Ask a question", blurb: "Send a question to Chat.", href: "/chat", shortcut: "A", api: "POST /api/session/v1/chat", status: "live" },
  { id: "chat-web", app: "chat", name: "Search the web", blurb: "If a fact is missing, Chat looks it up and shows the pages.", href: "/chat", api: "POST /api/session/v1/chat", status: "live" },
  { id: "chat-conversations", app: "chat", name: "Open saved chats", blurb: "See conversations saved to your account.", href: "/chat", api: "GET /api/session/v1/conversations", status: "live" },
  { id: "chat-crawl", app: "chat", name: "Check a website", blurb: "Read a public page without saving it.", href: "/chat", api: "POST /api/session/v1/demo/crawl", status: "live" },
  { id: "chat-recall", app: "chat", name: "Search saved facts", blurb: "Find a stored fact.", href: "/chat?recall=1", shortcut: "K", api: "GET /api/session/v1/demo/prefix", status: "live" },
  { id: "chat-export", app: "chat", name: "Export demo memory", blurb: "Download the sample .rslz snapshot.", href: "/chat", api: "GET /api/session/v1/demo/export", status: "live" },
  { id: "chat-proof", app: "chat", name: "Share a receipt", blurb: "Make a proof receipt for the last answer.", href: "/proof", api: "POST /api/proof", status: "live" },
  { id: "studio-panels", app: "studio", name: "Rearrange panels", blurb: "Drag Studio panels into a new order.", href: "/studio", status: "live" },
  { id: "studio-graph", app: "studio", name: "Inspect the sample graph", blurb: "See saved facts as a graph.", href: "/studio", api: "GET /api/session/v1/demo", status: "live" },
  { id: "studio-recipe", app: "studio", name: "See picture recipe", blurb: "Read the current Studio picture recipe.", href: "/studio", api: "GET /api/hub/{hub}/studio/recipe", status: "live" },
  { id: "studio-rig", app: "studio", name: "Swap picture style", blurb: "Hot-swap the visual rig tier for this Soul.", href: "/studio", api: "PUT /api/souls/{id}", status: "live" },
  { id: "studio-costume", app: "studio", name: "Share a costume pack", blurb: "Copy a Styx-safe costume descriptor.", href: "/studio", status: "live" },
  { id: "studio-dream", app: "studio", name: "Review learning notes", blurb: "Open hub dream updates and approve a change.", href: "/chat", api: "GET /api/hub/updates", status: "live" },
  { id: "studio-cinema", app: "studio", name: "Open cinema timeline", blurb: "Queue, mix, and preview a cinema beat.", href: "/studio/cinema", api: "GET /api/session/v1/studio/cinema", status: "live" },
  { id: "cinema-build", app: "cinema", name: "Build the cinema beat", blurb: "Send the current timeline to the cinema queue.", href: "/studio/cinema", status: "live" },
  { id: "compute-status", app: "compute", name: "See shard dispatch", blurb: "Read live nodes, pause state, and settlement.", href: "/compute", api: "GET /api/v1/compute/status", status: "live" },
  { id: "guard-status", app: "guard", name: "Read the residual guard", blurb: "See ABSTAIN and the 15-minute window.", href: "/guard", api: "GET /api/v1/guard/status", status: "live" },
  { id: "tuner-status", app: "tuner", name: "Review dream suggestions", blurb: "A person approves tuner changes.", href: "/tuner", api: "GET /api/v1/tuner/status", status: "live" },
  { id: "docs-home", app: "docs", name: "Open the docs", blurb: "Read plain-language guides and the API.", href: "/docs", status: "live" },
  { id: "commons-feed", app: "commons", name: "Open Commons", blurb: "Share a short look or remix a hub.", href: "/commons", api: "GET /api/social/feed", status: "live" },
  { id: "worlds.enter", app: "worlds", name: "Enter with My Soul", blurb: "Start a Styx-sandboxed session.", href: "/worlds", status: "live" },
  { id: "worlds.fork", app: "worlds", name: "Fork & Remix", blurb: "Clone a public .rslz world.", href: "/worlds", status: "live" },
  { id: "worlds.publish", app: "worlds", name: "Publish Across Styx", blurb: "Scrub and list a world.", href: "/worlds?build=1", status: "live" },
  { id: "worlds.assist", app: "worlds", name: "Assist from a brief", blurb: "Compile locations and quests.", href: "/worlds?build=1", status: "live" },
  { id: "worlds.presence", app: "worlds", name: "Live presence", blurb: "See who is in the world.", href: "/worlds", status: "live" },
  { id: "worlds.csg", app: "worlds", name: "Dig, cut, combine", blurb: "Edit geometry as scene-graph ops.", href: "/worlds", status: "live" },
  { id: "worlds.coop", app: "worlds", name: "Co-op quest", blurb: "Start a party quest in a live world.", href: "/worlds", status: "live" },
  { id: "academy-trials", app: "academy", name: "Open Academy trials", blurb: "See the four practice trials.", href: "/academy", api: "GET /api/chiron/{soul}/trials", status: "live" },
  { id: "academy-forge", app: "academy", name: "Create a practice Soul", blurb: "Forge a starter Soul for Academy.", href: "/academy", api: "POST /api/chiron/forge", status: "live" },
  { id: "crawler-scrolls", app: "crawler", name: "Read archive scrolls", blurb: "Open the archive reader.", href: "/crawler", status: "live" },
  { id: "guild-tracks", app: "guilds", name: "Open guild tracks", blurb: "See mastery tracks and shared kits.", href: "/academy/guilds", api: "GET /api/guilds/{soul}/tracks", status: "live" },
  { id: "guild-commons", app: "guilds", name: "Browse shared kits", blurb: "Read a sector commons.", href: "/academy/guilds", api: "GET /api/sectors/{sector}/commons", status: "live" },
  { id: "agents-list", app: "characters", name: "List characters", blurb: "See Souls and agents.", href: "/characters", api: "GET /api/agents", status: "live" },
  { id: "agents-create", app: "characters", name: "Add a research analyst", blurb: "Create a research Soul.", href: "/characters", api: "POST /api/agents", status: "live" },
  { id: "agents-task", app: "characters", name: "Run a read", blurb: "Let a character take a safe read step.", href: "/characters", api: "POST /api/agents/{id}/tasks", status: "live" },
  { id: "agents-vault", app: "characters", name: "Bind a credential", blurb: "Store a key in the vault.", href: "/characters", api: "POST /api/agents/{id}/credentials", status: "live" },
  { id: "agents-export", app: "characters", name: "Export a Soul file", blurb: "Download a .rslz Soul snapshot.", href: "/characters", api: "POST /api/agents/{id}/export", status: "live" },
  { id: "agents-party", app: "characters", name: "Form a party", blurb: "Route a goal across Souls without sharing their keys.", href: "/characters", api: "POST /api/agents/{id}/party", status: "live" },
  { id: "agents-commitment", app: "characters", name: "See commitment tier", blurb: "Quotas for Souls, parties, and picture style. Truth stays the same.", href: "/characters", api: "GET /api/agents/commitment", status: "live" },
  { id: "souls-talk", app: "souls", name: "Talk to a Soul", blurb: "Open the Soul strip.", href: "/souls", api: "GET /api/souls", status: "live" },
  { id: "souls-create", app: "souls", name: "Create a Soul", blurb: "Make a new Soul from a blueprint.", href: "/characters", api: "POST /api/souls", status: "live" },
  { id: "souls-chronicle", app: "souls", name: "Open the chronicle", blurb: "See birth hash, skills, and costumes.", href: "/souls", api: "GET /api/souls/{id}/chronicle", status: "live" },
  { id: "hubs-browse", app: "hubs", name: "Browse starter hubs", blurb: "Open sample memories.", href: "/hubs", api: "GET /api/session/v1/demo/templates", status: "live" },
  { id: "hubs-fork", app: "hubs", name: "Fork a starter hub", blurb: "Copy a starter memory after sign-in.", href: "/hubs", api: "POST /api/session/v1/demo/templates/{id}/fork", status: "live" },
  { id: "hubs-share", app: "hubs", name: "Set hub sharing", blurb: "Choose how this hub shares a person and a group.", href: "/hubs", api: "PUT /api/social/moniker", status: "live" },
  { id: "proof-verify", app: "proof", name: "Check a receipt", blurb: "Verify a shared proof.", href: "/proof", api: "POST /api/proof", status: "live" },
  { id: "files-list", app: "files", name: "Open my files", blurb: "List private uploads.", href: "/files", api: "GET /api/session/v1/files", status: "live" },
  { id: "play-world", app: "game", name: "Play the small world", blurb: "Move and gather stars.", href: "/game", status: "live" },
  { id: "video-board", app: "video", name: "Step a storyboard", blurb: "Plan a short clip.", href: "/video", status: "live" },
  { id: "learn-app", app: "all", name: "Learn this app", blurb: "Start the Academy guide for this room.", href: "/academy", shortcut: "L", status: "live" },
  { id: "improve-queue", app: "all", name: "Open improvements", blurb: "See the owner improvement queue.", href: "/improve", api: "GET /api/improve/queue", status: "live" },
  { id: "social-share", app: "all", name: "Hub sharing", blurb: "Choose how a person and a group share on Hubs.", href: "/hubs", status: "live" },
];

/** Other packets register a tool-dock action here. */
export function registerTool(tool: AppTool): () => void {
  extra.push(tool);
  return () => {
    const index = extra.findIndex((row) => row.id === tool.id);
    if (index >= 0) extra.splice(index, 1);
  };
}

export function allTools(): AppTool[] {
  return [...APP_TOOLS, ...extra];
}

export function toolsForPath(pathname: string): AppTool[] {
  const path = pathname.replace(/\/$/, "") || "/";
  const app =
    path.startsWith("/chat") ? "chat"
    : path.startsWith("/studio/cinema") ? "cinema"
    : path.startsWith("/studio") ? "studio"
    : path.startsWith("/compute") ? "compute"
    : path.startsWith("/guard") ? "guard"
    : path.startsWith("/tuner") ? "tuner"
    : path.startsWith("/docs") ? "docs"
    : path.startsWith("/commons") ? "commons"
    : path.startsWith("/worlds") ? "worlds"
    : path.startsWith("/academy/guilds") ? "guilds"
    : path.startsWith("/academy") ? "academy"
    : path.startsWith("/crawler") ? "crawler"
    : path.startsWith("/characters") ? "characters"
    : path.startsWith("/souls") ? "souls"
    : path.startsWith("/hubs") ? "hubs"
    : path.startsWith("/proof") ? "proof"
    : path.startsWith("/files") ? "files"
    : path.startsWith("/game") ? "game"
    : path.startsWith("/video") ? "video"
    : "all";
  return allTools().filter((tool) => tool.app === app || tool.app === "all");
}
