export type Capability = {
  id: string;
  title: string;
  blurb: string;
  href: string;
  group: string;
  status: "live" | "preview" | "soon";
};

export const CAPABILITY_GROUPS = [
  "Talk and remember",
  "Learn and grow",
  "Make worlds and pictures",
  "Act with care",
  "Keep and share",
] as const;

export const CAPABILITIES: Capability[] = [
  {
    id: "souls",
    title: "Talk with a Soul",
    blurb: "Open a character, speak or type, and keep the conversation. Each Soul has its own voice and memory.",
    href: "/souls",
    group: "Talk and remember",
    status: "live",
  },
  {
    id: "chat",
    title: "Ask and save facts",
    blurb: "Chat answers from stored facts. If a fact is missing, it searches the web and shows the pages. You choose what to save.",
    href: "/chat",
    group: "Talk and remember",
    status: "live",
  },
  {
    id: "hubs",
    title: "Browse starter memories",
    blurb: "Open the sample world and starter hubs. Fork one into your own space after you sign in.",
    href: "/hubs",
    group: "Talk and remember",
    status: "live",
  },
  {
    id: "files",
    title: "Keep your files",
    blurb: "Upload pictures, clips, PDFs, and notes. Reuse them in Chat or Studio. They stay private to your account.",
    href: "/files",
    group: "Talk and remember",
    status: "live",
  },
  {
    id: "academy",
    title: "Train in the Academy",
    blurb: "Four practice trials teach memory, pictures, archive reading, and safe actions. Practice stays sandboxed.",
    href: "/academy",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "guilds",
    title: "Join a guild track",
    blurb: "After the Academy, Souls can take mastery trials in coding, sites, cinema, and math proofs, then share kits.",
    href: "/academy/guilds",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "dream",
    title: "Review overnight learning",
    blurb: "A dream pass can suggest style, voice, and picture changes. You approve them before they stick.",
    href: "/chat",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "commons",
    title: "Share guild kits",
    blurb: "Guild tracks can publish shared kits to a sector commons after a signing key is set.",
    href: "/academy/guilds",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "social",
    title: "Share and remix in Commons",
    blurb: "Post a short look, remix someone else’s change, and see where a hub is agreeing. You still choose how your name and the group share.",
    href: "/commons",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "codex",
    title: "Fill the Codex",
    blurb: "Skills, costumes, worlds, receipts, and rooms unlock as you use them.",
    href: "/codex",
    group: "Learn and grow",
    status: "live",
  },
  {
    id: "studio",
    title: "Build in Studio",
    blurb: "Rearrange panels, swap picture styles, share costume packs, and keep layers you want to keep.",
    href: "/studio",
    group: "Make worlds and pictures",
    status: "live",
  },
  {
    id: "world",
    title: "Walk a world",
    blurb: "Look around a sample world of places. The picture is painted here. A native 3D bake is a later export.",
    href: "/souls",
    group: "Make worlds and pictures",
    status: "preview",
  },
  {
    id: "play",
    title: "Play a small world",
    blurb: "Move, jump, and gather stars in the browser. A native Clay build is coming later.",
    href: "/game",
    group: "Make worlds and pictures",
    status: "preview",
  },
  {
    id: "video",
    title: "Plan a short clip",
    blurb: "Step through a storyboard. Full clip generation is not running in this preview.",
    href: "/video",
    group: "Make worlds and pictures",
    status: "preview",
  },
  {
    id: "spatial",
    title: "Zoom through the space",
    blurb: "Move from all projects, to a room, to a Soul, to a tool, to play. Pinch, swipe, or use the zoom bar.",
    href: "/projects",
    group: "Make worlds and pictures",
    status: "live",
  },
  {
    id: "research",
    title: "Look things up",
    blurb: "A research Soul can read allowed sites. Outside reads stay marked as unchecked until you save them.",
    href: "/characters",
    group: "Act with care",
    status: "live",
  },
  {
    id: "agents",
    title: "Let an agent take a step",
    blurb: "Characters keep a signed charter. Everyday reads can run. Risky writes wait for your approval.",
    href: "/characters",
    group: "Act with care",
    status: "live",
  },
  {
    id: "vault",
    title: "Store a credential safely",
    blurb: "API keys stay in a vault. The portable Soul file never carries the secret.",
    href: "/characters",
    group: "Act with care",
    status: "live",
  },
  {
    id: "crawler",
    title: "Read archive scrolls",
    blurb: "Practice telling rooted notes from folk retellings. Chat can also check a website without saving it.",
    href: "/crawler",
    group: "Act with care",
    status: "live",
  },
  {
    id: "proof",
    title: "Check a shared receipt",
    blurb: "When you need to trust an answer, open the receipt and verify the signature. Proof supports the work. It is not the whole product.",
    href: "/proof",
    group: "Keep and share",
    status: "live",
  },
  {
    id: "rslz",
    title: "Download a memory file",
    blurb: "A signed-in account can export a .rslz snapshot of a Soul or hub.",
    href: "/account",
    group: "Keep and share",
    status: "live",
  },
  {
    id: "improve",
    title: "Report a problem",
    blurb: "Send a problem from any page. The owner can review the improvement queue.",
    href: "/improve",
    group: "Keep and share",
    status: "live",
  },
  {
    id: "pricing",
    title: "Pick a plan",
    blurb: "Start free. Plus is hosted memory. Pro API adds a programmatic key. A $5 pack adds extra steps.",
    href: "/pricing",
    group: "Keep and share",
    status: "live",
  },
];

export function capabilitiesByGroup() {
  return CAPABILITY_GROUPS.map((group) => ({
    group,
    items: CAPABILITIES.filter((item) => item.group === group),
  }));
}
