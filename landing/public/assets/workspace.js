/* 3-pane Frontier workspace: hub rail, templates, inspector tabs, shortcuts. */
(function () {
  var state = {
    hub: "world:demo",
    templateId: "",
    templates: [],
    triples: [],
    snapshotBytes: null,
    lastReply: null
  };

  function $(id) { return document.getElementById(id); }
  function apiUrl() { return "/api/session/v1"; }
  function hubId() {
    try { return localStorage.getItem("resileos_hub_id") || "anon"; }
    catch (err) { return "anon"; }
  }
  function signedIn() {
    var login = $("login-link");
    if (login && login.hidden) return true;
    var pill = $("user-pill");
    return !!(pill && !pill.hidden && pill.textContent);
  }
  function csrfHeaders(json) {
    var out = {};
    if (json) out["Content-Type"] = "application/json";
    var csrf = window.csrfToken || "";
    if (csrf) out["X-CSRF-Token"] = csrf;
    return out;
  }
  function note(text) {
    var el = $("history-note");
    if (el) el.textContent = text;
  }
  function shortHash(value) {
    var text = String(value || "");
    return text ? text.slice(0, 10) : "";
  }
  function isTypingTarget(el) {
    if (!el) return false;
    var tag = String(el.tagName || "").toLowerCase();
    return tag === "input" || tag === "textarea" || tag === "select" || el.isContentEditable;
  }

  function setHubRail(open) {
    var rail = $("hub-rail");
    var scrim = $("hub-scrim");
    var btn = $("btn-hubs");
    if (!rail) return;
    rail.classList.toggle("open", open);
    rail.classList.toggle("collapsed", !open);
    if (scrim) scrim.hidden = !open || window.innerWidth > 980;
    if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  function setInspect(open) {
    var rail = $("inspect-rail");
    var btn = $("btn-inspect");
    if (!rail) return;
    rail.classList.toggle("open", open);
    rail.hidden = false;
    if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  function closeOverlays() {
    var cmdk = $("cmdk");
    if (cmdk && !cmdk.hidden) {
      cmdk.hidden = true;
      return;
    }
    if (window.innerWidth <= 980) {
      setHubRail(false);
      setInspect(false);
    }
    var history = $("history-panel");
    if (history && history.classList.contains("open") && typeof window.toggleHistory === "function") {
      window.toggleHistory();
    }
  }

  function paintHealth(meta) {
    var box = $("hub-health");
    if (!box) return;
    var facts = meta && meta.triple_count != null ? meta.triple_count : (meta && meta.facts);
    var step = meta && (meta.state_step != null ? meta.state_step : meta.steps);
    var hash = meta && (meta.checkpoint_hash || meta.fingerprint);
    var derived = meta && meta.consolidation && meta.consolidation.summary;
    if (facts == null && step == null && !hash && !derived) {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    if ($("hub-health-facts")) $("hub-health-facts").textContent = facts != null ? facts + " facts" : "";
    if ($("hub-health-step")) $("hub-health-step").textContent = step != null ? "step " + step : "";
    if ($("hub-health-hash")) $("hub-health-hash").textContent = hash ? shortHash(hash) : "";
    if ($("hub-health-derived")) $("hub-health-derived").textContent = derived || "";
    if ($("inspect-facts") && facts != null) $("inspect-facts").textContent = String(facts);
    if ($("inspect-step") && step != null) $("inspect-step").textContent = String(step);
    if ($("inspect-snapshot-size")) {
      $("inspect-snapshot-size").textContent = meta && meta.snapshot_bytes != null
        ? meta.snapshot_bytes + " B"
        : "—";
    }
    state.snapshotBytes = meta && meta.snapshot_bytes != null ? meta.snapshot_bytes : null;
  }

  function paintTriples(rows, query) {
    state.triples = rows || [];
    var list = $("inspect-triples");
    if (!list) return;
    var needle = String(query || ($("inspect-search") && $("inspect-search").value) || "").toLowerCase();
    list.replaceChildren();
    var shown = 0;
    state.triples.forEach(function (row) {
      var line = [row.subject, row.relation, row.obj].filter(Boolean).join(" · ");
      if (needle && line.toLowerCase().indexOf(needle) === -1) return;
      var li = document.createElement("li");
      li.textContent = line.replace(/world:/g, "");
      list.appendChild(li);
      shown += 1;
    });
    if (!shown) {
      var empty = document.createElement("li");
      empty.textContent = "No saved facts in this hub yet.";
      list.appendChild(empty);
    }
  }

  function paintHubSwitch() {
    var root = $("hub-switch");
    if (!root) return;
    root.replaceChildren();
    var options = [{ id: "world:demo", label: "world:demo · read-only", templateId: "" }];
    if (signedIn()) options.unshift({ id: "user:" + hubId(), label: "Your hub", templateId: "" });
    state.templates.forEach(function (tpl) {
      options.push({ id: tpl.hub_id, label: tpl.title, templateId: tpl.id });
    });
    options.forEach(function (opt) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "hub-option" + ((opt.templateId || opt.id) === (state.templateId || state.hub) || opt.id === state.hub ? " is-active" : "");
      btn.setAttribute("role", "option");
      btn.textContent = opt.label;
      btn.addEventListener("click", function () { selectHub(opt); });
      root.appendChild(btn);
    });
  }

  function paintTemplates() {
    var root = $("hub-templates");
    if (!root) return;
    root.replaceChildren();
    var title = document.createElement("h3");
    title.textContent = "Starter templates";
    root.appendChild(title);
    state.templates.forEach(function (tpl) {
      var card = document.createElement("button");
      card.type = "button";
      card.className = "template-card" + (state.templateId === tpl.id ? " is-active" : "");
      card.innerHTML = "";
      var name = document.createElement("strong");
      name.textContent = tpl.title;
      var meta = document.createElement("span");
      var bits = [];
      if (tpl.triple_count != null) bits.push(tpl.triple_count + " facts");
      if (tpl.snapshot_bytes != null) bits.push(tpl.snapshot_bytes + " B");
      meta.textContent = bits.join(" · ");
      card.appendChild(name);
      card.appendChild(meta);
      card.addEventListener("click", function () {
        selectHub({ id: tpl.hub_id, label: tpl.title, templateId: tpl.id });
      });
      root.appendChild(card);
    });
  }

  async function loadTemplates() {
    try {
      var res = await fetch(apiUrl() + "/demo/templates", { credentials: "same-origin" });
      var data = await res.json().catch(function () { return {}; });
      state.templates = data.templates || [];
    } catch (err) {
      state.templates = [];
    }
    paintHubSwitch();
    paintTemplates();
  }

  async function selectHub(opt) {
    state.hub = opt.id;
    state.templateId = opt.templateId || "";
    paintHubSwitch();
    paintTemplates();
    if (state.templateId) {
      try {
        var res = await fetch(apiUrl() + "/demo/templates/" + encodeURIComponent(state.templateId), { credentials: "same-origin" });
        var data = await res.json().catch(function () { return {}; });
        paintHealth(data);
        paintTriples(data.triples || []);
        paintGraph(data.consolidation && data.consolidation.derived);
        paintTimeline(data.timeline || []);
        var starters = $("starter-chips");
        if (starters && data.starters) {
          starters.querySelectorAll("[data-starter]").forEach(function (btn, index) {
            if (data.starters[index]) {
              btn.dataset.starter = data.starters[index].prompt;
              btn.textContent = data.starters[index].prompt;
            }
          });
        }
      } catch (err) {
        note("That starter template could not be loaded.");
      }
      return;
    }
    if (state.hub === "world:demo") {
      try {
        var demo = await fetch(apiUrl() + "/demo", { credentials: "same-origin" });
        var body = await demo.json().catch(function () { return {}; });
        paintHealth({
          triple_count: body.facts,
          facts: body.facts,
          state_step: body.facts,
          checkpoint_hash: body.fingerprint,
          fingerprint: body.fingerprint
        });
        paintTriples(body.triples || []);
      } catch (err) { /* demo telemetry is optional */ }
      return;
    }
    try {
      var mem = await fetch(apiUrl() + "/memory?hub_id=" + encodeURIComponent(hubId()), { credentials: "same-origin" });
      var ledger = await mem.json().catch(function () { return {}; });
      paintHealth({
        triple_count: (ledger.triples || []).length,
        state_step: (ledger.triples || []).length
      });
      paintTriples(ledger.triples || []);
    } catch (err) { /* memory is optional */ }
  }

  function paintTimeline(rows) {
    var track = $("checkpoint-track");
    if (!track || !rows || !rows.length) return;
    track.replaceChildren();
    rows.forEach(function (row, index) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "checkpoint-step" + (index === rows.length - 1 ? " is-tip" : "");
      var strong = document.createElement("strong");
      strong.textContent = "state_step " + row.state_step;
      var span = document.createElement("span");
      span.textContent = shortHash(row.checkpoint_hash);
      btn.appendChild(strong);
      btn.appendChild(span);
      track.appendChild(btn);
    });
  }

  function paintGraph(derived) {
    var pane = $("inspect-graph");
    if (!pane) return;
    pane.replaceChildren();
    var rows = derived || [];
    if (!rows.length && state.lastReply) {
      var path = state.lastReply.path || state.lastReply.evidence || [];
      path.forEach(function (row) {
        var line = Array.isArray(row) ? row.join(" · ") : [row.subject, row.relation, row.obj].filter(Boolean).join(" · ");
        var p = document.createElement("p");
        p.className = "micro";
        p.textContent = String(line).replace(/world:/g, "");
        pane.appendChild(p);
      });
      if (path.length) return;
    }
    if (!rows.length) {
      var empty = document.createElement("p");
      empty.className = "micro";
      empty.textContent = "Ask a multi-hop question or open a proof to preview the path here.";
      pane.appendChild(empty);
      return;
    }
    rows.slice(0, 12).forEach(function (row) {
      var p = document.createElement("p");
      p.className = "micro";
      p.textContent = [row.start, (row.via || []).join(" → "), row.end].filter(Boolean).join(" · ").replace(/world:/g, "");
      pane.appendChild(p);
    });
  }

  function paintInspectTrace(bubble, data, opts) {
    if (!bubble || bubble.querySelector(".inspect-hops")) return;
    var assist = (data && data.assist) || {};
    var path = (data && (data.path || data.evidence || assist.path)) || [];
    var hops = (data && (data.hops || assist.hops)) || [];
    var trail = assist.trail || [];
    var latency = opts && typeof opts.ms === "number" ? Math.round(opts.ms) : null;
    var hopCount = hops.length || path.length || 0;
    if (!path.length && assist.path) path = assist.path;
    if (!hopCount && !trail.length && latency == null && !(data && data.audit)) return;
    var fold = document.createElement("details");
    fold.className = "inspect-hops";
    var summary = document.createElement("summary");
    var bits = ["Inspect Hops & Proof"];
    if (hopCount) bits.push(hopCount + " hop" + (hopCount === 1 ? "" : "s"));
    if (latency != null) bits.push(latency + " ms");
    summary.textContent = bits.join(" · ");
    fold.appendChild(summary);
    trail.forEach(function (step) {
      var p = document.createElement("p");
      p.className = "micro";
      p.textContent = step.label || step.step || "";
      fold.appendChild(p);
    });
    ["Store", "Derive", "Abstain"].forEach(function (label) {
      var p = document.createElement("p");
      p.className = "micro";
      p.textContent = label;
      fold.appendChild(p);
    });
    (hops.length ? hops : path).forEach(function (hop, index) {
      var row = document.createElement("div");
      row.className = "hop-pill " + String((hop && hop.status) || (data && data.status) || "").toLowerCase();
      var provenance = (hop && hop.provenance) || (data && data.audit && data.audit.provenance) || "";
      var label = Array.isArray(hop)
        ? hop.join(" · ")
        : [hop.subject, hop.relation, hop.obj || hop.value].filter(Boolean).join(" · ") || ("Hop " + (index + 1));
      row.textContent = label.replace(/world:/g, "") + (provenance ? " · " + provenance : "");
      fold.appendChild(row);
    });
    bubble.appendChild(fold);
  }

  function paintProposals(bubble, data) {
    if (!bubble) return;
    var proposals = (data && (data.learned_proposals || data.proposed_triples))
      || (data && data.assist && (data.assist.learned_proposals || data.assist.proposed_triples))
      || [];
    if (!proposals.length || bubble.querySelector(".proposal-pills")) return;
    var wrap = document.createElement("div");
    wrap.className = "proposal-pills";
    proposals.forEach(function (row) {
      var pill = document.createElement("div");
      pill.className = "learn-proposal";
      var label = document.createElement("span");
      label.className = "chip " + (row.confirm_allowed ? "needs-confirm" : "learned");
      label.textContent = (row.pill || "+ Learned") + " · " + [row.subject, row.relation, row.obj].filter(Boolean).join(" ");
      pill.appendChild(label);
      if (row.provenance) {
        var badge = document.createElement("span");
        badge.className = "conflict-badge";
        badge.textContent = row.provenance;
        pill.appendChild(badge);
      }
      if (row.confirm_allowed && signedIn()) {
        ["Confirm", "Edit", "Undo"].forEach(function (name) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "toolbar-btn";
          btn.textContent = name;
          btn.addEventListener("click", function () { handleProposal(name, row, pill); });
          pill.appendChild(btn);
        });
      } else {
        var cta = document.createElement("a");
        cta.href = "/login?next=/chat";
        cta.className = "btn-text";
        cta.textContent = "Sign in to save this proposal";
        pill.appendChild(cta);
      }
      wrap.appendChild(pill);
    });
    bubble.appendChild(wrap);
  }

  async function handleProposal(action, row, pill) {
    if (!signedIn()) {
      location.href = "/login?next=/chat";
      return;
    }
    if (action === "Undo") {
      if (pill) pill.remove();
      return;
    }
    var obj = row.obj;
    if (action === "Edit") {
      var next = window.prompt("Edit this proposed fact", row.obj || "");
      if (next == null) return;
      obj = String(next).trim();
      if (!obj) return;
    }
    try {
      var res = await fetch(apiUrl() + "/memory/confirm", {
        method: "POST",
        credentials: "same-origin",
        headers: csrfHeaders(true),
        body: JSON.stringify({
          hub_id: hubId(),
          relation: row.relation,
          obj: obj,
          subject: row.subject
        })
      });
      note(res.ok ? "Saved after you confirmed." : "Could not save that proposal.");
      if (res.ok && pill) {
        var chip = pill.querySelector(".chip");
        if (chip) { chip.className = "chip learned"; chip.textContent = "+ Learned"; }
      }
    } catch (err) {
      note("The backend is temporarily unavailable. Try again in a moment.");
    }
  }

  function bindTabs() {
    var tabs = [
      ["inspect-tab-memory", "inspect-pane-memory"],
      ["inspect-tab-graph", "inspect-pane-graph"],
      ["inspect-tab-studio", "inspect-pane-studio"]
    ];
    tabs.forEach(function (pair) {
      var btn = $(pair[0]);
      if (!btn) return;
      btn.addEventListener("click", function () {
        tabs.forEach(function (other) {
          var tab = $(other[0]);
          var pane = $(other[1]);
          var on = other[0] === pair[0];
          if (tab) tab.setAttribute("aria-selected", on ? "true" : "false");
          if (pane) pane.hidden = !on;
        });
      });
    });
  }

  async function exportActive() {
    if (state.templateId) {
      var res = await fetch(apiUrl() + "/demo/templates/" + encodeURIComponent(state.templateId) + "/export", { credentials: "same-origin" });
      if (!res.ok) { note("Could not export that template."); return; }
      var blob = await res.blob();
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = state.templateId + ".rslz";
      a.click();
      URL.revokeObjectURL(url);
      return;
    }
    var btn = signedIn() ? ($("btn-export-memory") || $("btn-save-memory")) : $("btn-export-demo");
    if (btn) btn.click();
  }

  async function forkOrBranch() {
    if (!signedIn()) {
      location.href = "/login?next=/chat";
      return;
    }
    if (state.templateId) {
      var res = await fetch(apiUrl() + "/demo/templates/" + encodeURIComponent(state.templateId) + "/fork", {
        method: "POST",
        credentials: "same-origin",
        headers: csrfHeaders(true),
        body: JSON.stringify({ hub_id: hubId() })
      });
      note(res.ok ? "Forked the starter template into your hub." : "Could not fork that template.");
      if (res.ok) selectHub({ id: "user:" + hubId(), label: "Your hub", templateId: "" });
      return;
    }
    try {
      var timeline = await fetch(apiUrl() + (state.hub === "world:demo" ? "/demo/timeline" : "/state/timeline"), { credentials: "same-origin" });
      var body = await timeline.json().catch(function () { return {}; });
      var tip = body.tip || body.checkpoint_hash || "";
      var fork = await fetch(apiUrl() + "/state/fork", {
        method: "POST",
        credentials: "same-origin",
        headers: csrfHeaders(true),
        body: JSON.stringify({ checkpoint_hash: tip })
      });
      note(fork.ok ? "Opened a new branch from the current checkpoint." : "Could not open a new branch.");
    } catch (err) {
      note("Could not open a new branch.");
    }
  }

  function bindChrome() {
    var hubsBtn = $("btn-hubs");
    if (hubsBtn) hubsBtn.addEventListener("click", function () {
      var rail = $("hub-rail");
      setHubRail(!(rail && rail.classList.contains("open") && !rail.classList.contains("collapsed")));
    });
    var hide = $("btn-hub-rail");
    if (hide) hide.addEventListener("click", function () { setHubRail(false); });
    var scrim = $("hub-scrim");
    if (scrim) scrim.addEventListener("click", function () { setHubRail(false); });
    var exportBtn = $("hub-export");
    if (exportBtn) exportBtn.addEventListener("click", exportActive);
    var importBtn = $("hub-import");
    if (importBtn) importBtn.addEventListener("click", function () {
      if (!signedIn()) { location.href = "/login?next=/chat"; return; }
      var input = $("memory-input") || $("btn-load-memory");
      if (input && input.click) input.click();
    });
    var branchBtn = $("hub-branch");
    if (branchBtn) branchBtn.addEventListener("click", forkOrBranch);
    var search = $("inspect-search");
    if (search) search.addEventListener("input", function () { paintTriples(state.triples, search.value); });
    document.addEventListener("keydown", function (event) {
      var key = String(event.key || "");
      var lower = key.toLowerCase();
      if (key === "Escape") {
        closeOverlays();
        return;
      }
      if ((event.metaKey || event.ctrlKey) && lower === "k") return;
      if (isTypingTarget(event.target) && !(event.metaKey || event.ctrlKey)) return;
      if ((event.metaKey || event.ctrlKey) && lower === "b") {
        event.preventDefault();
        var rail = $("hub-rail");
        var open = !(rail && rail.classList.contains("open") && !rail.classList.contains("collapsed"));
        setHubRail(open);
      }
      if ((event.metaKey || event.ctrlKey) && lower === "i") {
        event.preventDefault();
        var inspect = $("inspect-rail");
        setInspect(!(inspect && inspect.classList.contains("open")));
      }
    });
  }

  function wrapReplies() {
    if (typeof window.renderReply !== "function") return;
    var previous = window.renderReply;
    window.renderReply = function (bubble, data, opts) {
      var result = previous(bubble, data, opts);
      state.lastReply = data || {};
      paintInspectTrace(bubble, data || {}, opts || {});
      paintProposals(bubble, data || {});
      paintGraph([]);
      return result;
    };
  }

  function boot() {
    bindChrome();
    bindTabs();
    wrapReplies();
    setHubRail(window.innerWidth > 980);
    setInspect(window.innerWidth > 980);
    var history = $("history-panel");
    if (history) history.classList.remove("open");
    loadTemplates().then(function () {
      selectHub({ id: "world:demo", label: "world:demo · read-only", templateId: "" });
    });
  }

  window.ResileosWorkspace = {
    templateId: function () { return state.templateId; },
    isDemoHub: function () { return !state.templateId && state.hub === "world:demo"; },
    selectTemplate: function (id) {
      var tpl = state.templates.filter(function (row) { return row.id === id; })[0];
      if (tpl) selectHub({ id: tpl.hub_id, label: tpl.title, templateId: tpl.id });
    }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
