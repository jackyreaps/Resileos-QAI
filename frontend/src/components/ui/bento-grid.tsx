import { cn } from "@/lib/utils";

export function BentoGrid({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("grid gap-3 md:grid-cols-4", className)}>{children}</div>;
}

export function BentoCard({
  children,
  className,
  wide,
}: {
  children: React.ReactNode;
  className?: string;
  wide?: boolean;
}) {
  return (
    <div className={cn("rounded-3xl border border-border bg-card p-5 transition hover:-translate-y-0.5 hover:shadow-md", wide ? "md:col-span-2 md:row-span-2" : "", className)}>
      {children}
    </div>
  );
}
