import { proxyHubApi } from "@/lib/bff/hub";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  return proxyHubApi({ request, path: "/api/hub/updates" });
}
