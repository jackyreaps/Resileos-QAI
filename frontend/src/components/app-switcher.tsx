"use client";

import Link from "next/link";
import { Grid3x3 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { APPS } from "@/lib/apps";
import { cn } from "@/lib/utils";

export { APPS };

export function AppSwitcher() {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label="Open Resileos apps"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <Grid3x3 className="h-5 w-5" />
      </Button>
      {open ? (
        <div
          role="menu"
          className="absolute right-0 z-50 mt-2 grid w-[min(22rem,calc(100vw-2rem))] origin-top-right grid-cols-2 gap-2 rounded-2xl border border-border bg-card p-3 shadow-xl animate-in fade-in zoom-in-95"
        >
          {APPS.map((app) => (
            <Link
              key={app.href}
              href={app.href}
              role="menuitem"
              onClick={() => setOpen(false)}
              className={cn("rounded-xl border border-transparent p-3 hover:border-border hover:bg-muted")}
            >
              <div className="text-sm font-medium">{app.name}</div>
              <div className="text-xs text-muted-foreground">{app.blurb}</div>
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  );
}
