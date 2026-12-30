"use client";

export default function SidebarError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="rounded-2xl border border-border p-4">
      <p className="text-sm">The hub list could not load.</p>
      <button type="button" className="mt-3 rounded-full border px-3 py-1 text-sm" onClick={reset}>
        Retry
      </button>
    </div>
  );
}
