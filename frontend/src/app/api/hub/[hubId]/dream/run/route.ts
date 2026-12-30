import { proxyHubApi } from "@/lib/bff/hub";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ hubId: string }> };

export async function POST(request: Request, ctx: Ctx) {
  const { hubId } = await ctx.params;
  return proxyHubApi({ request, path: `/api/hub/${encodeURIComponent(hubId)}/dream/run` });
}
