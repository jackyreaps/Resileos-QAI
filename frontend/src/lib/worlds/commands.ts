/** Cmd-K commands for Worlds. PR #79 can import this list into its palette. */

export type WorldsCommand = {
  id: string;
  label: string;
  href: string;
  hint: string;
};

export const WORLDS_COMMANDS: WorldsCommand[] = [
  { id: "worlds.lobby", label: "Open World Forge", href: "/worlds", hint: "Browse public worlds" },
  { id: "worlds.build", label: "Build a world", href: "/worlds?build=1", hint: "Open the world builder" },
  { id: "worlds.mine", label: "My world remixes", href: "/worlds?mine=1", hint: "Worlds you forked or published" },
  { id: "worlds.mystery", label: "Mystery worlds", href: "/worlds?genre=mystery_investigation", hint: "Filter the lobby" },
];
