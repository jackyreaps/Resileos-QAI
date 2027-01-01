"""Studio cinema page. Timeline, queue, mix, and preview on one surface."""
from __future__ import annotations

CINEMA_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Studio cinema</title>
<link rel="stylesheet" href="/assets/fonts/fonts.css">
<link rel="stylesheet" href="/assets/site.css">
<style>
  main.cinema { max-width: 1080px; margin: 0 auto; padding: 24px 16px 48px; display: grid; gap: 16px; }
  .grid { display: grid; gap: 16px; grid-template-columns: 1.4fr 1fr; }
  @media (max-width: 800px) { .grid { grid-template-columns: 1fr; } }
  .card { background: var(--surface, #101623); border: 1px solid var(--border, #243049); border-radius: 16px; padding: 16px; }
  h1, h2 { margin: 0 0 8px; }
  .muted { color: var(--muted, #8b97b0); }
  .row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
  button { font: inherit; padding: 8px 12px; border-radius: 10px; border: 0; background: #38bdf8; color: #041018; cursor: pointer; }
  input, textarea { width: 100%; font: inherit; padding: 8px; }
  .timeline { display: flex; gap: 8px; overflow-x: auto; }
  .beat { min-width: 120px; background: #182033; border-radius: 12px; padding: 8px; }
  .beat img { width: 100%; border-radius: 8px; image-rendering: pixelated; }
  progress { width: 100%; }
  label { display: block; font-size: 0.85rem; margin: 8px 0 4px; }
</style>
</head>
<body>
<main class="cinema">
  <header>
    <h1>Studio cinema</h1>
    <p class="muted">Builds a four-beat sequence from hashes, paints frames, edits, then mixes voice, effects, and music. Missing FFmpeg, Manim, Remotion, or a GPU is labeled. Nothing is faked.</p>
  </header>
  <section class="card">
    <h2>Brief</h2>
    <label for="prompt">What should the sequence say?</label>
    <textarea id="prompt">A verified cinema beat.</textarea>
    <label for="soul">Soul / character</label>
    <input id="soul" value="soul:local">
    <div class="row"><button id="build" type="button">Make cinema sequence</button></div>
    <p id="status" class="muted"></p>
  </section>
  <div class="grid">
    <section class="card">
      <h2>Preview</h2>
      <video id="player" controls playsinline style="width:100%; background:#000; border-radius:12px;"></video>
      <audio id="mix" controls style="width:100%; margin-top:8px;"></audio>
    </section>
    <section class="card">
      <h2>Render queue</h2>
      <div id="queue" class="muted">No jobs yet.</div>
    </section>
  </div>
  <section class="card">
    <h2>Timeline</h2>
    <div id="timeline" class="timeline"></div>
  </section>
  <section class="card">
    <h2>Mix</h2>
    <p class="muted">Voice −6 dB, effects −12 dB, music −20 dB and ducked under voice. Priority: voice, then effects, then music.</p>
    <pre id="mix-plan" class="muted"></pre>
    <pre id="evidence" class="muted"></pre>
  </section>
</main>
<script>
async function refreshQueue() {
  const res = await fetch("/api/v1/studio/cinema/queue");
  const data = await res.json();
  const jobs = data.jobs || [];
  document.getElementById("queue").innerHTML = jobs.length ? jobs.map(job =>
    `<div><strong>${job.id}</strong> ${job.status} · ${job.label}<progress max="100" value="${job.progress || 0}"></progress></div>`
  ).join("") : "No jobs yet.";
}
document.getElementById("build").onclick = async () => {
  const status = document.getElementById("status");
  status.textContent = "Building…";
  const res = await fetch("/api/v1/studio/cinema", {
    method: "POST",
    headers: {"content-type": "application/json"},
    body: JSON.stringify({
      prompt: document.getElementById("prompt").value,
      voice_text: document.getElementById("prompt").value,
      soul_id: document.getElementById("soul").value,
      character_anchor: document.getElementById("soul").value,
      residual_hash: "resid:studio-cinema"
    })
  });
  const data = await res.json();
  if (!res.ok || data.status !== "OK") {
    status.textContent = data.reason || data.detail || "Nothing was made.";
    return;
  }
  status.textContent = data.label + " · cost " + data.cost + " steps";
  const timeline = document.getElementById("timeline");
  timeline.innerHTML = (data.scenes || []).map(scene =>
    `<div class="beat"><img alt="${scene.id}" src="/api/v1/studio/cinema/frame/${data.artifact_id}/${scene.id}"><div>${scene.id}</div></div>`
  ).join("");
  document.getElementById("player").src = "/api/v1/studio/cinema/preview/" + data.artifact_id;
  document.getElementById("mix").src = "/api/v1/studio/cinema/mix/" + data.artifact_id;
  document.getElementById("mix-plan").textContent = JSON.stringify(data.mix, null, 2);
  document.getElementById("evidence").textContent = JSON.stringify(data.evidence, null, 2);
  refreshQueue();
};
refreshQueue();
</script>
</body>
</html>
"""
