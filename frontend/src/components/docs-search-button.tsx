"use client";

import { Search } from "lucide-react";
import { useSearchContext } from "fumadocs-ui/contexts/search";

export function DocsSearchButton() {
  const { setOpenSearch } = useSearchContext();
  return (
    <button
      type="button"
      className="mb-4 inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-2 text-sm md:hidden"
      onClick={() => setOpenSearch(true)}
    >
      <Search className="h-4 w-4" />
      Search docs
    </button>
  );
}
