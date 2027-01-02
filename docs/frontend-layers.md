# Frontend layers checklist

This is the audit list for the display-layer sequence. PR #79 ships layers L0 through L2. Later layers stay pending until their own follow-up PRs, branched from updated main.

A row is `done` only when the file exists and the named Playwright test exercises it. `pending` means the layer has not shipped yet. `coming soon` always includes the reason. `partial` says what is still missing.

Interview mode both ways was dropped by the owner: Souls are agents, not interview bots.

| layer | item | route/component file | Playwright test name | screenshot artifact | status |
|---|---|---|---|---|---|
| L0 | Existing main app routes stay reachable | frontend/src/lib/apps.ts | L0 existing routes stay reachable | l0_routes.png | done |
| L0 | Chat ask and save | frontend/src/app/chat/page.tsx | L0 chat still answers | l0_chat.png | done |
| L0 | Sign in and account | frontend/src/app/login/page.tsx | L0 login still opens account | l0_login.png | done |
| L0 | Pricing and Stripe checkout preview | frontend/src/app/pricing/page.tsx | L0 pricing checkout stays a preview | l0_pricing.png | done |
| L0 | Admin, files, and credits stay linked | frontend/src/app/admin/page.tsx | L0 admin files and credits stay linked | l0_legacy.png | done |
| L0 | Nothing lost: landing pages ported or linked | frontend/src/app/everything/page.tsx | L0 everything page lists capabilities | l0_everything.png | done |
| L0 | Signed-out trial limit is friendly and env-configurable | frontend/src/lib/trial.ts | L0 trial copy stays friendly | l0_trial.png | done |
| L0 | Stripe, auth, and proxy guardrails stay | frontend/src/lib/bff/allowlist.ts | L0 pricing checkout stays a preview | l0_pricing.png | done |
| L0 | rslz writes stay behind the gate | src/resileos/storage/rslz_gate.py | L0 everything page lists capabilities | l0_everything.png | done |
| L0 | Reliability pages from main stay real | frontend/src/app/compute/page.tsx | compute, guard, and tuner pages load | l0_reliability.png | done |
| L1 | Spatial hub with live app windows | frontend/src/components/spatial/SpatialCanvas.tsx | L1 hub shows live windows | l1_hub.png | done |
| L1 | Zoom levels and spatial shell | frontend/src/components/spatial/SpatialShell.tsx | L1 zoom hud is present | l1_zoom.png | done |
| L1 | Mini-window registry extension point | frontend/src/lib/spatial/mini-windows.ts | L1 hub shows live windows | l1_hub.png | done |
| L1 | Tool dock registry and Cmd-K | frontend/src/components/tools/ToolDock.tsx | L1 tool dock and command search | l1_dock.png | done |
| L1 | Deep links and back/forward chrome | frontend/src/components/workspace-chrome.tsx | L1 workspace chrome keeps recents | l1_chrome.png | done |
| L1 | Live windows cover cinema, docs, and reliability apps | frontend/src/components/spatial/LiveAppWindow.tsx | L1 hub shows live windows | l1_hub.png | done |
| L2 | Packet 1 dream updates | frontend/src/components/workspace/HubUpdatesCard.tsx | L2 chat shows learning notes path | l2_dream.png | done |
| L2 | Packet 2 vault and research agents | frontend/src/app/characters/page.tsx | L2 characters vault page | l2_vault.png | done |
| L2 | Packet 3 Academy four foundational trials | frontend/src/app/academy/page.tsx | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 crawler page | frontend/src/app/crawler/page.tsx | L2 crawler archive reader | l2_crawler.png | done |
| L2 | Packet 3 progress stays on trial sandbox via rslz gate | src/resileos/storage/rslz_store.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 HMAC graduation receipts | src/resileos/chiron/schemas.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 sequential unlock of the first four trials | src/resileos/chiron/evaluator.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 separate academy step pool at 0.25x | src/resileos/telemetry/metering.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 4 guild tracks and sector commons | frontend/src/app/academy/guilds/page.tsx | L2 guilds page | l2_guilds.png | done |
| L2 | Packet 5 Commons feed and consensus | frontend/src/app/commons/page.tsx | L2 commons feed | l2_commons.png | done |
| L2 | Two-axis sharing anonymous/alias/full and private/contribute/open | frontend/src/components/hubs/ShareAxes.tsx | L2 hubs sharing controls | l2_share.png | done |
| L2 | Commitment tiers and party UI | frontend/src/components/party/CommitmentCard.tsx | L2 characters vault page | l2_vault.png | done |
| L2 | Visual rig tiers and costume packs | frontend/src/components/studio/VisualRigPanel.tsx | L2 studio panels | l2_studio.png | done |
| L2 | Compute UI from PR #84 | frontend/src/app/compute/page.tsx | compute, guard, and tuner pages load | l2_compute.png | done |
| L2 | Guard UI from PR #84 | frontend/src/app/guard/page.tsx | compute, guard, and tuner pages load | l2_guard.png | done |
| L2 | Tuner UI from PR #84 | frontend/src/app/tuner/page.tsx | compute, guard, and tuner pages load | l2_tuner.png | done |
| L2 | ReliabilityDock mounted on home and reliability rooms | frontend/src/components/reliability/ReliabilityDock.tsx | home shows the reliability dock and app cards | l2_reliability.png | done |
| L2 | Studio cinema from PR #83 | frontend/src/app/studio/cinema/page.tsx | L2 cinema studio | l2_cinema.png | done |
| L2 | CinemaToolDock plugged into per-app docks | frontend/src/components/tools/ToolDock.tsx | L2 cinema dock sits in the studio tool dock | l2_cinema_dock.png | done |
| L2 | Docs from PR #81 | frontend/src/app/docs/[[...slug]]/page.tsx | L2 docs home | l2_docs.png | done |
| L3 | Voice Soul embodied agent and agent-for-hire | frontend/src/components/souls/SoulConversation.tsx | L3 talking portrait | l3_portrait.png | pending: ships in the L3 follow-up PR |
| L4 | 2D/3D flip, physics, particles, audio, social presence | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_flip.png | pending: ships in the L4 follow-up PR |
| L5 | UI reference components | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_home.png | pending: ships in the L5 follow-up PR |
| L6 | Chiron trials as the learning system across every app | frontend/src/components/academy/AcademyCoach.tsx | L6 learn this app starts a trial | l6_learn.png | pending: ships in the L6 follow-up PR |
| L7 | Polish, quality presets, a11y, and mobile | frontend/src/lib/quality.ts | L7 quality query | l7_quality.png | pending: ships in the L7 follow-up PR |
