/* Split-conflict card, checkpoint scrubber, Cmd+K prefix recall, and proof share. */
(function () {
  var prefixIndex = [];
  var prefixReadyAt = 0;
  var fallbackTimer = 0;
  var lastReply = null;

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
  function replyData(data) {
    var d = data || {};
    var assist = d.assist || {};
    return {
      status: String(d.status || assist.status || "").toUpperCase(),
      claims: d.claims || assist.claims || (d.conflict && d.conflict.claims) || [],
      conflict: d.conflict || assist.conflict || null,
      query: d.query || assist.query || "",
      checkpoint_hash: d.checkpoint_hash || assist.checkpoint_hash || "",
      hub_id: d.hub_id || assist.hub_id || "",
      demo: !!(d.demo || assist.demo),
      rows: d.rows || [],
      path: d.path || d.evidence || [],
      subject: d.subject || "",
      relation: d.relation || (d.action_taken && d.action_taken.relation) || ""
    };
  }

  function paintConflict(bubble, data) {
    if (!bubble || bubble.querySelector(".conflict-card")) return;
    var info = replyData(data);
    if (info.status !== "CONFLICT" && String((data && data.status) || "").toLowerCase() !== "conflict") return;
    var claims = info.claims;
    if (!claims.length && info.rows && info.rows.length >= 2) {
      claims = info.rows.slice(0, 2).map(function (row, index) {
        var obj = typeof row === "string" ? row : (row.obj || row.o || "");
        return { side: index ? "right" : "left", obj: obj, label: String(obj).replace(/^world:/, ""), relation: info.relation, subject: info.subject };
      });
    }
    if (claims.length < 2) return;
    var card = document.createElement("div");
    card.className = "conflict-card";
    card.setAttribute("role", "group");
    card.setAttribute("aria-label", "Competing claims");
    claims.slice(0, 2).forEach(function (claim, index) {
      var col = document.createElement("div");
      col.className = "conflict-claim";
      var title = document.createElement("h3");
      title.textContent = claim.label || String(claim.obj || "").replace(/^world:/, "") || (index ? "Right claim" : "Left claim");
      var meta = document.createElement("p");
      meta.className = "conflict-meta";
      var dates = [claim.valid_from, claim.valid_to].filter(Boolean).join(" → ") || "undated";
      meta.textContent = dates;
      var badge = document.createElement("span");
      badge.className = "conflict-badge";
      badge.textContent = (claim.provenance || "LEARNED_STRUCTURAL") + " · " + (claim.source || claim.subject || "saved fact");
      col.appendChild(title);
      col.appendChild(meta);
      col.appendChild(badge);
      card.appendChild(col);
    });
    var actions = document.createElement("div");
    actions.className = "conflict-actions";
    var userHub = signedIn() && !info.demo && String(info.hub_id || "").indexOf("world:") !== 0;
    if (userHub) {
      [
        ["Accept Left", "accept_left"],
        ["Accept Right", "accept_right"],
        ["Keep Both Date-Scoped", "keep_both"],
        ["Quarantine", "quarantine"]
      ].forEach(function (pair) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "toolbar-btn";
        btn.textContent = pair[0];
        btn.addEventListener("click", function () { resolveConflict(pair[1], claims, info, bubble); });
        actions.appendChild(btn);
      });
    } else {
      var cta = document.createElement("a");
      cta.className = "btn-text";
      cta.href = "/login?next=/chat";
      cta.textContent = signedIn()
        ? "Demo facts stay read-only. Sign in to resolve in your hub."
        : "Sign in to resolve in your hub";
      actions.appendChild(cta);
    }
    card.appendChild(actions);
    bubble.appendChild(card);
    if (card.scrollIntoView) card.scrollIntoView({ block: "nearest" });
  }

  async function resolveConflict(action, claims, info, bubble) {
    try {
      var res = await fetch(apiUrl() + "/memory/resolve", {
        method: "POST",
        credentials: "same-origin",
        headers: csrfHeaders(true),
        body: JSON.stringify({
          hub_id: hubId(),
          action: action,
          subject: "user:" + hubId(),
          relation: claims[0].relation || info.relation,
          left_obj: claims[0].obj,
          right_obj: claims[1].obj
        })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok) {
        note((data.detail && data.detail.detail) || data.detail || "Could not resolve that conflict.");
        return;
      }
      note("Conflict resolved in your hub.");
      if (bubble) {
        var done = document.createElement("p");
        done.className = "micro";
        done.textContent = "Resolved in your hub.";
        bubble.appendChild(done);
      }
      preloadIndex();
    } catch (err) {
      note("The backend is temporarily unavailable. Try again in a moment.");
    }
  }

  function paintShare(bubble, data) {
    if (!bubble || bubble.querySelector(".share-proof-btn")) return;
    var info = replyData(data);
    if (!info.status && !(data && (data.reply_text || data.value))) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "toolbar-btn share-proof-btn";
    btn.textContent = "Share Verified Proof";
    btn.addEventListener("click", function () { shareProof(info, data); });
    bubble.appendChild(btn);
  }

  async function shareProof(info, raw) {
    var query = info.query || (lastReply && lastReply.query) || "";
    if (!query) {
      note("Ask a question first, then share its proof.");
      return;
    }
    try {
      var res = await fetch(apiUrl() + "/proof/share", {
        method: "POST",
        credentials: "same-origin",
        headers: csrfHeaders(true),
        body: JSON.stringify({ share: true, query: query, hub_id: hubId(), demo: !!info.demo })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok || !data.receipt) {
        note("Could not share that proof.");
        return;
      }
      var packed = btoa(unescape(encodeURIComponent(JSON.stringify(data.receipt))));
      location.href = "/proof?receipt=" + encodeURIComponent(packed);
    } catch (err) {
      note("The backend is temporarily unavailable. Try again in a moment.");
    }
  }

  function renderTimeline(rows, tip) {
    var track = $("checkpoint-track");
    var hover = $("checkpoint-hover");
    if (!track) return;
    track.replaceChildren();
    (rows || []).forEach(function (row, index) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "checkpoint-step" + (row.checkpoint_hash === tip || index === rows.length - 1 ? " is-tip" : "");
      btn.setAttribute("role", "listitem");
      var step = document.createElement("strong");
      step.textContent = "state_step " + row.state_step;
      var hash = document.createElement("span");
      hash.textContent = String(row.checkpoint_hash || "").slice(0, 12);
      btn.appendChild(step);
      btn.appendChild(hash);
      btn.addEventListener("mouseenter", function () {
        if (!hover) return;
        hover.hidden = false;
        hover.textContent = (row.summary || "checkpoint") + " · " + (row.checkpoint_hash || "");
      });
      btn.addEventListener("mouseleave", function () {
        if (hover) hover.hidden = true;
      });
      btn.addEventListener("click", function () { forkCheckpoint(row); });
      track.appendChild(btn);
    });
  }

  async function loadTimeline() {
    try {
      if (window.ResileosWorkspace && window.ResileosWorkspace.templateId && window.ResileosWorkspace.templateId()) {
        return;
      }
      if (signedIn()) {
        var res = await fetch(apiUrl() + "/state/timeline", { credentials: "same-origin" });
        if (res.ok) {
          var data = await res.json();
          renderTimeline(data.checkpoints || [], data.tip);
          return;
        }
      }
      var demo = await fetch(apiUrl() + "/demo/timeline", { credentials: "same-origin" });
      var body = await demo.json().catch(function () { return {}; });
      renderTimeline(body.checkpoints || [], body.tip);
    } catch (err) {
      renderTimeline([], "");
    }
  }

  async function forkCheckpoint(row) {
    if (!signedIn()) {
      var demo = $("btn-export-demo");
      if (demo) demo.click();
      note("Exported a .rslz snapshot from that demo checkpoint. The demo chain stays intact.");
      return;
    }
    var choice = window.confirm("Fork from this checkpoint? OK exports a .rslz snapshot. Cancel branches your hub without rewriting history.");
    try {
      if (choice) {
        var exported = await fetch(apiUrl() + "/state/fork", {
          method: "POST",
          credentials: "same-origin",
          headers: csrfHeaders(true),
          body: JSON.stringify({ checkpoint_hash: row.checkpoint_hash, action: "export" })
        });
        if (!exported.ok) {
          note("Could not export that checkpoint.");
          return;
        }
        var blob = await exported.blob();
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = "fork.rslz";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
        note("Forked .rslz snapshot saved. History was not rewritten.");
      } else {
        var branched = await fetch(apiUrl() + "/state/fork", {
          method: "POST",
          credentials: "same-origin",
          headers: csrfHeaders(true),
          body: JSON.stringify({ checkpoint_hash: row.checkpoint_hash, action: "branch" })
        });
        if (!branched.ok) {
          note("Could not branch from that checkpoint.");
          return;
        }
        note("Branched from that checkpoint. Earlier hashes stay in the chain.");
        loadTimeline();
      }
    } catch (err) {
      note("The backend is temporarily unavailable. Try again in a moment.");
    }
  }

  function indexRows(rows) {
    return (rows || []).map(function (row) {
      var text = [row.subject, row.relation, row.obj].filter(Boolean).join(" ");
      return {
        text: text,
        plain: text.replace(/world:/g, "").replace(/user:/g, "").toLowerCase(),
        row: row
      };
    });
  }

  function localPrefix(query) {
    var started = performance.now();
    var needle = String(query || "").trim().toLowerCase();
    var hits = prefixIndex.filter(function (item) {
      if (!needle) return true;
      return item.plain.indexOf(needle) !== -1 || item.plain.split(/\s+/).some(function (part) {
        return part.indexOf(needle) === 0;
      });
    }).slice(0, 8);
    prefixReadyAt = performance.now() - started;
    return hits;
  }

  async function preloadIndex() {
    var rows = [];
    try {
      var demo = await fetch(apiUrl() + "/demo", { credentials: "same-origin" });
      var demoBody = await demo.json().catch(function () { return {}; });
      rows = rows.concat(demoBody.triples || []);
    } catch (err) { /* demo index is optional */ }
    if (signedIn()) {
      try {
        var mem = await fetch(apiUrl() + "/memory?hub_id=" + encodeURIComponent(hubId()), { credentials: "same-origin" });
        var ledger = await mem.json().catch(function () { return {}; });
        rows = rows.concat(ledger.triples || []);
      } catch (err) { /* memory index is optional */ }
    }
    prefixIndex = indexRows(rows);
  }

  function paintPrefixHits(query) {
    var list = $("cmdk-list");
    if (!list) return;
    var hits = localPrefix(query);
    var existing = list.querySelector("[data-prefix-group]");
    if (existing) existing.remove();
    var wrap = document.createElement("div");
    wrap.setAttribute("data-prefix-group", "1");
    var label = document.createElement("p");
    label.className = "cmdk-group";
    label.textContent = "Saved facts · " + Math.max(0, Math.round(prefixReadyAt)) + " ms";
    wrap.appendChild(label);
    hits.forEach(function (item) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cmdk-item";
      btn.textContent = item.text.replace(/world:/g, "");
      btn.addEventListener("click", function () {
        var input = $("input");
        if (input) {
          input.value = "What is " + String(item.row.relation || "").replace(/_/g, " ") + " of " + String(item.row.subject || "").replace(/^world:/, "") + "?";
          input.focus();
        }
        var root = $("cmdk");
        if (root) root.hidden = true;
      });
      wrap.appendChild(btn);
    });
    list.appendChild(wrap);
    if (query && hits.length === 0) scheduleFallback(query);
  }

  function scheduleFallback(query) {
    clearTimeout(fallbackTimer);
    fallbackTimer = setTimeout(async function () {
      try {
        var path = signedIn()
          ? "/memory?hub_id=" + encodeURIComponent(hubId()) + "&prefix=" + encodeURIComponent(query)
          : "/demo/prefix?q=" + encodeURIComponent(query);
        var res = await fetch(apiUrl() + path, { credentials: "same-origin" });
        var data = await res.json().catch(function () { return {}; });
        var extra = indexRows(data.triples || []);
        extra.forEach(function (item) {
          if (!prefixIndex.some(function (row) { return row.text === item.text; })) prefixIndex.push(item);
        });
        paintPrefixHits(query);
      } catch (err) { /* fallback is read-only and optional */ }
    }, 50);
  }

  function openPalette() {
    if (window.ResileosDemo && typeof window.ResileosDemo.openPalette === "function") {
      window.ResileosDemo.openPalette();
    } else {
      var root = $("cmdk");
      if (root) root.hidden = false;
    }
    paintPrefixHits(($("cmdk-input") && $("cmdk-input").value) || "");
  }

  function wrapReplies() {
    if (typeof window.renderReply !== "function") return;
    var previous = window.renderReply;
    window.renderReply = function (bubble, data, opts) {
      var result = previous(bubble, data, opts);
      var previousQuery = lastReply && lastReply.query;
      lastReply = replyData(data);
      if (!lastReply.query && data && data.assist && data.assist.query) lastReply.query = data.assist.query;
      if (!lastReply.query && previousQuery) lastReply.query = previousQuery;
      paintConflict(bubble, data || {});
      paintShare(bubble, data || {});
      return result;
    };
  }

  function rememberQuery() {
    if (typeof window.sendMsg !== "function") return;
    var previous = window.sendMsg;
    window.sendMsg = function () {
      var field = $("input");
      var text = field ? String(field.value || "").trim() : "";
      var sent = previous();
      if (text) lastReply = Object.assign({}, lastReply || {}, { query: text });
      setTimeout(function () { preloadIndex(); loadTimeline(); }, 400);
      return sent;
    };
  }

  function boot() {
    wrapReplies();
    rememberQuery();
    preloadIndex();
    loadTimeline();
    var searchBtn = $("btn-search-recall");
    if (searchBtn) searchBtn.addEventListener("click", openPalette);
    var cmdkInput = $("cmdk-input");
    if (cmdkInput) {
      cmdkInput.addEventListener("input", function () {
        paintPrefixHits(cmdkInput.value);
      });
    }
    document.addEventListener("keydown", function (event) {
      var key = String(event.key || "").toLowerCase();
      if ((event.metaKey || event.ctrlKey) && key === "k") {
        setTimeout(function () { paintPrefixHits(($("cmdk-input") && $("cmdk-input").value) || ""); }, 0);
      }
    });
  }

  window.ResileosFrontier = {
    localPrefix: localPrefix,
    preloadIndex: preloadIndex,
    prefixTiming: function () { return prefixReadyAt; }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
