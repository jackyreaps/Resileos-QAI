import type { NextConfig } from "next";
import { createMDX } from "fumadocs-mdx/next";

const pagesExport = process.env.PAGES_STATIC_EXPORT === "1";
const withMDX = createMDX();

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  images: {
    unoptimized: true,
  },
  transpilePackages: ["three.quarks", "ecctrl", "@takram/three-atmosphere", "@takram/three-clouds", "@takram/three-geospatial"],
  // Cloudflare Pages serves the static export. Local `next dev` / `next build`
  // keep the App Router BFF so the same UI can run against a Node server.
  ...(pagesExport
    ? {
        output: "export" as const,
        trailingSlash: true,
      }
    : {}),
  ...(pagesExport
    ? {}
    : {
        async headers() {
          return [
            {
              source: "/:path*",
              headers: [
                { key: "X-Content-Type-Options", value: "nosniff" },
                { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
                {
                  key: "Content-Security-Policy",
                  value: [
                    "default-src 'self'",
                    "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
                    "style-src 'self' 'unsafe-inline'",
                    "img-src 'self' data: blob:",
                    "media-src 'self' blob:",
                    "font-src 'self' data:",
                    "media-src 'self' blob:",
                    "connect-src 'self' https://huggingface.co https://cdn-lfs.huggingface.co https://cas-bridge.xethub.hf.co",
                    "worker-src 'self' blob:",
                    "frame-ancestors 'none'",
                    "base-uri 'self'",
                    "form-action 'self'",
                  ].join("; "),
                },
              ],
            },
          ];
        },
      }),
};

export default withMDX(nextConfig);

import { initOpenNextCloudflareForDev } from "@opennextjs/cloudflare";
initOpenNextCloudflareForDev();
