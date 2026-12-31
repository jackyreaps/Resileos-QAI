"use client";

import Link from "next/link";

import { LEVEL_LABELS, useSpatial } from "@/lib/spatial/store";
import { hrefForLevel, placeFromPath } from "@/lib/spatial/routes";
import { usePathname } from "next/navigation";

export function ZoomHud() {
  const pathname = usePathname();
  const place = placeFromPath(pathname);
  const level = useSpatial((state) => state.level);
  const soulId = useSpatial((state) => state.soulId);
  return (
    <nav aria-label="Zoom level" className="flex items-center gap-1 overflow-x-auto px-3 py-2 text-xs">
      {([0, 1, 2, 3, 4, 5] as const).map((item) => (
        <Link
          key={item}
          href={hrefForLevel(item, { ...place, soulId: place.soulId || soulId })}
          className={`rounded-full px-2 py-1 ${item === level ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"}`}
        >
          {LEVEL_LABELS[item]}
        </Link>
      ))}
    </nav>
  );
}
