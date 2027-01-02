import type { Page } from "@playwright/test";

const triples = [
  { subject: "world:alice", relation: "works_at", obj: "world:acme" },
  { subject: "world:acme", relation: "located_in", obj: "world:paris" },
];

export async function mockAppApis(page: Page) {
  await page.route("**/api/session/me", async (route) => {
    await route.fulfill({ json: { signed_in: false } });
  });
  await page.route("**/api/session/login", async (route) => {
    await route.fulfill({ json: { csrf: "test-csrf", email: "reader@example.com" } });
  });
  await page.route("**/api/session/magic-link", async (route) => {
    await route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/session/v1/demo/world-status", async (route) => {
    await route.fulfill({
      json: { facts: 12, latency_ms: 18, verified_truths: 9, live_sessions: 1, read_only: true },
    });
  });
  await page.route("**/api/session/v1/demo/templates", async (route) => {
    await route.fulfill({ json: { templates: [{ id: "world-bible", title: "World bible", triple_count: 3 }] } });
  });
  await page.route("**/api/session/v1/demo/timeline", async (route) => {
    await route.fulfill({ json: { checkpoints: [] } });
  });
  await page.route("**/api/session/v1/demo/prefix**", async (route) => {
    await route.fulfill({ json: { triples } });
  });
  await page.route("**/api/session/v1/demo", async (route) => {
    await route.fulfill({ json: { facts: 12, triples, world: "world:demo" } });
  });
  await page.route("**/api/session/v1/chat/stream", async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream" },
      body: 'data: {"type":"token","content":"Acme is in Paris."}\n\ndata: {"type":"final","answer":"Acme is in Paris."}\n\n',
    });
  });
  await page.route("**/api/session/v1/demo/ask", async (route) => {
    await route.fulfill({ json: { reply_text: "Acme is in Paris.", answer: "Acme is in Paris." } });
  });
  await page.route("**/api/session/v1/assist", async (route) => {
    await route.fulfill({ json: { reply_text: "Acme is in Paris.", answer: "Acme is in Paris." } });
  });
  await page.route("**/api/telemetry/**", async (route) => {
    await route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/hub/updates**", async (route) => {
    await route.fulfill({ json: { kept_renders: 0, consolidations: [] } });
  });
  await page.route("**/api/souls", async (route) => {
    await route.fulfill({
      json: { souls: [{ soul_id: "soul-academy", name: "Academy Guide", default_tier: "2d_articulated" }] },
    });
  });
  await page.route("**/api/chiron/**/trials", async (route) => {
    if (route.request().url().includes("/start")) {
      await route.fallback();
      return;
    }
    await route.fulfill({
      json: {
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
      },
    });
  });
  await page.route("**/api/chiron/**/trials/**/start", async (route) => {
    await route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/session/v1/studio/cinema**", async (route) => {
    await route.fulfill({
      json: {
        status: "OK",
        capabilities: { ffmpeg: { label: "CPU fallback", available: true } },
        jobs: [],
        label: "Cinema ready",
      },
    });
  });
  await page.route("**/api/social/**", async (route) => {
    await route.fulfill({ json: { posts: [], patterns: [], moniker: null, plain_english: "No shared looks yet." } });
  });
  await page.route("**/api/agents/commitment", async (route) => {
    await route.fulfill({ json: { tier: "free", limits: { state_steps: 200 }, remaining: { state_steps: 200 }, pay_to_win: false } });
  });
  await page.route("**/api/v1/compute/status", async (route) => {
    await route.fulfill({
      json: {
        nodes: [{ node_id: "local-a", capacity: 8 }],
        inflight: 0,
        completed: 0,
        shedder: { paused_nodes: [], paused_global: false, threshold: 0.25, window_seconds: 3600 },
        settlement: { pending: 0, batch_size: 50, settled_batches: 0, decay_ratio: 0.1, balances: {} },
      },
    });
  });
  await page.route("**/api/v1/guard/status", async (route) => {
    await route.fulfill({ json: { events: 0, latest: null, window_seconds: 900, hooks: [] } });
  });
  await page.route("**/api/v1/guard/report", async (route) => {
    await route.fulfill({ json: { anomaly: false, abstain: 0, events: 0, window_minutes: 15 } });
  });
  await page.route("**/api/v1/tuner/status", async (route) => {
    await route.fulfill({ json: { metrics: 0, suggestions: [], approved: null, params: {} } });
  });
  await page.route("**/api/v1/spectral/status", async (route) => {
    await route.fulfill({ json: { ok: true, routes: ["/api/v1/spectral/status"] } });
  });
  await page.route("**/api/create-checkout-session", async (route) => {
    await route.fulfill({
      status: 503,
      json: { detail: "Stripe is not configured in this preview. Set STRIPE_SECRET_KEY to enable checkout." },
    });
  });
}
