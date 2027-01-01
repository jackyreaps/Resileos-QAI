# Frontend agent notes

- Keep existing routes, Pages Functions, Stripe, auth, and proxy paths.
- Heavy shaders stay lazy, one active shader per view, with CSS fallbacks on phones and when reduced motion is on.
- Fumadocs belongs to PR #81. Do not add a second docs system here. `/docs` is a pointer page only.
- Remotion, Manim, and Blender previews should reuse PR #83 interfaces when that packet is merged. Until then, VideoRoom renders a native timeline.
- Optional transitions.dev skill: page changes can use the View Transitions helper in `lib/view-transition.ts`. Do not add `.mcp.json` unless the team asks for that MCP server.
- Whisper setup: `node scripts/setup-whisper.mjs` places same-origin `/wasm/stream.wasm` and `/models/base.en.q5_1.bin` when those files are available.
