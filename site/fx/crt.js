/* CRT emulation: the browser preview's screen looks like a tube. Scanlines, a faint aperture
   grille, a vignette with rounded glass corners, a little bloom and flicker, and a power-on
   (a bright line that opens to the picture) when the preview starts.
   A button joins the preview's keys; g turns it on and off (the app's glow lives under g too).
   Hooks: #term .term-body, canvas#screen, #pick (hidden once the preview runs), .term-keys. */
(function () {
  var body = document.querySelector("#term .term-body"), screen = document.getElementById("screen");
  var pick = document.getElementById("pick"), keys = document.querySelector("#term ~ .term-keys, .term-keys");
  if (!body || !screen) return;
  var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var st = document.createElement("style");
  st.textContent = [
    ".fx-crt .term-body { position: relative; border-radius: 18px / 22px; overflow: hidden; background: #000; }",
    ".fx-crt #screen { filter: saturate(1.25) brightness(1.12) contrast(1.08); }",
    ".fx-crt .term-body::after { content: ''; position: absolute; inset: 0; pointer-events: none; z-index: 3; border-radius: inherit;",
    "  background:",
    "    radial-gradient(120% 140% at 50% 50%, transparent 58%, rgba(0,0,0,0.55) 100%),",
    "    repeating-linear-gradient(to bottom, rgba(0,0,0,0.32) 0 1px, transparent 1px 3px),",
    "    repeating-linear-gradient(to right, rgba(255,0,60,0.05) 0 1px, rgba(0,255,120,0.05) 1px 2px, rgba(40,80,255,0.05) 2px 3px);",
    "  box-shadow: inset 0 0 60px rgba(0,0,0,0.6), inset 0 0 6px rgba(255,255,255,0.08); }",
    ".fx-crt .term-body::before { content: ''; position: absolute; inset: 0; pointer-events: none; z-index: 2; border-radius: inherit;",
    "  background: linear-gradient(to bottom, transparent 0, rgba(255,255,255,0.035) 50%, transparent 100%); background-size: 100% 220px;",
    "  animation: fx-roll 7s linear infinite, fx-flicker 0.12s steps(2) infinite; }",
    "@keyframes fx-roll { from { background-position: 0 -220px; } to { background-position: 0 100%; } }",
    "@keyframes fx-flicker { 0% { opacity: 0.85; } 100% { opacity: 1; } }",
    ".fx-crt.fx-still .term-body::before { animation: none; }",
    "@keyframes fx-on { 0% { transform: scale(1, 0.004); filter: brightness(6); } 35% { transform: scale(1, 0.004); filter: brightness(6); }",
    "  60% { transform: scale(1, 1.02); filter: brightness(1.8); } 100% { transform: none; filter: saturate(1.25) brightness(1.12) contrast(1.08); } }",
    ".fx-crt #screen.fx-on { animation: fx-on 0.55s cubic-bezier(0.2, 0.8, 0.2, 1); }",
    ".fx-crt-btn[aria-pressed='false'] { opacity: 0.6; }"
  ].join("\n");
  document.head.appendChild(st);
  var term = document.getElementById("term");
  var on = true;
  try { on = localStorage.getItem("spektr-site-crt") !== "off"; } catch (e) {}

  var btn = null;
  if (keys) {
    btn = document.createElement("button");
    btn.type = "button";
    btn.className = "fx-crt-btn";
    btn.innerHTML = '<kbd data-key="g">g</kbd>crt';
    keys.appendChild(btn);
    btn.addEventListener("click", function () { set(!on); });
  }
  function set(v) {
    on = v;
    term.classList.toggle("fx-crt", on);
    term.classList.toggle("fx-still", still);
    if (btn) btn.setAttribute("aria-pressed", on ? "true" : "false");
    try { localStorage.setItem("spektr-site-crt", on ? "on" : "off"); } catch (e) {}
    var say = window.spektrUI && window.spektrUI.say;
    if (say && set.ready) say("crt → " + (on ? "on" : "off"));
  }
  set(on);
  set.ready = true;

  document.addEventListener("keydown", function (e) {
    if (e.key !== "g" || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
    var tg = e.target;
    if (tg && (tg.tagName === "INPUT" || tg.tagName === "TEXTAREA" || tg.isContentEditable)) return;
    set(!on);
  });

  if (pick && !still) {
    new MutationObserver(function () {
      if (!pick.hidden || !on) return;
      screen.classList.remove("fx-on");
      void screen.offsetWidth;
      screen.classList.add("fx-on");
    }).observe(pick, { attributes: true, attributeFilter: ["hidden"] });
  }
})();
