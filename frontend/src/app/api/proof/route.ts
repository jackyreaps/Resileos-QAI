import { handleProofRequest } from "@/lib/bff/proof";

export const dynamic = "force-dynamic";

function envMap(): Record<string, string | undefined> {
  return {
    RESILEOS_PROXY_SECRET: process.env.RESILEOS_PROXY_SECRET,
    RESILEOS_SNAPSHOT_SIGNING_SECRET: process.env.RESILEOS_SNAPSHOT_SIGNING_SECRET,
  };
}

export async function GET(request: Request) {
  return handleProofRequest({ request, env: envMap() });
}

export async function POST(request: Request) {
  return handleProofRequest({ request, env: envMap() });
}
