import type { BaseLayoutProps } from "fumadocs-ui/layouts/shared";

export function baseOptions(): BaseLayoutProps {
  return {
    nav: {
      title: "Docs",
      url: "/docs",
    },
    githubUrl: "https://github.com/jackyreaps/Resileos-QAI",
    links: [
      { text: "Open Chat", url: "/chat" },
      { text: "Pricing", url: "/pricing" },
    ],
  };
}
