import { proxyHubApi } from "@/lib/bff/hub";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ path?: string[] }> };

async function handle(request: Request, ctx: Ctx) {
  const { path } = await ctx.params;
  const suffix = (path || []).map((part) => encodeURIComponent(part)).join("/");
  const target = suffix ? `/api/sectors/${suffix}` : "/api/sectors";
  return proxyHubApi({ request, path: target });
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const DELETE = handle;
