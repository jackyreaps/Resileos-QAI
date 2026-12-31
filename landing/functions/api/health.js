export function onRequestGet() {
  return new Response(JSON.stringify({ ok: true, service: "resileos-frontend" }), {
    status: 200,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}
