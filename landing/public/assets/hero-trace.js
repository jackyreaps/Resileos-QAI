/* Homepage sandbox, world-status bar, and 3-probe launcher. */
(function () {
  var MODES = {
    crawl: {
      status: "UNVERIFIED",
      kind: "abstained",
      step: 1,
      copy: "Paste a public URL. The live probe reads one page and leaves unchecked claims in quarantine.",
      hex: "72 73 6c 7a  01 00 00 00  77 6f 72 6c 64 3a 64 65 6d 6f",
      nodes: ["crawl"],
      edges: []
    },
    derive: {
      status: "ACCEPTED",
      kind: "accepted",
      step: 2,
      copy: "Alice → works_at → Acme → located_in → Seattle. The demo hub follows only stored facts.",
      hex: "72 73 6c 7a  77 6f 72 6c 64 3a 61 6c 69 63 65  77 6f 72 6b 73 5f 61 74",
      nodes: ["alice", "acme", "seattle"],
      edges: ["e1", "e2"]
    },
    abstain: {
      status: "ABSTAINED",
      kind: "abstained",
      step: 3,
      copy: "Unobtainium has no saved boiling point. The answer stays empty.",
      hex: "72 73 6c 7a  61 62 73 74 61 69 6e  00 00 00 00",
      nodes: ["unknown"],
      edges: []
    }
  };

  function $(id) { return document.getElementById(id); }

  function setMode(name) {
    var mode = MODES[name] || MODES.derive;
    document.querySelectorAll(".trace-tab").forEach(function (tab) {
      var on = tab.getAttribute("data-trace") === name;
      tab.setAttribute("aria-selected", on ? "true" : "false");
    });
    document.querySelectorAll("[data-node]").forEach(function (node) {
      node.classList.toggle("is-on", mode.nodes.indexOf(node.getAttribute("data-node")) !== -1);
    });
    document.querySelectorAll("[data-edge]").forEach(function (edge) {
      edge.classList.toggle("is-on", mode.edges.indexOf(edge.getAttribute("data-edge")) !== -1);
    });
    var badge = $("trace-badge");
    if (badge) {
      badge.className = "status-pill " + mode.kind;
      badge.textContent = mode.status;
    }
    var step = $("trace-step");
    if (step) step.textContent = "state_step " + mode.step;
    var copy = $("trace-copy");
    if (copy) copy.textContent = mode.copy;
    var hex = $("rslz-hex");
    if (hex) hex.textContent = mode.hex;
  }

  function paintStatus(data, fallback) {
    var bar = $("world-status");
    if (!bar) return;
    bar.classList.toggle("is-fallback", !!fallback);
    var facts = $("world-facts");
    var truths = $("world-truths");
    var cycles = $("world-cycles");
    var latency = $("world-latency");
    var note = $("world-note");
    if (fallback || !data) {
      if (facts) facts.textContent = "—";
      if (truths) truths.textContent = "—";
      if (cycles) cycles.textContent = "—";
      if (latency) latency.textContent = "—";
      if (note) note.textContent = "Static preview · live counters unavailable";
      return;
    }
    if (facts) facts.textContent = String(data.facts);
    if (truths) truths.textContent = String(data.verified_truths);
    if (cycles) cycles.textContent = String(data.helical_cycle_count);
    if (latency) latency.textContent = String(data.latency_ms) + " ms";
    if (note) note.textContent = "Live read-only world:demo · in-process demo chain";
  }

  function paintProbes(remaining) {
    var el = $("probe-count");
    if (!el) return;
    if (typeof remaining !== "number") {
      el.textContent = "3 free probes";
      return;
    }
    el.textContent = remaining + " free probe" + (remaining === 1 ? "" : "s") + " remaining";
  }

  function renderHops(hops) {
    var box = $("hero-trace-out");
    if (!box) return;
    box.hidden = false;
    box.replaceChildren();
    (hops || []).forEach(function (hop) {
      var pill = document.createElement("div");
      var status = String(hop.status || "").toLowerCase();
      pill.className = "hop-pill " + (status === "accepted" ? "accepted" : status === "conflict" ? "conflict" : "abstained");
      pill.textContent = "Hop " + hop.hop + ": " + (hop.label || status);
      if (hop.source) {
        var src = document.createElement("span");
        src.className = "src";
        src.textContent = hop.source;
        pill.appendChild(src);
      }
      box.appendChild(pill);
    });
  }

  async function loadLive() {
    try {
      var statusRes = await fetch("/api/session/v1/demo/world-status", { credentials: "same-origin" });
      if (!statusRes.ok) throw new Error("status");
      paintStatus(await statusRes.json(), false);
    } catch (err) {
      paintStatus(null, true);
    }
    try {
      var probeRes = await fetch("/api/session/v1/demo/crawl", { credentials: "same-origin" });
      if (probeRes.ok) paintProbes((await probeRes.json()).remaining);
      else paintProbes(null);
    } catch (err) {
      paintProbes(null);
    }
  }

  async function runProbe(event) {
    event.preventDefault();
    var input = $("probe-url");
    var url = input ? String(input.value || "").trim() : "";
    if (!url) {
      location.href = "/chat";
      return;
    }
    var goChat = "/chat?probe=" + encodeURIComponent(url);
    try {
      var res = await fetch("/api/session/v1/demo/crawl", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url })
      });
      var data = await res.json().catch(function () { return {}; });
      if (res.status === 429) {
        paintProbes(0);
        location.href = goChat;
        return;
      }
      if (!res.ok) {
        location.href = goChat;
        return;
      }
      paintProbes(data.remaining);
      renderHops(data.hops);
      setMode("crawl");
      var badge = $("trace-badge");
      if (badge) {
        var st = String(data.status || "UNVERIFIED");
        badge.textContent = st;
        badge.className = "status-pill " + (st === "ACCEPTED" ? "accepted" : st === "CONFLICT" ? "conflict" : "abstained");
      }
    } catch (err) {
      location.href = goChat;
    }
  }

  document.querySelectorAll(".trace-tab").forEach(function (tab) {
    tab.addEventListener("click", function () { setMode(tab.getAttribute("data-trace")); });
  });
  var form = $("probe-form");
  if (form) form.addEventListener("submit", runProbe);
  var stage = $("rslz-stage");
  var exportBtn = $("export-rslz");
  if (stage && exportBtn) {
    exportBtn.addEventListener("mouseenter", function () { stage.classList.add("is-live"); });
    exportBtn.addEventListener("mouseleave", function () { stage.classList.remove("is-live"); });
    exportBtn.addEventListener("focus", function () { stage.classList.add("is-live"); });
    exportBtn.addEventListener("blur", function () { stage.classList.remove("is-live"); });
  }
  setMode("derive");
  loadLive();
})();
