"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { unlockCodex } from "@/lib/progress/codex";
import { QUEST_CHAPTERS, advanceQuest, readQuest, writeQuest, type QuestState } from "@/lib/progress/quests";
import { learningToast } from "@/lib/overlay/bus";

const SKIP_KEY = "resileos.coach.skip";

export function QuestChain() {
  const pathname = usePathname();
  const router = useRouter();
  const [quest, setQuest] = useState<QuestState>({ chapter: 0, choice: "", done: [] });
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const skipped = window.sessionStorage.getItem(SKIP_KEY) === "1";
      const next = readQuest();
      setQuest(next);
      setOpen(!skipped && next.done.length < QUEST_CHAPTERS.length);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [pathname]);

  const chapter = QUEST_CHAPTERS[Math.min(quest.chapter, QUEST_CHAPTERS.length - 1)];
  if (!open || !chapter) {
    return (
      <div className="fixed bottom-3 right-3 z-40">
        <Button asChild size="sm" variant="outline" data-coach="learn-app">
          <Link href={`/academy?learn=${encodeURIComponent(pathname)}`}>Learn this app</Link>
        </Button>
      </div>
    );
  }

  return (
    <aside
      className="fixed bottom-3 right-3 z-40 w-[min(22rem,calc(100vw-1.5rem))] rounded-2xl border border-border bg-card p-4 shadow-xl"
      data-testid="quest-chain"
    >
      <div className="text-xs uppercase tracking-wide text-muted-foreground">
        Chapter {quest.chapter + 1} of {QUEST_CHAPTERS.length}
      </div>
      <div className="mt-1 text-sm font-medium">{chapter.title}</div>
      <p className="mt-1 text-sm text-muted-foreground">{chapter.copy}</p>
      {chapter.choices ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {chapter.choices.map((choice) => (
            <Button
              key={choice.id}
              size="sm"
              variant="outline"
              type="button"
              onClick={() => {
                setQuest(writeQuest({ choice: choice.id }));
                router.push(choice.href);
              }}
            >
              {choice.label}
            </Button>
          ))}
        </div>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          size="sm"
          type="button"
          onClick={() => {
            const next = advanceQuest(chapter.id);
            setQuest(next);
            unlockCodex(chapter.id === "talk" ? "skill:talk" : chapter.id === "train" ? "skill:trial" : "place:hub");
            learningToast("Chapter done", chapter.reward);
            window.dispatchEvent(new CustomEvent("resileos:setpiece", { detail: { title: chapter.reward, copy: chapter.title } }));
            const upcoming = QUEST_CHAPTERS[Math.min(next.chapter, QUEST_CHAPTERS.length - 1)];
            if (upcoming) router.push(upcoming.href);
          }}
        >
          Finish chapter
        </Button>
        <Button asChild size="sm" variant="outline">
          <Link href={chapter.href}>Go there</Link>
        </Button>
        <Button
          size="sm"
          variant="ghost"
          type="button"
          onClick={() => {
            window.sessionStorage.setItem(SKIP_KEY, "1");
            setOpen(false);
          }}
        >
          Skip
        </Button>
      </div>
    </aside>
  );
}
