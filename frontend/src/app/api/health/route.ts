export const dynamic = "force-dynamic";

export async function GET() {
  return Response.json(
    { ok: true, service: "resileos-frontend" },
    { status: 200, headers: { "cache-control": "no-store" } },
  );
}
