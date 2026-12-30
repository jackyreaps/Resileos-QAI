"use client";

export default function StudioError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="rounded-2xl border border-border p-4">
      <p className="text-sm">Studio could not load this view.</p>
      <button type="button" className="mt-3 rounded-full bg-primary px-3 py-1 text-sm text-primary-foreground" onClick={reset}>
        Retry
      </button>
    </div>
  );
}
