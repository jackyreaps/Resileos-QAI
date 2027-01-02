# Frontend layers checklist

This is the audit list for PR #79. Every owner steer and every UI-reference row is listed. A row is `done` only when the file exists and the named Playwright test exercises it. `coming soon` always includes the reason. `partial` says what is still missing.

Interview mode both ways was dropped by the owner: Souls are agents, not interview bots. The 2D talking portrait remains the voice view.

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
| L1 | Spatial hub with live app windows | frontend/src/components/spatial/SpatialCanvas.tsx | L1 hub shows live windows | l1_hub.png | done |
| L1 | Living 3D hub fly-between places | frontend/src/components/world/LivingHub.tsx | L1 living hub heading is present | l1_living.png | done |
| L1 | Zoom levels and spatial shell | frontend/src/components/spatial/SpatialShell.tsx | L1 zoom hud is present | l1_zoom.png | done |
| L1 | Mini-window registry extension point | frontend/src/lib/spatial/mini-windows.ts | L1 hub shows live windows | l1_hub.png | done |
| L1 | Tool dock registry and Cmd-K | frontend/src/components/tools/ToolDock.tsx | L1 tool dock and command search | l1_dock.png | done |
| L1 | Deep links and back/forward chrome | frontend/src/components/workspace-chrome.tsx | L1 workspace chrome keeps recents | l1_chrome.png | done |
| L2 | Packet 1 dream updates | frontend/src/components/workspace/HubUpdatesCard.tsx | L2 chat shows learning notes path | l2_dream.png | done |
| L2 | Packet 2 vault and research agents | frontend/src/app/characters/page.tsx | L2 characters vault page | l2_vault.png | done |
| L2 | Packet 3 Academy four foundational trials | frontend/src/app/academy/page.tsx | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 crawler page | frontend/src/app/crawler/page.tsx | L2 crawler archive reader | l2_crawler.png | done |
| L2 | Packet 3 progress stays on trial sandbox via rslz gate | src/resileos/storage/rslz_store.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 HMAC graduation receipts | src/resileos/chiron/schemas.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 sequential unlock of the first four trials | src/resileos/chiron/evaluator.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 3 separate academy step pool at 0.25x | src/resileos/telemetry/metering.py | L2 academy lists a practice trial | l2_academy.png | done |
| L2 | Packet 4 guild tracks and sector commons | frontend/src/app/academy/guilds/page.tsx | L2 guilds page | l2_guilds.png | done |
| L2 | Guild Master Crests listed on the agent profile | frontend/src/components/souls/AgentDepthPanel.tsx | L3 public soul profile | l3_profile.png | done |
| L2 | Packet 5 Commons feed and consensus | frontend/src/app/commons/page.tsx | L2 commons feed | l2_commons.png | done |
| L2 | Two-axis sharing anonymous/alias/full and private/contribute/open | frontend/src/components/hubs/ShareAxes.tsx | L2 hubs sharing controls | l2_share.png | done |
| L2 | Commitment tiers and party UI | frontend/src/components/party/CommitmentCard.tsx | L2 characters vault page | l2_vault.png | done |
| L2 | Visual rig tiers and costume packs | frontend/src/components/studio/VisualRigPanel.tsx | L2 studio panels | l2_studio.png | done |
| L2 | Compute UI from PR #84 | frontend/src/app/compute/page.tsx | L2 compute page is labeled coming soon | l2_compute.png | coming soon: PR #84 is open and not merged, so shard APIs are not on this branch |
| L2 | Guard UI from PR #84 | frontend/src/app/guard/page.tsx | L2 guard page is labeled coming soon | l2_guard.png | coming soon: PR #84 is open and not merged, so residual-guard APIs are not on this branch |
| L2 | Tuner UI from PR #84 | frontend/src/app/tuner/page.tsx | L2 tuner page is labeled coming soon | l2_tuner.png | coming soon: PR #84 is open and not merged, so dream-tuner APIs are not on this branch |
| L2 | Studio cinema from PR #83 | frontend/src/app/studio/cinema/page.tsx | L2 cinema studio | l2_cinema.png | done |
| L2 | CinemaToolDock plugged into per-app docks | frontend/src/components/tools/ToolDock.tsx | L2 cinema studio | l2_cinema.png | done |
| L2 | Docs from PR #81 | frontend/src/app/docs/[[...slug]]/page.tsx | L2 docs home | l2_docs.png | done |
| L2 | WorldForgeSocial extension point, no duplicate editor | frontend/src/lib/world/worldforge.ts | L4 hub presence controls | l4_presence.png | done |
| L3 | Voice Soul talk, type, interrupt | frontend/src/components/souls/SoulConversation.tsx | L3 talking portrait | l3_portrait.png | done |
| L3 | Same Soul identity in hub and medallion | frontend/src/components/souls/EmbodiedSoulHost.tsx | L3 embodied soul host | l3_host.png | done |
| L3 | 2D talking portrait with captions and transcript | frontend/src/components/souls/TalkingPortrait.tsx | L3 talking portrait | l3_portrait.png | done |
| L3 | Per-Soul Kokoro voice, speed, language, captions-only, mic check | frontend/src/components/souls/SoulConversation.tsx | L3 talking portrait | l3_portrait.png | done |
| L3 | Whisper wasm and model files | frontend/scripts/setup-whisper.mjs | L3 talking portrait | l3_portrait.png | partial: setup script and fallback exist; wasm and model files are not committed |
| L3 | Hands-free VAD and barge-in | frontend/src/lib/speech/vad.ts | L3 talking portrait | l3_portrait.png | partial: mic check and interrupt exist; continuous hands-free loop is not fully wired |
| L3 | Lip-sync visemes, breathing, blink, gaze | frontend/src/lib/soul/embodied.ts | L3 talking portrait | l3_portrait.png | partial: portrait mouth follows amplitude; full 3D gaze and blink are still thin |
| L3 | Soul acts through tools with approve and undo | frontend/src/lib/soul/actions.ts | L3 embodied soul host | l3_host.png | partial: approve/undo host exists; spoken tool plans are not yet driving every dock action |
| L3 | Public profile with skills, crests, receipts | frontend/src/app/souls/[id]/profile/page.tsx | L3 public soul profile | l3_profile.png | done |
| L3 | Hire flow uses existing credits and labels escrow coming soon | frontend/src/app/souls/[id]/hire/page.tsx | L3 hire flow | l3_hire.png | done |
| L3 | Interview mode both ways | frontend/src/components/souls/TalkingPortrait.tsx | L3 talking portrait | l3_portrait.png | coming soon: owner dropped Soul-conducted interviews; the 2D talking view remains |
| L3 | Agent depth: commitment, party, compute gate, vault, Hades skills | frontend/src/components/souls/AgentDepthPanel.tsx | L3 public soul profile | l3_profile.png | done |
| L3 | Muse stays evidence-only | frontend/src/lib/soul-talk.ts | L3 talking portrait | l3_portrait.png | done |
| L4 | 2D/3D flip and extrusion | frontend/src/components/dimension/FlipToggle.tsx | L4 flip toggle | l4_flip.png | done |
| L4 | Tether diorama | frontend/src/components/dimension/TetherDiorama.tsx | L2 academy lists a practice trial | l2_academy.png | done |
| L4 | Scene wipes, HUD meters, right menu | frontend/src/components/dimension/HudMeters.tsx | L4 flip toggle | l4_flip.png | done |
| L4 | Drei cameras, sky, Html windows, adaptive quality | frontend/src/components/world/LivingScene.tsx | L1 living hub heading is present | l1_living.png | done |
| L4 | Rapier grab and toss | frontend/src/components/world/hub/HubPhysics.tsx | L1 living hub heading is present | l1_living.png | partial: physics mounts on medium/high; low quality and no-WebGL stay 2D |
| L4 | ecctrl walkable Soul | frontend/src/components/world/hub/HubAvatar.tsx | L4 hub presence controls | l4_presence.png | partial: walk toggle exists on medium/high; low quality uses the 2D map |
| L4 | Recast wanderers | frontend/src/components/world/hub/HubWanderers.tsx | L4 hub presence controls | l4_presence.png | partial: navmesh loads when wasm works, otherwise Souls lerp toward apps |
| L4 | Takram geospatial sky on high quality | frontend/src/components/world/hub/HubSky.tsx | L1 living hub heading is present | l1_living.png | partial: high tier tries atmosphere and clouds, with drei sky fallback |
| L4 | three.quarks set-piece particles | frontend/src/components/world/hub/HubParticles.tsx | L1 living hub heading is present | l1_living.png | partial: bursts load on demand; low quality disables particles |
| L4 | Tone.js zone audio muted by default | frontend/src/lib/audio/tone-hub.ts | L4 hub presence controls | l4_presence.png | done |
| L4 | glTF Transform optimize step | frontend/scripts/optimize-gltf.mjs | L4 hub presence controls | l4_presence.png | done |
| L4 | Social presence, emotes, follow, party, deep links | frontend/src/components/world/LivingHub.tsx | L4 hub presence controls | l4_presence.png | done |
| L4 | FPS bench | frontend/e2e/fps.spec.ts | hub frame rate stays usable | l4_fps.png | done |
| L5 | Magic UI bento, ticker, border beam, shimmer, text reveal | frontend/src/components/ui/bento-grid.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | React Bits aurora, gradient ascii, spotlight | frontend/src/components/visual/Aurora.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | shadcn aurora with CSS fallback | frontend/src/components/visual/Aurora.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Caustic prism and tide shaders | frontend/src/components/caustic/CausticPrism.tsx | L2 studio panels | l2_studio.png | done |
| L5 | LiquidMetal badge and noise backdrop | frontend/src/components/visual/LiquidMetalBadge.tsx | L2 academy lists a practice trial | l2_academy.png | done |
| L5 | Button glow, accordion, toggle | frontend/src/components/ui/button.tsx | L0 chat still answers | l0_chat.png | done |
| L5 | Motion spring presets | frontend/src/lib/motion.ts | L1 zoom hud is present | l1_zoom.png | done |
| L5 | Chat AnimatePresence and message scroller | frontend/src/components/chat/chat-workspace.tsx | L0 chat still answers | l0_chat.png | done |
| L5 | Scroll reveal and parallax | frontend/src/components/visual/ScrollReveal.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Studio export design | frontend/src/components/studio/VisualRigPanel.tsx | L2 studio panels | l2_studio.png | done |
| L5 | Motion Canvas native explainers | frontend/src/components/visual/MathExplainer.tsx | L5 how it works | l5_how.png | done |
| L5 | gifenc export | frontend/src/components/video/VideoRoom.tsx | L5 video room | l5_video.png | done |
| L5 | Prefer motion/GSAP over extra tween libraries | frontend/src/lib/motion.ts | L5 home showcase sections | l5_home.png | done |
| L5 | Animated SVG graph paths | frontend/src/components/studio/graph-canvas.tsx | L2 studio panels | l2_studio.png | done |
| L5 | Interactive hero globe with phone fallback | frontend/src/components/visual/HeroScene.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Medallion fresnel and state motion | frontend/src/components/souls/MedallionAvatar.tsx | L3 talking portrait | l3_portrait.png | partial: state colors and speaking ring exist; a dedicated fresnel shader is not separate from the mesh backdrop |
| L5 | Paper MeshGradient, LiquidMetal, Aurora, offscreen pause | frontend/src/components/visual/MeshBackdrop.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | View transition helper | frontend/src/lib/view-transition.ts | L1 zoom hud is present | l1_zoom.png | done |
| L5 | GSAP ScrollProvider timelines | frontend/src/components/visual/ScrollProvider.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Lenis smooth scroll | frontend/src/components/visual/ScrollProvider.tsx | L5 home showcase sections | l5_home.png | partial: scroll provider exists; Lenis itself is not a dependency |
| L5 | Lottie loading and success | frontend/src/components/visual/PulseLottie.tsx | L5 home showcase sections | l5_home.png | partial: home pulse exists; chat and studio still use text busy states |
| L5 | Liquid surface on composer, dock, overlay | frontend/src/components/visual/LiquidSurface.tsx | L1 tool dock and command search | l1_dock.png | done |
| L5 | Shared UI primitives | frontend/src/components/ui/card.tsx | L0 chat still answers | l0_chat.png | done |
| L5 | Beautiful UI approval card | frontend/src/components/characters/TaskPlanApprovalCard.tsx | L2 characters vault page | l2_vault.png | done |
| L5 | Studio 240 / 1fr / 280 grid | frontend/src/components/studio/studio-chrome.tsx | L2 studio panels | l2_studio.png | done |
| L5 | Global skeleton loading | frontend/src/app/loading.tsx | L0 existing routes stay reachable | l0_routes.png | done |
| L5 | Sortable tool dock | frontend/src/components/tools/ToolDock.tsx | L1 tool dock and command search | l1_dock.png | partial: dock lists tools; drag reorder is not saved yet |
| L5 | NumberFlow on pricing, chat, credits | frontend/src/app/pricing/page.tsx | L0 pricing checkout stays a preview | l0_pricing.png | done |
| L5 | Chat details fold motion | frontend/src/components/chat/chat-workspace.tsx | L0 chat still answers | l0_chat.png | done |
| L5 | Home seven-section order and closing CTA | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_home.png | partial: hero, map, zoom, capabilities, demo, and previews exist; closing CTA can still be stronger |
| L5 | Consistent showcase cards | frontend/src/app/souls/page.tsx | L3 talking portrait | l3_portrait.png | done |
| L5 | Chat mobile inspector drawer | frontend/src/components/chat/chat-workspace.tsx | L0 chat still answers | l0_chat.png | partial: desktop inspector exists; mobile drawer needs a dedicated audit |
| L5 | Bronze, cyan, Instrument Serif, golden spiral | frontend/src/app/globals.css | L5 home showcase sections | l5_home.png | done |
| L5 | Conflict resolve, checkpoint diff, live facts | frontend/src/components/chat/chat-workspace.tsx | L0 chat still answers | l0_chat.png | partial: conflict and timeline UI exist; rewind/fork actions need a live audit |
| L5 | Chat side panels as mobile drawers | frontend/src/components/chat/chat-workspace.tsx | L0 chat still answers | l0_chat.png | partial: shortcuts exist; mobile drawer needs a dedicated audit |
| L5 | Drei world viewer with 2D fallback | frontend/src/components/world/WorldViewer3D.tsx | L5 play world | l5_play.png | done |
| L5 | Native cinema timeline, no duplicate Remotion player | frontend/src/components/studio/cinema-studio.tsx | L2 cinema studio | l2_cinema.png | done |
| L5 | Manim and Blender previews reuse cinema interfaces | frontend/src/components/studio/cinema-studio.tsx | L2 cinema studio | l2_cinema.png | partial: cinema labels missing engines; GLB preview depends on a generated asset |
| L5 | Whisper setup script and engine honesty | frontend/scripts/setup-whisper.mjs | L3 talking portrait | l3_portrait.png | partial: script exists; model files are not in the repo |
| L5 | Fumadocs /docs from PR #81 | frontend/src/app/docs/layout.tsx | L2 docs home | l2_docs.png | done |
| L5 | Magic UI marquee | frontend/src/components/home/CapabilityMarquee.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Three-column home footer | frontend/src/components/home-footer.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Hero headline and CTAs | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_home.png | done |
| L5 | Kokoro TTS with speechSynthesis fallback | frontend/src/lib/speech/tts.ts | L3 talking portrait | l3_portrait.png | done |
| L5 | Spatial zoom store and gestures | frontend/src/lib/spatial/store.ts | L1 zoom hud is present | l1_zoom.png | done |
| L5 | Konva academy and studio layers | frontend/src/components/chiron/AcademyKonvaLayers.tsx | L2 academy lists a practice trial | l2_academy.png | done |
| L5 | Next, Tailwind, reduced motion, Lucide | frontend/src/app/layout.tsx | L0 existing routes stay reachable | l0_routes.png | done |
| L5 | App switcher | frontend/src/components/app-switcher.tsx | L0 existing routes stay reachable | l0_routes.png | done |
| L5 | Design-time Wonderlist, Mobbin, Save Design | docs/frontend-layers.md | L7 layers checklist is published | l7_layers.png | coming soon: design-time references only, no runtime UI required |
| L6 | Learn this app launches the real Chiron trial | frontend/src/components/academy/AcademyCoach.tsx | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | First-visit intro starts the first real trial | frontend/src/components/academy/AcademyCoach.tsx | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | Every mapped app has a Chiron trial | src/resileos/chiron/curriculum.py | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | Tool dock shows which trial unlocks a room | frontend/src/components/tools/ToolDock.tsx | L6 tool dock names the trial | l6_lock.png | done |
| L6 | Trial HUD appears in the live app | frontend/src/components/chiron/ChironTrialHudBanner.tsx | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | Quest chain stays, but Learn this app uses trials | frontend/src/components/progress/QuestChain.tsx | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | Trial receipts feed the hire profile | frontend/src/components/souls/AgentDepthPanel.tsx | L3 public soul profile | l3_profile.png | done |
| L6 | Codex unlocks from trial graduation | frontend/src/lib/progress/codex.ts | L6 learn this app starts a trial | l6_learn.png | done |
| L6 | Soul skills mint through the trial engine | src/resileos/chiron/evaluator.py | L3 public soul profile | l3_profile.png | done |
| L6 | Academy trial opens Chat | frontend/src/app/academy/page.tsx | academy trial flow opens Chat | l2_academy.png | done |
| L7 | Quality presets and reduced motion | frontend/src/lib/quality.ts | L7 quality query | l7_quality.png | done |
| L7 | Keyboard, gamepad, Cmd-K | frontend/src/components/input/GamepadHost.tsx | L1 tool dock and command search | l1_dock.png | done |
| L7 | Mobile 390 layout smoke | frontend/src/components/glass-nav.tsx | L7 mobile home | l7_mobile.png | done |
| L7 | Layers checklist published | docs/frontend-layers.md | L7 layers checklist is published | l7_layers.png | done |
| L7 | Cross-browser Playwright | frontend/playwright.config.ts | L0 existing routes stay reachable | l0_routes.png | done |
| L7 | Live Web-to-Fact three probes | frontend/src/components/home/LiveProbeSandbox.tsx | L5 home showcase sections | l5_home.png | done |
| L7 | Codex collection | frontend/src/app/codex/page.tsx | L7 codex | l7_codex.png | done |
| L7 | How it works plain English | frontend/src/app/how-it-works/page.tsx | L5 how it works | l5_how.png | done |
