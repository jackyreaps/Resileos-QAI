"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { readAcademySession, rememberAcademySession, type TrialsPayload } from "@/lib/chiron";
import { stateChange } from "@/lib/overlay/bus";

const INTRO_KEY = "resileos.intro.done";
const SKIP_KEY = "resileos.coach.skip";

const ROOM_STEPS: Record<string, { target: string; copy: string }> = {
  "/": { target: "[data-coach='learn-app']", copy: "Start here. The living map shows every room as a live window." },
  "/chat": { target: "[data-coach='chat-ask']", copy: "Ask a question. If it is not saved, Chat searches the web." },
  "/studio": { target: "[data-coach='studio-rig']", copy: "Swap the picture style, then keep a layer you like." },
  "/academy": { target: "[data-coach='academy-trials']", copy: "Open a trial. Progress stays saved so you can come back." },
  "/characters": { target: "[data-coach='agents-task']", copy: "Run a safe read. Risky writes wait for your OK." },
  "/souls": { target: "[data-coach='souls-talk']", copy: "Pick a Soul and talk or type." },
};

export function AcademyCoach() {
  const pathname = usePathname();
  const params = useSearchParams();
  const router = useRouter();
  const [intro, setIntro] = useState(false);
  const [payload, setPayload] = useState<TrialsPayload | null>(null);
  const [skipped, setSkipped] = useState(false);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setIntro(window.localStorage.getItem(INTRO_KEY) !== "1" && pathname === "/");
      setSkipped(window.sessionStorage.getItem(SKIP_KEY) === "1");
    });
    return () => window.cancelAnimationFrame(frame);
  }, [pathname]);

  useEffect(() => {
    const session = readAcademySession();
    const soulId = session.soulId;
    if (!soulId) return;
    api<TrialsPayload>(`/api/chiron/${encodeURIComponent(soulId)}/trials`)
      .then(setPayload)
      .catch(() => setPayload(null));
  }, [pathname, params]);

  const learn = params.get("learn") || params.get("trial");
  const active = payload?.active || payload?.trials.find((row) => row.progress.status === "IN_PROGRESS") || null;
  const showGuide = Boolean(learn || active) && !skipped;
  const room = ROOM_STEPS[pathname.replace(/\/$/, "") || "/"];

  const hint = useMemo(() => {
    if (intro) return "Welcome. We will walk one short path, then open the Academy.";
    if (active) return `${active.trial.title}: ${active.trial.subtitle}`;
    if (learn && room) return room.copy;
    if (learn) return "This room has a practice path. Start it from Academy when you are ready.";
    return "";
  }, [intro, active, learn, room]);

  useEffect(() => {
    if (hint) stateChange("academy", "coach", hint.split(" ").slice(0, 8).join(" "));
  }, [hint]);

  useEffect(() => {
    const selector = room?.target;
    if (!selector || (!showGuide && !intro)) return;
    const node = document.querySelector(selector) as HTMLElement | null;
    if (!node) return;
    node.classList.add("ring-2", "ring-primary", "ring-offset-2");
    node.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return () => {
      node.classList.remove("ring-2", "ring-primary", "ring-offset-2");
    };
  }, [room, showGuide, intro, pathname]);

  if (!intro && !showGuide) {
    return (
      <div className="fixed bottom-3 right-3 z-40">
        <Button asChild size="sm" variant="outline" data-coach="learn-app">
          <Link href={`/academy?learn=${encodeURIComponent(pathname)}`}>Learn this app</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="fixed bottom-3 right-3 z-40 w-[min(22rem,calc(100vw-1.5rem))] rounded-2xl border border-border bg-card p-4 shadow-xl">
      <div className="text-sm font-medium">{intro ? "First visit" : "Academy guide"}</div>
      <p className="mt-1 text-sm text-muted-foreground">{hint}</p>
      {active ? (
        <ul className="mt-2 space-y-1 text-xs">
          {active.trial.objectives.map((item) => (
            <li key={item.id}>
              {active.progress.objectives_met.includes(item.id) ? "Done" : "To do"} · {item.label}
            </li>
          ))}
        </ul>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2">
        {intro ? (
          <Button
            size="sm"
            type="button"
            onClick={() => {
              window.localStorage.setItem(INTRO_KEY, "1");
              setIntro(false);
              router.push("/academy?learn=/");
            }}
          >
            Start the Academy
          </Button>
        ) : (
          <Button asChild size="sm">
            <Link href={active?.trial.href || "/academy"}>{active ? "Resume this trial" : "Do the next step"}</Link>
          </Button>
        )}
        <Button
          size="sm"
          variant="ghost"
          type="button"
          onClick={() => {
            window.localStorage.setItem(INTRO_KEY, "1");
            window.sessionStorage.setItem(SKIP_KEY, "1");
            setIntro(false);
            setSkipped(true);
            rememberAcademySession(readAcademySession().soulId, readAcademySession().trialId);
          }}
        >
          Skip
        </Button>
      </div>
    </div>
  );
}
