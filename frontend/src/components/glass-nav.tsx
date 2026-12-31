"use client";

import Link from "next/link";
import { useTheme } from "next-themes";
import { Moon, Search, Sun } from "lucide-react";

import { AppSwitcher } from "@/components/app-switcher";
import { ReportProblem } from "@/components/improve/report-problem";
import { Button } from "@/components/ui/button";

export function GlassNav({ onQuickRecall }: { onQuickRecall?: () => void }) {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <header className="glass sticky top-0 z-40 border-b border-border/70">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-4">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-xs text-primary-foreground">
            R
          </span>
          Resileos
        </Link>
        <nav className="hidden items-center gap-3 text-sm md:flex" aria-label="Primary">
          <Link href="/chat" className="text-muted-foreground hover:text-foreground">
            Chat
          </Link>
          <Link href="/how-it-works" className="text-muted-foreground hover:text-foreground">
            How It Works
          </Link>
          <Link href="/pricing" className="text-muted-foreground hover:text-foreground">
            Pricing
          </Link>
          <Link href="/docs" className="text-muted-foreground hover:text-foreground">
            Docs
          </Link>
          <Link href="/login" className="text-muted-foreground hover:text-foreground">
            Sign In
          </Link>
        </nav>
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="hidden sm:inline-flex"
            onClick={onQuickRecall}
          >
            <Search className="h-4 w-4" />
            Quick recall
            <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">⌘K</kbd>
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Toggle theme"
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
          >
            <Sun className="h-4 w-4 dark:hidden" />
            <Moon className="hidden h-4 w-4 dark:block" />
          </Button>
          <ReportProblem />
          <AppSwitcher />
        </div>
      </div>
    </header>
  );
}
