import { proxyImproveApi } from "@/lib/bff/improve";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  return proxyImproveApi({ request, path: "/api/improve/queue" });
}
