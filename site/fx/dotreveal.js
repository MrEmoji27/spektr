/* Dot matrix reveal: a window comes in through a grid of dots that grow until they touch.
   Hooks: figure.win[data-reveal] and #term. The page adds .in when one scrolls into view. */
(function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  if (!(window.CSS && CSS.registerProperty)) return;
  try { CSS.registerProperty({ name: "--fx-dot", syntax: "<length>", inherits: false, initialValue: "0px" }); } catch (e) {}
  var css = [
    ".fx-dots[data-reveal] { opacity: 1; transform: none; transition: --fx-dot 0.9s steps(9, end); transition-delay: calc(var(--i, 0) * 90ms);",
    "  -webkit-mask-image: radial-gradient(circle at center, #000 var(--fx-dot), transparent calc(var(--fx-dot) + 0.6px));",
    "  mask-image: radial-gradient(circle at center, #000 var(--fx-dot), transparent calc(var(--fx-dot) + 0.6px));",
    "  -webkit-mask-size: 10px 10px; mask-size: 10px 10px; }",
    ".fx-dots[data-reveal].in { --fx-dot: 8px; }",
    ".fx-dots.fx-done { -webkit-mask-image: none; mask-image: none; }"
  ].join("\n");
  var st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);
  document.querySelectorAll("figure.win[data-reveal], #term[data-reveal]").forEach(function (el) {
    if (el.classList.contains("in")) return;
    el.classList.add("fx-dots");
    el.addEventListener("transitionend", function done(e) {
      if (e.propertyName !== "--fx-dot") return;
      el.classList.add("fx-done");
      el.removeEventListener("transitionend", done);
    });
  });
})();
