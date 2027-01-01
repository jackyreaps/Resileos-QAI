import { http, HttpResponse } from "msw";

const triples = [
  { subject: "world:alice", relation: "works_at", obj: "world:acme" },
  { subject: "world:acme", relation: "located_in", obj: "world:paris" },
];

export const handlers = [
  http.get("/api/session/v1/demo/world-status", () =>
    HttpResponse.json({
      facts: 12,
      latency_ms: 18,
      verified_truths: 9,
      live_sessions: 1,
      read_only: true,
    }),
  ),
  http.get("/api/session/v1/demo", () => HttpResponse.json({ facts: 12, triples, world: "world:demo" })),
  http.get("/api/session/v1/demo/templates", () =>
    HttpResponse.json({ templates: [{ id: "world-bible", title: "World bible", triple_count: 3 }] }),
  ),
  http.get("/api/session/v1/demo/timeline", () => HttpResponse.json({ checkpoints: [] })),
  http.get("/api/session/v1/demo/prefix", () => HttpResponse.json({ triples })),
  http.get("/api/hub/updates", () => HttpResponse.json({ kept_renders: 0, consolidations: [] })),
  http.get("/api/souls", () =>
    HttpResponse.json({
      souls: [{ soul_id: "soul-academy", name: "Academy Guide", default_tier: "2d_articulated" }],
    }),
  ),
  http.get("/api/chiron/:soulId/trials", () =>
    HttpResponse.json({
      soul_id: "soul-academy",
      trials: [
        {
          trial: {
            trial_id: "trial_01_first_question",
            order_index: 1,
            app_target: "chat",
            title: "Ask a first question",
            subtitle: "Practice asking Chat from saved facts.",
            href: "/chat",
            contextual_chips: [],
            objectives: [],
            reward_skill_id: "ask",
          },
          progress: {
            soul_id: "soul-academy",
            trial_id: "trial_01_first_question",
            status: "AVAILABLE",
            steps_consumed: 0,
            objectives_met: [],
            graduation_receipt_hash: "",
            completed_at_checkpoint: "",
          },
          billing_rate: "0.25x",
          render_tier: "2d_articulated",
        },
      ],
      active: null,
      step_cost_multiplier: 0.25,
      render_tier: "2d_articulated",
      skills: [],
    }),
  ),
  http.post("/api/chiron/:soulId/trials/:trialId/start", () => HttpResponse.json({ ok: true })),
  http.post("/api/session/login", () =>
    HttpResponse.json({ csrf: "test-csrf", email: "reader@example.com" }),
  ),
  http.get("/api/session/me", () => HttpResponse.json({ signed_in: false })),
  http.post("/api/create-checkout-session", () =>
    HttpResponse.json(
      { detail: "Stripe is not configured in this preview. Set STRIPE_SECRET_KEY to enable checkout." },
      { status: 503 },
    ),
  ),
  http.post("/api/session/v1/chat/stream", () => {
    return new HttpResponse(
      'data: {"type":"token","content":"Acme is in Paris."}\n\ndata: {"type":"final","answer":"Acme is in Paris."}\n\n',
      { headers: { "Content-Type": "text/event-stream" } },
    );
  }),
];
