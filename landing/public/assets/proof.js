/* Public /proof page. Verifies a self-contained receipt. No hash lookup. */
(function () {
  function $(id) { return document.getElementById(id); }

  function decodeReceipt() {
    var params = new URLSearchParams(location.search);
    if (params.get("hash") || params.get("lookup")) return { forbidden: true };
    var packed = params.get("receipt") || "";
    if (!packed && location.hash.indexOf("receipt=") === 1) {
      packed = decodeURIComponent(location.hash.slice(9));
    }
    if (!packed) return null;
    try {
      return JSON.parse(decodeURIComponent(escape(atob(packed))));
    } catch (err) {
      try { return JSON.parse(packed); } catch (err2) { return { tampered: true }; }
    }
  }

  function showInvalid(detail) {
    var status = $("proof-status");
    if (status) {
      status.textContent = detail || "This proof receipt is incomplete or was changed.";
      status.classList.add("is-bad");
    }
    var fork = $("proof-fork");
    if (fork) fork.hidden = true;
  }

  function render(receipt) {
    $("proof-query").textContent = receipt.query || "";
    var hops = $("proof-hops");
    hops.replaceChildren();
    (receipt.hops || []).forEach(function (hop) {
      var row = document.createElement("div");
      row.className = "proof-hop";
      row.innerHTML = "";
      var line = document.createElement("p");
      line.textContent = "Hop " + (hop.hop || "") + ": " + [hop.subject, hop.relation, hop.obj].filter(Boolean).join(" · ");
      var meta = document.createElement("p");
      meta.className = "micro";
      meta.textContent = [hop.status, hop.provenance, hop.source].filter(Boolean).join(" · ");
      row.appendChild(line);
      row.appendChild(meta);
      hops.appendChild(row);
    });
    $("proof-checkpoint").textContent = "checkpoint_hash " + (receipt.checkpoint_hash || "");
    $("proof-time").textContent = receipt.timestamp ? ("timestamp " + receipt.timestamp) : "";
    $("proof-signature").textContent = "signature " + (receipt.signature || "");
  }

  async function boot() {
    var decoded = decodeReceipt();
    if (decoded && decoded.forbidden) {
      showInvalid("Raw hash lookup is not allowed.");
      return;
    }
    if (!decoded || decoded.tampered) {
      showInvalid("This proof receipt is incomplete or was changed.");
      return;
    }
    try {
      var res = await fetch("/api/proof", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ receipt: decoded })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok || !data.valid) {
        showInvalid("Signature verification failed. This proof receipt is incomplete or was changed.");
        $("proof-query").textContent = "";
        $("proof-hops").replaceChildren();
        $("proof-checkpoint").textContent = "";
        $("proof-time").textContent = "";
        $("proof-signature").textContent = "";
        return;
      }
      var status = $("proof-status");
      status.textContent = "Signature verified";
      status.classList.remove("is-bad");
      render(data.receipt || decoded);
    } catch (err) {
      showInvalid("The proof checker is unavailable. Try again in a moment.");
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
