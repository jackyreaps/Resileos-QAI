import type { CommonsPost, Moniker } from "@/lib/social";

export type ShareIndividual = "anonymous" | "alias" | "full";
export type ShareGroup = "private" | "contribute" | "open";

export type PresenceMarker = {
  id: string;
  label: string;
  kind: "soul" | "user" | "party" | "commons";
  share: ShareIndividual;
  group: ShareGroup;
  status: string;
  x: number;
  z: number;
  followable: boolean;
};

export function publicLabel(moniker: Pick<Moniker, "share_individual" | "display_alias" | "soul_ref" | "moniker_id"> | null, fallback: string): string {
  if (!moniker) return fallback;
  if (moniker.share_individual === "anonymous") return "Someone here";
  if (moniker.share_individual === "full") return moniker.display_alias || moniker.soul_ref || fallback;
  return moniker.display_alias || fallback;
}

export function canShowPresence(group: ShareGroup | undefined): boolean {
  return group !== "private";
}

export function derivePresence(input: {
  posts?: CommonsPost[];
  souls?: Array<{ soul_id: string; name: string }>;
  party?: string[];
  moniker?: Moniker | null;
  signedIn?: boolean;
}): PresenceMarker[] {
  const group = input.moniker?.share_group || "contribute";
  const share = input.moniker?.share_individual || "alias";
  const markers: PresenceMarker[] = [];
  if (input.signedIn && canShowPresence(group)) {
    markers.push({
      id: "self",
      label: publicLabel(input.moniker || null, "You"),
      kind: "user",
      share,
      group,
      status: "in the hub",
      x: 0.8,
      z: 1.4,
      followable: false,
    });
  }
  (input.souls || []).slice(0, 6).forEach((soul, index) => {
    const angle = (index / 6) * Math.PI * 2;
    markers.push({
      id: `soul:${soul.soul_id}`,
      label: soul.name,
      kind: "soul",
      share: "alias",
      group: "contribute",
      status: "working",
      x: Math.cos(angle) * 3.2,
      z: Math.sin(angle) * 3.2,
      followable: true,
    });
  });
  (input.party || []).forEach((member, index) => {
    markers.push({
      id: `party:${member}`,
      label: member,
      kind: "party",
      share: "alias",
      group: "open",
      status: "party",
      x: -1.4 + index * 0.7,
      z: 2.2,
      followable: true,
    });
  });
  if (canShowPresence(group)) {
    (input.posts || []).slice(0, 8).forEach((post, index) => {
      const who =
        typeof post.moniker === "string"
          ? post.moniker
          : post.moniker?.alias || (share === "anonymous" ? "Someone here" : "Creator");
      markers.push({
        id: `commons:${post.post_id || index}`,
        label: who,
        kind: "commons",
        share,
        group,
        status: post.caption || post.asset_type || "shared a look",
        x: 4.5 + (index % 3) * 0.8,
        z: -3.2 - Math.floor(index / 3) * 0.8,
        followable: true,
      });
    });
  }
  return markers;
}

export function readParty(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const saved = JSON.parse(window.localStorage.getItem("resileos.party") || "[]") as string[];
    return Array.isArray(saved) ? saved.filter(Boolean) : [];
  } catch {
    return [];
  }
}

export function writeParty(members: string[]): void {
  try {
    window.localStorage.setItem("resileos.party", JSON.stringify(members));
  } catch {
    /* private mode */
  }
}
