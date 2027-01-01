import { proxyImproveApi } from "@/lib/bff/improve";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  return proxyImproveApi({ request, path: "/api/telemetry/error" });
}
