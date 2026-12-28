/* Chat inspector rail, trial probes, hop pills, and proof paths. */
(function () {
  var remaining = 3;
  var stateStep = 0;

  function $(id) { return document.getElementById(id); }
  function signedIn() {
    var login = $("login-link");
    if (login && login.hidden) return true;
    var pill = $("user-pill");
    return !!(pill && !pill.hidden && pill.textContent);
  }
  function apiUrl() { return "/api/session/v1"; }

  function hopClass(status) {
    var s = String(status || "").toLowerCase();
    if (s === "accepted") return "accepted";
    if (s === "conflict") return "conflict";
    return "abstained";
  }
  function hopLabel(hop) {
    var status = String(hop.status || "").toUpperCase();
    if (status === "ACCEPTED" && hop.provenance === "LEARNED_STRUCTURAL") return "Structural match";
    if (status === "CONFLICT") return "Conflict";
    if (status === "SCAFFOLD" || status === "UNVERIFIED") return "Unchecked";
    if (status === "BLOCKED") return "Blocked";
    if (status === "ABSTAINED") return "Abstained";
    return hop.label || status;
  }

  function paintTrial() {
    var pill = $("trial-pill");
    if (!pill) return;
    if (signedIn()) {
      pill.hidden = true;
      return;
    }
    pill.hidden = false;
    pill.textContent = remaining + " free live probe" + (remaining === 1 ? "" : "s")
      + " remaining · Sign in to save your .rslz hub";
  }

  function pulseSnapshot() {
    var pill = $("snapshot-pill");
    if (!pill) return;
    pill.classList.add("pulse");
    setTimeout(function () { pill.classList.remove("pulse"); }, 1200);
  }

  function setMetric(id, value) {
    var el = $(id);
    if (el) el.textContent = value;
  }

  async function refreshMemory() {
    try {
      var hub = "anon";
      try { hub = localStorage.getItem("resileos_hub_id") || "anon"; } catch (err) { hub = "anon"; }
      var res = await fetch(apiUrl() + "/memory?hub_id=" + encodeURIComponent(hub), { credentials: "same-origin" });
      var data = await res.json().catch(function () { return {}; });
      var triples = data.triples || [];
      if (!triples.length && !signedIn()) {
        var demo = await fetch(apiUrl() + "/demo", { credentials: "same-origin" });
        var demoBody = await demo.json().catch(function () { return {}; });
        triples = demoBody.triples || [];
      }
      setMetric("inspect-facts", String(triples.length));
      var list = $("inspect-triples");
      if (list) {
        list.replaceChildren();
        triples.slice(0, 6).forEach(function (row) {
          var li = document.createElement("li");
          li.textContent = [row.subject, row.relation, row.obj].filter(Boolean).join(" · ");
          list.appendChild(li);
        });
        if (!triples.length) {
          var empty = document.createElement("li");
          empty.textContent = "No saved facts in this session yet.";
          list.appendChild(empty);
        }
      }
    } catch (err) {
      setMetric("inspect-facts", "—");
    }
  }

  async function refreshQuota() {
    var meter = $("quota-fill");
    var label = $("inspect-quota");
    try {
      var res = await fetch("/api/session/me", { credentials: "same-origin" });
      var data = await res.json().catch(function () { return {}; });
      if (!data.signed_in) {
        if (label) label.textContent = "Trial session";
        if (meter) meter.style.width = "18%";
        setMetric("inspect-hdrift", "Trial");
        return;
      }
      var usage = data.usage || {};
      var count = Number(usage.count != null ? usage.count : data.count);
      var quota = Number(usage.quota != null ? usage.quota : data.quota);
      if (label) {
        label.textContent = Number.isFinite(count) && Number.isFinite(quota)
          ? count + " / " + quota
          : "Signed-in session";
      }
      if (meter && Number.isFinite(count) && Number.isFinite(quota) && quota > 0) {
        meter.style.width = Math.max(4, Math.min(100, (count / quota) * 100)) + "%";
      }
      var credits = data.credits || {};
      setMetric("inspect-hdrift", String(credits.hdrift_escalations || 0) + " credit");
    } catch (err) {
      if (label) label.textContent = "Unavailable";
    }
  }

  async function refreshProbes() {
    try {
      var res = await fetch(apiUrl() + "/demo/crawl", { credentials: "same-origin" });
      if (res.ok) remaining = Number((await res.json()).remaining);
    } catch (err) { /* keep last known count */ }
    paintTrial();
    setMetric("inspect-probes", String(remaining));
  }

  function renderHops(target, hops) {
    if (!target || !hops || !hops.length) return;
    var wrap = document.createElement("div");
    wrap.className = "hero-trace-out";
    wrap.setAttribute("aria-label", "Hop audit");
    hops.forEach(function (hop) {
      var pill = document.createElement("div");
      pill.className = "hop-pill " + hopClass(hop.status);
      pill.textContent = "Hop " + hop.hop + ": " + hopLabel(hop);
      if (hop.source) {
        var src = document.createElement("span");
        src.className = "src";
        src.textContent = hop.source;
        pill.appendChild(src);
      }
      wrap.appendChild(pill);
    });
    target.appendChild(wrap);
  }

  function pathNodes(data) {
    var path = (data && (data.path || data.evidence)) || [];
    var nodes = [];
    path.forEach(function (row, index) {
      var s, r, o;
      if (Array.isArray(row)) { s = row[0]; r = row[1]; o = row[2]; }
      else { s = row.subject || row.s; r = row.relation || row.r; o = row.obj || row.o; }
      if (index === 0 && s) nodes.push({ kind: "node", text: String(s).replace(/^world:/, "") });
      if (r) nodes.push({ kind: "rel", text: String(r) });
      if (o) nodes.push({ kind: "node", text: String(o).replace(/^world:/, "") });
    });
    if (!nodes.length && data && data.subject && data.rows && data.rows.length) {
      nodes.push({ kind: "node", text: String(data.subject).replace(/^world:/, "") });
      if (data.relation || (data.action_taken && data.action_taken.relation)) {
        nodes.push({ kind: "rel", text: String(data.relation || data.action_taken.relation) });
      }
      nodes.push({ kind: "node", text: String(data.rows[0]).replace(/^world:/, "") });
    }
    return nodes;
  }

  function renderProof(bubble, data) {
    if (!bubble || bubble.querySelector(".proof-path")) return;
    var nodes = pathNodes(data);
    if (nodes.length < 2) return;
    var path = document.createElement("div");
    path.className = "proof-path";
    path.setAttribute("aria-label", "Stored path");
    nodes.forEach(function (node, index) {
      if (index) {
        var arrow = document.createElement("span");
        arrow.className = "proof-rel";
        arrow.textContent = "→";
        path.appendChild(arrow);
      }
      var el = document.createElement("span");
      el.className = node.kind === "rel" ? "proof-rel" : "proof-node";
      el.textContent = node.text;
      path.appendChild(el);
    });
    var reply = bubble.querySelector(".reply");
    if (reply) reply.after(path);
    else bubble.appendChild(path);
  }

  function showSaveCta(bubble) {
    if (!bubble || signedIn() || bubble.querySelector(".save-rslz-cta")) return;
    var a = document.createElement("a");
    a.className = "btn-text save-rslz-cta";
    a.href = "/login?next=/chat";
    a.textContent = "Sign in to save as .rslz";
    bubble.appendChild(a);
  }

  async function runProbe(url) {
    var bubble = typeof window.addMsg === "function" ? window.addMsg("bot") : null;
    if (bubble && typeof window.setTyping === "function") window.setTyping(bubble);
    try {
      var res = await fetch(apiUrl() + "/demo/crawl", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url })
      });
      var data = await res.json().catch(function () { return {}; });
      if (bubble) bubble.replaceChildren();
      if (res.status === 429) {
        remaining = 0;
        paintTrial();
        if (bubble) {
          var reply = document.createElement("div");
          reply.className = "reply";
          reply.textContent = "Today's 3 free live probes are used. Sign in to save your .rslz hub.";
          bubble.appendChild(reply);
          showSaveCta(bubble);
        }
        return;
      }
      remaining = typeof data.remaining === "number" ? data.remaining : remaining;
      paintTrial();
      setMetric("inspect-probes", String(remaining));
      stateStep += 1;
      setMetric("inspect-step", String(stateStep));
      if (bubble) {
        var text = document.createElement("div");
        text.className = "reply";
        text.textContent = data.detail || "Read-only probe finished. Nothing was stored.";
        bubble.appendChild(text);
        renderHops(bubble, data.hops || []);
        if (remaining <= 0) showSaveCta(bubble);
        else showSaveCta(bubble);
      }
    } catch (err) {
      if (bubble) {
        bubble.replaceChildren();
        var fail = document.createElement("div");
        fail.className = "reply";
        fail.textContent = "The live probe is unavailable. Try a starter question instead.";
        bubble.appendChild(fail);
      }
    }
  }

  function bindInspector() {
    var toggle = $("btn-inspect");
    var rail = $("inspect-rail");
    if (toggle && rail) {
      toggle.addEventListener("click", function () {
        var open = !rail.classList.contains("open");
        rail.classList.toggle("open", open);
        rail.hidden = false;
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }
    var exportBtn = $("inspect-export");
    if (exportBtn) {
      exportBtn.addEventListener("click", function () {
        if (signedIn()) {
          var live = $("btn-export-memory") || $("btn-save-memory");
          if (live) live.click();
        } else {
          var demo = $("btn-export-demo");
          if (demo) demo.click();
        }
        pulseSnapshot();
      });
    }
    var forkBtn = $("inspect-fork");
    if (forkBtn) {
      forkBtn.addEventListener("click", function () {
        if (!signedIn()) {
          location.href = "/login?next=/chat";
          return;
        }
        var live = $("btn-export-memory") || $("btn-save-memory");
        if (live) live.click();
        pulseSnapshot();
      });
    }
    var loadBtn = $("inspect-load");
    if (loadBtn) {
      loadBtn.addEventListener("click", function () {
        if (!signedIn()) {
          location.href = "/login?next=/chat";
          return;
        }
        var live = $("btn-load-memory") || $("btn-restore-memory");
        if (live) live.click();
      });
    }
    var form = $("chat-probe-form");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var input = $("chat-probe-url");
        var url = input ? String(input.value || "").trim() : "";
        if (url) runProbe(url);
      });
    }
  }

  function wrapReplies() {
    if (typeof window.renderReply === "function") {
      var previous = window.renderReply;
      window.renderReply = function (bubble, data, opts) {
        var result = previous(bubble, data, opts);
        renderProof(bubble, data || {});
        if (data && data.learn_feedback) {
          stateStep += 1;
          setMetric("inspect-step", String(stateStep));
          pulseSnapshot();
          refreshMemory();
        }
        return result;
      };
    }
  }

  function gateCreate() {
    ["btn-image", "btn-clip"].forEach(function (id) {
      var btn = $(id);
      if (!btn) return;
      btn.addEventListener("click", function (event) {
        if (signedIn()) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        var note = $("history-note");
        if (note) note.textContent = "Sign in to make a picture or a short clip.";
        location.href = "/login?next=/chat";
      }, true);
    });
  }

  function boot() {
    bindInspector();
    wrapReplies();
    gateCreate();
    paintTrial();
    refreshMemory();
    refreshQuota();
    refreshProbes();
    var params = new URLSearchParams(location.search);
    var probe = params.get("probe");
    if (probe) runProbe(probe);
    var restore = $("memory-input");
    if (restore) restore.addEventListener("change", function () { pulseSnapshot(); refreshMemory(); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
