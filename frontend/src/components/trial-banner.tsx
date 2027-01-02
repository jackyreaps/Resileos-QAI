"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { TRIAL_FRIENDLY } from "@/lib/trial";

export function TrialBanner({ message }: { message: string }) {
  const trial = /signed-out visits|trial/i.test(message);
  if (!trial) return <p className="text-sm text-red-600">{message}</p>;
  return (
    <div className="rounded-2xl border border-border bg-card p-4">
      <p className="text-sm">{TRIAL_FRIENDLY}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button asChild size="sm">
          <Link href="/login">Sign in</Link>
        </Button>
        <Button asChild size="sm" variant="outline">
          <Link href="/pricing">See plans</Link>
        </Button>
      </div>
    </div>
  );
}
