"use client";

export default function PanelsError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="rounded-2xl border border-border p-4">
      <p className="text-sm">A Studio panel failed. The other panes stay available.</p>
      <button type="button" className="mt-3 rounded-full border px-3 py-1 text-sm" onClick={reset}>
        Retry
      </button>
    </div>
  );
}
