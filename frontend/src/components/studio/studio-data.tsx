"use client";

import { createContext, useContext, useEffect, useState } from "react";

import { api, sessionUrl } from "@/lib/api";
import type { TemplateRow, Triple } from "@/lib/types";

type StudioState = {
  triples: Triple[];
  templates: TemplateRow[];
  error: string;
};

const StudioContext = createContext<StudioState>({ triples: [], templates: [], error: "" });

export function StudioDataProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<StudioState>({ triples: [], templates: [], error: "" });
  useEffect(() => {
    Promise.all([
      api<{ triples?: Triple[] }>(sessionUrl("demo")),
      api<{ templates?: TemplateRow[] }>(sessionUrl("demo/templates")),
    ])
      .then(([demo, list]) => setState({ triples: demo.triples || [], templates: list.templates || [], error: "" }))
      .catch((err: Error) => setState({ triples: [], templates: [], error: err.message }));
  }, []);
  return <StudioContext.Provider value={state}>{children}</StudioContext.Provider>;
}

export function useStudioData() {
  return useContext(StudioContext);
}
