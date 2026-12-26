/* Small UI helpers. Magnetic cursor-follow is off: it made buttons feel jumpy.
   Studio view changes get a short enter class unless reduced motion is on. */
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function markStudio() {
    if (reduce) return;
    var views = document.querySelectorAll(".sa-view");
    if (!views.length) return;
    var obs = new MutationObserver(function (records) {
      records.forEach(function (rec) {
        var el = rec.target;
        if (el.classList && el.classList.contains("sa-view") && !el.hidden) {
          el.classList.remove("is-entering");
          void el.offsetWidth;
          el.classList.add("is-entering");
        }
      });
    });
    views.forEach(function (view) {
      obs.observe(view, { attributes: true, attributeFilter: ["hidden"] });
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", markStudio);
  else markStudio();
})();
