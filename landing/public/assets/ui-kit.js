/* Small motion helpers for the vanilla UI kit.
   Magnetic buttons follow beUI; reduced motion turns them off. */
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) return;

  function bindMagnetic(btn) {
    if (btn.dataset.magneticBound) return;
    btn.dataset.magneticBound = "1";
    btn.classList.add("btn-magnetic");
    btn.addEventListener("pointermove", function (e) {
      var r = btn.getBoundingClientRect();
      var x = (e.clientX - r.left - r.width / 2) / r.width;
      var y = (e.clientY - r.top - r.height / 2) / r.height;
      btn.style.transform = "translate(" + (x * 6).toFixed(2) + "px," + (y * 4).toFixed(2) + "px)";
    });
    btn.addEventListener("pointerleave", function () {
      btn.style.transform = "";
    });
  }

  function scan() {
    document.querySelectorAll(".btn-primary, .nav-cta").forEach(bindMagnetic);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan);
  else scan();
})();
