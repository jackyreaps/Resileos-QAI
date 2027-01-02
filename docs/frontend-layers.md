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
| L1 | Phi placement, collision avoidance, and expand every window | frontend/src/lib/spatial/layout.ts | L1 every live window can expand | l1_expand.png | done |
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
| L2 | Packet 5 moniker GET/PUT stays on the real registry | src/resileos/api/routes/social.py | L2 hubs sharing controls | l2_share.png | done |
| L2 | Commitment tiers and party UI | frontend/src/components/party/CommitmentCard.tsx | L2 characters vault page | l2_vault.png | done |
| L2 | Visual rig tiers and costume packs | frontend/src/components/studio/VisualRigPanel.tsx | L2 studio panels | l2_studio.png | done |
| L2 | Compute UI from PR #84 | frontend/src/app/compute/page.tsx | compute, guard, and tuner pages load | l2_compute.png | done |
| L2 | Guard UI from PR #84 | frontend/src/app/guard/page.tsx | compute, guard, and tuner pages load | l2_guard.png | done |
| L2 | Tuner UI from PR #84 | frontend/src/app/tuner/page.tsx | compute, guard, and tuner pages load | l2_tuner.png | done |
| L2 | ReliabilityDock mounted on home and reliability rooms | frontend/src/components/reliability/ReliabilityDock.tsx | home shows the reliability dock and app cards | l2_reliability.png | done |
| L2 | Studio cinema from PR #83 | frontend/src/app/studio/cinema/page.tsx | L2 cinema studio | l2_cinema.png | done |
| L2 | CinemaToolDock plugged into per-app docks | frontend/src/components/tools/ToolDock.tsx | L2 cinema dock sits in the studio tool dock | l2_cinema_dock.png | done |
| L2 | Docs from PR #81 | frontend/src/app/docs/[[...slug]]/page.tsx | L2 docs home | l2_docs.png | done |
| L2 | World Forge lobby from PR #82 | frontend/src/app/worlds/page.tsx | L2 worlds lobby stays reachable | l2_worlds.png | done |
| L2 | WorldsMiniWindow mounted in the hub | frontend/src/components/worlds/WorldsHubMount.tsx | L2 hub mounts World Forge exports | l2_worlds_hub.png | done |
| L2 | WorldPresenceLayer mounted in the hub | frontend/src/components/worlds/WorldPresenceLayer.tsx | L2 hub mounts World Forge exports | l2_worlds_hub.png | done |
| L2 | WorldRuntimePanel mounted in the hub and worlds dock | frontend/src/components/worlds/WorldRuntimePanel.tsx | L2 hub mounts World Forge exports | l2_worlds_hub.png | done |
| L2 | WORLDS_HUB_MOUNTS lists the hub slots | frontend/src/lib/worlds/hub.ts | L2 hub mounts World Forge exports | l2_worlds_hub.png | done |
| L2 | WORLDS_TOOL_DOCK plugged into the tool dock | frontend/src/lib/worlds/dock.ts | L2 worlds lobby stays reachable | l2_worlds.png | done |
| L2 | WORLDS_COMMANDS plugged into Cmd-K | frontend/src/lib/worlds/commands.ts | L2 hub mounts World Forge exports | l2_worlds_hub.png | done |
| L2 | Commons hub window is live with feed, remix, and consensus | frontend/src/components/spatial/LiveAppWindow.tsx | L2 commons feed | l2_commons.png | done |
| L3 | Embodied voice Soul agent is the walkable avatar | frontend/src/components/souls/SoulConversation.tsx | L3 talking portrait | l3_portrait.png | pending: ships in the L3 follow-up PR |
| L3 | Agent-for-hire profile with commitment tiers | frontend/src/components/party/CommitmentCard.tsx | L3 talking portrait | l3_hire.png | pending: ships in the L3 follow-up PR |
| L3 | Agent-for-hire profile with party orchestrator | frontend/src/app/characters/page.tsx | L3 talking portrait | l3_party.png | pending: ships in the L3 follow-up PR |
| L3 | Agent-for-hire profile with Guild Master Crests | frontend/src/app/academy/guilds/page.tsx | L3 talking portrait | l3_crests.png | pending: ships in the L3 follow-up PR |
| L3 | Agent-for-hire profile with skills and compute gate | frontend/src/app/compute/page.tsx | L3 talking portrait | l3_skills.png | pending: ships in the L3 follow-up PR |
| L3 | Talking portrait, visemes, and live mic level | frontend/src/components/souls/MedallionAvatar.tsx | L3 talking portrait | l3_portrait.png | pending: ships in the L3 follow-up PR |
| L4 | Superdream 2D to 3D Z-extrusion | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_extrude.png | pending: ships in the L4 follow-up PR |
| L4 | Superdream camera tilt | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_tilt.png | pending: ships in the L4 follow-up PR |
| L4 | Persistent 2D/3D flip toggle | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_flip.png | pending: ships in the L4 follow-up PR |
| L4 | Connecting tethers diorama | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_tethers.png | pending: ships in the L4 follow-up PR |
| L4 | Scene wipes between rooms | frontend/src/components/spatial/SpatialShell.tsx | L4 flip toggle | l4_wipes.png | pending: ships in the L4 follow-up PR |
| L4 | Skyreach-level living hub interactivity | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_skyreach.png | pending: ships in the L4 follow-up PR |
| L4 | drei helpers in the living hub | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_drei.png | pending: ships in the L4 follow-up PR |
| L4 | rapier physics | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_rapier.png | pending: ships in the L4 follow-up PR |
| L4 | ecctrl character controller for the embodied Soul | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_ecctrl.png | pending: ships in the L4 follow-up PR |
| L4 | recast navigation | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_recast.png | pending: ships in the L4 follow-up PR |
| L4 | takram three-geospatial | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_geo.png | pending: ships in the L4 follow-up PR |
| L4 | three.quarks particles | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_quarks.png | pending: ships in the L4 follow-up PR |
| L4 | Tone.js spatial audio | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_tone.png | pending: ships in the L4 follow-up PR |
| L4 | glTF Transform asset pipeline | frontend/src/components/spatial/SpatialCanvas.tsx | L4 flip toggle | l4_gltf.png | pending: ships in the L4 follow-up PR |
| L4 | Social presence in the living hub | frontend/src/components/worlds/WorldPresenceLayer.tsx | L4 flip toggle | l4_presence.png | pending: ships in the L4 follow-up PR |
| L5 | Magic UI components | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_magic.png | pending: ships in the L5 follow-up PR |
| L5 | React Bits components | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_react_bits.png | pending: ships in the L5 follow-up PR |
| L5 | shadcn surfaces | frontend/src/components/ui/button.tsx | L5 home showcase sections | l5_shadcn.png | pending: ships in the L5 follow-up PR |
| L5 | Paper shaders | frontend/src/components/visual/MeshBackdrop.tsx | L5 home showcase sections | l5_paper.png | pending: ships in the L5 follow-up PR |
| L5 | Caustic shaders | frontend/src/components/visual/LiquidSurface.tsx | L5 home showcase sections | l5_caustic.png | pending: ships in the L5 follow-up PR |
| L5 | View Transitions between rooms | frontend/src/components/shell.tsx | L5 home showcase sections | l5_view.png | pending: ships in the L5 follow-up PR |
| L5 | GSAP ScrollTrigger | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_gsap.png | pending: ships in the L5 follow-up PR |
| L5 | Lenis smooth scroll | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_lenis.png | pending: ships in the L5 follow-up PR |
| L5 | Lottie accents | frontend/src/components/visual/PulseLottie.tsx | L5 home showcase sections | l5_lottie.png | pending: ships in the L5 follow-up PR |
| L5 | AnimatePresence chat motion | frontend/src/components/chat/chat-workspace.tsx | L5 home showcase sections | l5_chat_motion.png | pending: ships in the L5 follow-up PR |
| L5 | Skeletons for live loading | frontend/src/components/spatial/LiveAppWindow.tsx | L5 home showcase sections | l5_skeletons.png | pending: ships in the L5 follow-up PR |
| L5 | Bronze and cyan tokens | frontend/src/app/globals.css | L5 home showcase sections | l5_tokens.png | pending: ships in the L5 follow-up PR |
| L5 | BoardUI grid | frontend/src/components/home-showcase.tsx | L5 home showcase sections | l5_board.png | pending: ships in the L5 follow-up PR |
| L6 | Chiron trials as the learning system | frontend/src/components/academy/AcademyCoach.tsx | L6 learn this app starts a trial | l6_learn.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Chat tool dock | frontend/src/components/tools/ToolDock.tsx | L6 learn this app starts a trial | l6_chat.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Studio tool dock | frontend/src/components/tools/ToolDock.tsx | L6 learn this app starts a trial | l6_studio.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Cinema tool dock | frontend/src/components/studio/cinema-studio.tsx | L6 learn this app starts a trial | l6_cinema.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Academy tool dock | frontend/src/app/academy/page.tsx | L6 learn this app starts a trial | l6_academy.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Guilds tool dock | frontend/src/app/academy/guilds/page.tsx | L6 learn this app starts a trial | l6_guilds.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Characters tool dock | frontend/src/app/characters/page.tsx | L6 learn this app starts a trial | l6_characters.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Commons tool dock | frontend/src/app/commons/page.tsx | L6 learn this app starts a trial | l6_commons.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Worlds tool dock | frontend/src/lib/worlds/dock.ts | L6 learn this app starts a trial | l6_worlds.png | pending: ships in the L6 follow-up PR |
| L6 | Trials in the Compute, Guard, and Tuner docks | frontend/src/components/reliability/ReliabilityDock.tsx | L6 learn this app starts a trial | l6_reliability.png | pending: ships in the L6 follow-up PR |
| L6 | Fifteen-app Chiron trial map | frontend/src/lib/tools/registry.ts | L6 learn this app starts a trial | l6_map.png | pending: ships in the L6 follow-up PR |
| L7 | Quality presets potato through ultra | frontend/src/lib/quality.ts | L7 quality query | l7_quality.png | pending: ships in the L7 follow-up PR |
| L7 | Keyboard, pointer, touch, and voice input | frontend/src/components/spatial/SpatialCanvas.tsx | L7 quality query | l7_input.png | pending: ships in the L7 follow-up PR |
| L7 | Reduced motion and a11y pass | frontend/src/components/spatial/SpatialCanvas.tsx | L7 quality query | l7_a11y.png | pending: ships in the L7 follow-up PR |
| L7 | Mobile spatial hub | frontend/src/components/spatial/SpatialCanvas.tsx | L7 quality query | l7_mobile.png | pending: ships in the L7 follow-up PR |
| L7 | FPS bench for the living hub | frontend/src/components/spatial/SpatialCanvas.tsx | L7 quality query | l7_fps.png | pending: ships in the L7 follow-up PR |
| L7 | Playwright scenarios for every later layer | frontend/e2e/layers/l2.spec.ts | L7 quality query | l7_e2e.png | pending: ships in the L7 follow-up PR |
