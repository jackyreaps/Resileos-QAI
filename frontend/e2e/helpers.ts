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
  await page.route("**/api/hub/**/dream/run", async (route) => {
    await route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/sectors/**/commons", async (route) => {
    await route.fulfill({ json: { sector: "agent_sdk", artifacts: [] } });
  });
  await page.route("**/api/hub/updates**", async (route) => {
    await route.fulfill({
      json: {
        kept_renders: 1,
        consolidations: [],
        evolutions: [{ item_id: "note-1", category: "verbal", title: "Shorter answers after practice", status: "pending" }],
      },
    });
  });
  await page.route("**/api/session/v1/files", async (route) => {
    await route.fulfill({ json: { files: [{ name: "notes.rslz" }] } });
  });
  await page.route("**/api/improve/queue", async (route) => {
    await route.fulfill({ json: { plain: "Improvement queue is ready.", items: [] } });
  });
  await page.route("**/api/agents", async (route) => {
    await route.fulfill({ json: { agents: [{ soul_id: "soul-academy", name: "Academy Guide", role_title: "Guide" }] } });
  });
  await page.route("**/api/guilds/**/tracks", async (route) => {
    await route.fulfill({
      json: {
        soul_id: "soul-academy",
        foundational_graduated: false,
        tracks: [{ track: { title: "Archive reader" }, progress: { status: "LOCKED" }, community_count: 0 }],
      },
    });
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
  await page.route("**/api/worlds/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/directory")) {
      await route.fulfill({
        json: {
          worlds: [
            {
              world_id: "world-demo",
              title: "Harbor Mystery",
              summary: "A public sample world.",
              genre: "mystery_investigation",
              cover_recipe_id: "harbor",
              creator_id: "mira",
              creator_handle: "mira",
              quest_count: 1,
              metrics: {
                target_id: "world-demo",
                target_type: "world_shard",
                verified_quest_clears: 0,
                active_visiting_souls: 0,
                fork_remix_count: 0,
                structural_integrity_score: 0,
                popularity_rank_score: 0,
              },
              share_path: "/worlds/play?id=world-demo",
            },
          ],
        },
      });
      return;
    }
    if (url.includes("/presence")) {
      await route.fulfill({ json: { actors: [], activity: [] } });
      return;
    }
    if (url.includes("/runtime")) {
      await route.fulfill({ json: { runtime: { three: "ready" }, photo_backends: [] } });
      return;
    }
    if (url.includes("/enter") || url.includes("/sessions/")) {
      await route.fulfill({
        json: {
          session_id: "sess-demo",
          world_id: "world-demo",
          world_title: "Harbor Mystery",
          soul_id: "soul-academy",
          soul_name: "Academy Guide",
          isolation_mode: "styx",
          visited: [],
          proven: [],
          active_quests: [],
          preview: { world_id: "world-demo", title: "Harbor Mystery", nodes: {}, edges: [], locations: ["harbor_gate"] },
        },
      });
      return;
    }
    await route.fulfill({ json: { ok: true } });
  });
  const monikerState: Record<string, { share_individual: string; share_group: string; alias: string; display_alias: string }> = {};
  await page.route("**/api/social/**", async (route) => {
    const url = route.request().url();
    const method = route.request().method();
    if (url.includes("/moniker") && method === "PUT") {
      const body = (route.request().postDataJSON() || {}) as {
        hub_id?: string;
        soul_id?: string;
        share_individual?: string;
        share_group?: string;
        alias?: string;
      };
      const key = `${body.hub_id || "anon"}:${body.soul_id || "anon"}`;
      monikerState[key] = {
        share_individual: body.share_individual || "alias",
        share_group: body.share_group || "contribute",
        alias: body.alias || "creator",
        display_alias: body.alias || "creator",
      };
      await route.fulfill({ json: { moniker: { hub_id: body.hub_id || "anon", soul_id: body.soul_id || "anon", ...monikerState[key] } } });
      return;
    }
    if (url.includes("/moniker")) {
      const parsed = new URL(url);
      const key = `${parsed.searchParams.get("hub_id") || "anon"}:${parsed.searchParams.get("soul_id") || "anon"}`;
      const row = monikerState[key];
      await route.fulfill({ json: { moniker: row ? { hub_id: parsed.searchParams.get("hub_id") || "anon", soul_id: parsed.searchParams.get("soul_id") || "anon", ...row } : null } });
      return;
    }
    if (url.includes("/feed")) {
      await route.fulfill({
        json: {
          posts: [
            {
              post_id: "post-harbor",
              caption: "Harbor dusk look",
              moniker: "mira",
              asset_type: "visual",
              asset_ref: "look-1",
              diff: { sky: "dusk" },
            },
          ],
        },
      });
      return;
    }
    if (url.includes("/fork") || url.includes("/post")) {
      await route.fulfill({ json: { ok: true, post_id: "post-remix" } });
      return;
    }
    await route.fulfill({ json: { posts: [], patterns: [], moniker: null, plain_english: "No shared looks yet.", agent_eye: "green" } });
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
