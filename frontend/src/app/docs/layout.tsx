import { DocsLayout } from "fumadocs-ui/layouts/docs";
import { RootProvider } from "fumadocs-ui/provider/next";

import DocsSearchDialog from "@/components/docs-search";
import { DocsSearchButton } from "@/components/docs-search-button";
import { baseOptions } from "@/lib/layout.shared";
import { source } from "@/lib/source";

export default function DocsRootLayout({ children }: { children: React.ReactNode }) {
  return (
    <RootProvider
      theme={{ enabled: false }}
      search={{
        SearchDialog: DocsSearchDialog,
        hotKey: [{ display: "K", key: "k" }],
      }}
    >
      <DocsLayout {...baseOptions()} tree={source.getPageTree()}>
        <DocsSearchButton />
        {children}
      </DocsLayout>
    </RootProvider>
  );
}
