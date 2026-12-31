"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { readAcademySession, rememberAcademySession, type TrialsPayload } from "@/lib/chiron";
import { stateChange } from "@/lib/overlay/bus";

const INTRO_KEY = "resileos.intro.done";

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

  const hint = useMemo(() => {
    if (intro) return "Welcome. We will walk one short path, then open the Academy.";
    if (active) return `${active.trial.title}: ${active.trial.subtitle}`;
    if (learn) return "This room has a practice path. Start it from Academy when you are ready.";
    return "";
  }, [intro, active, learn]);

  useEffect(() => {
    if (hint) stateChange("academy", "coach", hint.split(" ").slice(0, 8).join(" "));
  }, [hint]);

  if (!intro && !showGuide) {
    return (
      <div className="fixed bottom-3 right-3 z-40">
        <Button asChild size="sm" variant="outline">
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
              router.push("/academy");
            }}
          >
            Start the Academy
          </Button>
        ) : (
          <Button asChild size="sm">
            <Link href={active?.trial.href || "/academy"}>Do the next step</Link>
          </Button>
        )}
        <Button
          size="sm"
          variant="ghost"
          type="button"
          onClick={() => {
            window.localStorage.setItem(INTRO_KEY, "1");
            setIntro(false);
            setSkipped(true);
            rememberAcademySession(readAcademySession().soulId, "");
          }}
        >
          Skip
        </Button>
      </div>
    </div>
  );
}
