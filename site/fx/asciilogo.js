/* ASCII art: the logo, cut into characters at run time from assets/spektr-dark.png and set
   beside the footer's word. Each cell is sampled in quarters, so an edge picks the character
   that has its shape (/ \ _ ' . [ ]) and a full cell is #. It types in when it scrolls into
   view; under the pointer the characters thin out to dots, like a lens over the print.
   Hooks: pre#banner in the footer. */
(function () {
  var banner = document.getElementById("banner");
  if (!banner) return;
  var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var ROWS = 18, COLS = 36, SS = 8;                          // a cell is twice as tall as wide
  var st = document.createElement("style");
  st.textContent = [
    ".fx-foot { display: flex; align-items: center; gap: clamp(16px, 3vw, 40px); padding-top: clamp(40px, 6vw, 72px); }",
    ".fx-foot .banner { flex: 0 1 auto; padding-top: 0; }",
    ".fx-ascii { margin: 0; font-family: var(--mono); font-size: calc(clamp(9px, 2.3vw, 26px) * 0.373); line-height: 1.0; color: var(--white); white-space: pre; user-select: none; cursor: default; }",
    "@media (max-width: 640px) { .fx-ascii { display: none; } }"
  ].join("\n");
  document.head.appendChild(st);

  var row = document.createElement("div");
  row.className = "fx-foot pad";
  banner.parentNode.insertBefore(row, banner);
  var art = document.createElement("pre");
  art.className = "fx-ascii";
  art.setAttribute("aria-hidden", "true");
  row.appendChild(art);
  row.appendChild(banner);
  banner.classList.remove("pad");

  var cells = null, shown = 0;
  function pick(tl, tr, bl, br) {
    var all = (tl + tr + bl + br) / 4;
    if (all > 0.82) return "#";
    if (all < 0.08) return " ";
    var top = (tl + tr) / 2, bot = (bl + br) / 2, lef = (tl + bl) / 2, rig = (tr + br) / 2;
    if (bot - top > 0.5) return "_";
    if (top - bot > 0.5) return all > 0.4 ? "\"" : "'";
    if (rig - lef > 0.5) return "]";
    if (lef - rig > 0.5) return "[";
    if (br > 0.5 && tl < 0.5) return tr > bl ? "d" : "/";
    if (bl > 0.5 && tr < 0.5) return tl > br ? "b" : "\\";
    if (tl > 0.5 && br < 0.5) return "/";
    if (tr > 0.5 && bl < 0.5) return "\\";
    return all > 0.5 ? "%" : (all > 0.25 ? "+" : ".");
  }

  var img = new Image();
  img.onload = function () {
    var cv = document.createElement("canvas"), w = COLS * SS, h = ROWS * SS * 2;
    cv.width = w; cv.height = h;
    var c = cv.getContext("2d", { willReadFrequently: true });
    c.drawImage(img, 150, 150, 724, 724, 0, 0, w, h);        // the S without its black margin
    var px = c.getImageData(0, 0, w, h).data;
    function cover(x0, y0, x1, y1) {
      var s = 0, k = 0;
      for (var y = y0; y < y1; y++) for (var x = x0; x < x1; x++) { s += px[(y * w + x) * 4]; k++; }
      return s / k / 255;
    }
    cells = [];
    for (var r = 0; r < ROWS; r++) {
      var line = [];
      for (var q = 0; q < COLS; q++) {
        var x0 = q * SS, y0 = r * SS * 2, hx = SS / 2, hy = SS;
        line.push(pick(cover(x0, y0, x0 + hx, y0 + hy), cover(x0 + hx, y0, x0 + SS, y0 + hy),
                       cover(x0, y0 + hy, x0 + hx, y0 + 2 * hy), cover(x0 + hx, y0 + hy, x0 + SS, y0 + 2 * hy)));
      }
      cells.push(line);
    }
    if (still) { shown = Infinity; draw(-99, -99); return; }
    art.textContent = cells.map(function (l) { return " ".repeat(l.length); }).join("\n");
    var io = new IntersectionObserver(function (es) {
      if (!es[0].isIntersecting) return;
      io.disconnect();
      var s0 = performance.now();
      (function f(now) {
        shown = (now - s0) / 9;                              // cells typed so far, diagonal order
        draw(-99, -99);
        if (shown < ROWS + COLS * 2 + 30) requestAnimationFrame(f);
      })(s0);
    }, { threshold: 0.3 });
    io.observe(art);
  };
  img.src = "assets/spektr-dark.png";

  var thin = { "#": "+", "%": "+", "d": "/", "b": "\\", "\"": "'", "]": "|", "[": "|", "+": ".", "/": ".", "\\": ".", "_": ".", "'": "." };
  var mx = -99, my = -99;
  function draw(cx, cy) {
    if (!cells) return;
    var out = [];
    for (var r = 0; r < ROWS; r++) {
      var s = "";
      for (var q = 0; q < COLS; q++) {
        var ch = cells[r][q], order = r + q * 2;
        if (order > shown) { s += ch === " " ? " " : (order - shown < 6 ? ".:-=+*"[Math.floor(Math.random() * 6)] : " "); continue; }
        var d = Math.hypot((q - cx) / 2, r - cy);
        if (d < 2.2) ch = thin[ch] ? (d < 1.2 ? "." : thin[ch]) : ch;
        s += ch;
      }
      out.push(s);
    }
    art.textContent = out.join("\n");
  }
  art.addEventListener("pointermove", function (e) {
    var b = art.getBoundingClientRect();
    mx = (e.clientX - b.left) / b.width * COLS; my = (e.clientY - b.top) / b.height * ROWS;
    if (shown > ROWS + COLS * 2) draw(mx, my);
  });
  art.addEventListener("pointerleave", function () { mx = my = -99; if (shown > ROWS + COLS * 2) draw(-99, -99); });
})();
