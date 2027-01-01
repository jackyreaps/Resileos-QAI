"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";

export function TaskPlanApprovalCard({
  action,
  expiresAt,
  onApprove,
  onEdit,
  onDecline,
}: {
  action: string;
  expiresAt: number;
  onApprove: () => void;
  onEdit: () => void;
  onDecline: () => void;
}) {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now() / 1000), 250);
    return () => window.clearInterval(timer);
  }, []);
  const remaining = Math.max(0, Math.floor(expiresAt - now));
  const minutes = Math.floor(remaining / 60);
  const seconds = String(remaining % 60).padStart(2, "0");
  return (
    <article className="rounded-2xl border border-amber-300 bg-gradient-to-br from-card to-amber-50 p-4 shadow-sm" style={{ zIndex: 10 }}>
      <h2 className="text-sm font-medium">Approval needed</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {action} is gated. This approval expires in {minutes}:{seconds}.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button type="button" onClick={onApprove} disabled={remaining <= 0}>
          Approve & Execute
        </Button>
        <Button type="button" variant="outline" onClick={onEdit}>
          Edit
        </Button>
        <Button type="button" variant="secondary" onClick={onDecline}>
          Decline
        </Button>
      </div>
    </article>
  );
}
