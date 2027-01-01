export type QuestChoice = { id: string; label: string; href: string };

export type QuestChapter = {
  id: string;
  title: string;
  copy: string;
  href: string;
  reward: string;
  choices?: QuestChoice[];
};

export const QUEST_CHAPTERS: QuestChapter[] = [
  {
    id: "arrive",
    title: "Arrive in the hub",
    copy: "Fly to a live room. Each place shows what that app is doing right now.",
    href: "/?focus=app:chat",
    reward: "Hub stamp",
    choices: [
      { id: "talk", label: "I want to talk", href: "/souls" },
      { id: "ask", label: "I want to ask", href: "/chat" },
      { id: "make", label: "I want to make", href: "/studio" },
    ],
  },
  {
    id: "talk",
    title: "Talk with a Soul",
    copy: "Open a Soul. Speech or typing both work. The conversation stays with that character.",
    href: "/souls",
    reward: "Talk skill",
  },
  {
    id: "ask",
    title: "Ask and save",
    copy: "Ask Chat a question. If the fact is missing, Chat searches the web and shows the pages.",
    href: "/chat",
    reward: "Chat stamp",
  },
  {
    id: "train",
    title: "Train in the Academy",
    copy: "Start a trial. Progress saves so you can leave and come back.",
    href: "/academy",
    reward: "Trial stamp",
  },
  {
    id: "make",
    title: "Make in Studio",
    copy: "Swap a picture style, then keep a layer you like.",
    href: "/studio",
    reward: "Studio stamp",
  },
  {
    id: "share",
    title: "Share in Commons",
    copy: "Post a short look or remix one. Your name and the group share stay separate choices.",
    href: "/commons",
    reward: "Commons stamp",
  },
  {
    id: "check",
    title: "Check a receipt",
    copy: "When you need to trust an answer, open Proof. That check supports the work.",
    href: "/proof",
    reward: "Receipt stamp",
  },
];

const KEY = "resileos.quest";

export type QuestState = {
  chapter: number;
  choice: string;
  done: string[];
};

const EMPTY: QuestState = { chapter: 0, choice: "", done: [] };

export function readQuest(): QuestState {
  if (typeof window === "undefined") return EMPTY;
  try {
    return { ...EMPTY, ...(JSON.parse(window.localStorage.getItem(KEY) || "{}") as Partial<QuestState>) };
  } catch {
    return EMPTY;
  }
}

export function writeQuest(patch: Partial<QuestState>): QuestState {
  const next = { ...readQuest(), ...patch };
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    /* private mode */
  }
  return next;
}

export function advanceQuest(chapterId: string): QuestState {
  const current = readQuest();
  const done = current.done.includes(chapterId) ? current.done : [...current.done, chapterId];
  const index = Math.max(current.chapter, QUEST_CHAPTERS.findIndex((row) => row.id === chapterId) + 1);
  return writeQuest({ done, chapter: Math.min(index, QUEST_CHAPTERS.length - 1) });
}
