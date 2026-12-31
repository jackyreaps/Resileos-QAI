import { proxyHubApi } from "@/lib/bff/hub";

export const dynamic = "force-dynamic";

const PREFIXES = new Set(["spectral", "compute", "guard", "tuner"]);

type Ctx = { params: Promise<{ prefix: string; path?: string[] }> };

async function handle(request: Request, ctx: Ctx) {
  const { prefix, path } = await ctx.params;
  if (!PREFIXES.has(prefix)) {
    return Response.json({ detail: "Unknown API path." }, { status: 404 });
  }
  const suffix = (path || []).map((part) => encodeURIComponent(part)).join("/");
  const target = suffix ? `/api/v1/${prefix}/${suffix}` : `/api/v1/${prefix}`;
  return proxyHubApi({ request, path: target });
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const DELETE = handle;
