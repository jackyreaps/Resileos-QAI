export type CommandItem = {
  id: string;
  group: string;
  name: string;
  blurb?: string;
  href?: string;
  keywords?: string;
  run?: () => void;
};

const extra: CommandItem[] = [];

export function registerCommand(item: CommandItem): () => void {
  extra.push(item);
  return () => {
    const index = extra.findIndex((row) => row.id === item.id);
    if (index >= 0) extra.splice(index, 1);
  };
}

export function extraCommands(): CommandItem[] {
  return [...extra];
}
