/* Rift transition: the dark/light switch tears the page along a jagged line and the new
   theme shows through the gap as it opens. View Transitions API; without it, the switch is plain.
   Hooks: #night (the n key clicks it too). */
(function () {
  var night = document.getElementById("night");
  if (!night || !document.startViewTransition) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var st = document.createElement("style");
  st.textContent = "::view-transition-old(root), ::view-transition-new(root) { animation: none; mix-blend-mode: normal; }";
  document.head.appendChild(st);

  var inside = false, lastX = null;
  night.addEventListener("pointerdown", function (e) { lastX = e.clientX / innerWidth; });

  function rift(cx, jag) {
    var N = 28, i, left = [], right = [];
    var a = [], b = [];
    for (i = 0; i <= N; i++) { a.push(Math.random() * 2 - 1); b.push(Math.random() * 2 - 1); }
    return function (spread, j) {
      left = []; right = [];
      for (i = 0; i <= N; i++) {
        var y = (i / N) * 100;
        var lean = (y - 50) * 0.18 * j;                      // the crack runs a little slanted
        left.push((cx - spread + a[i] * jag * j + lean).toFixed(2) + "% " + y.toFixed(2) + "%");
      }
      for (i = N; i >= 0; i--) {
        var y2 = (i / N) * 100;
        var lean2 = (y2 - 50) * 0.18 * j;
        right.push((cx + spread + b[i] * jag * j + lean2).toFixed(2) + "% " + y2.toFixed(2) + "%");
      }
      return "polygon(" + left.concat(right).join(", ") + ")";
    };
  }

  // One tear at a time: a second view transition started while one runs crashed the tab
  // (Chromium, 2026-12-07). A press during a tear is kept and plays when it ends; two presses
  // during one cancel out, as they would on a plain switch.
  var busy = false, owed = 0;
  function tear(cx) {
    busy = true;
    var t = document.startViewTransition(function () { inside = true; night.click(); inside = false; });
    t.ready.then(function () {
      var at = rift(cx, 4);
      var far = Math.max(cx, 100 - cx) + 30;
      document.documentElement.animate(
        { clipPath: [at(0, 0), at(0.4, 0.6), at(1.2, 1), at(far, 1.6)], offset: [0, 0.18, 0.32, 1] },
        { duration: 820, easing: "cubic-bezier(0.7, 0, 0.2, 1)", pseudoElement: "::view-transition-new(root)" }
      );
      document.documentElement.animate(
        { transform: ["none", "translateX(-3px)", "translateX(3px)", "translateX(-1px)", "none"], offset: [0, 0.12, 0.22, 0.32, 0.5] },
        { duration: 820, pseudoElement: "::view-transition-old(root)" }
      );
    }, function () {});
    var done = function () {
      setTimeout(function () {                               // not inside the old one's promise
        busy = false;
        if (owed) { owed = 0; tear(50); }
      }, 60);
    };
    t.finished.then(done, done);
  }

  window.addEventListener("click", function (e) {
    if (inside || !e.target.closest || !e.target.closest("#night")) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    var cx = (lastX == null ? 0.5 : lastX) * 100;
    lastX = null;
    if (busy) { owed ^= 1; return; }
    tear(cx);
  }, true);
})();
