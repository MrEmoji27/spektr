/* 1-bit dithering, as a dot matrix: the tablet pictures are cut into a grid of round dots, each
   either lit or not (Atkinson dither), blue on paper (light page) or white on black (dark page).
   The unlit dots stay faintly drawn, so the whole picture reads as a dot panel, not only its
   bright parts. Hover or focus shows the real picture; on a phone, a tap.
   2026-12-07, the user on the first cut (2 px square pixels): "kinda not enough ... half assedly
   applied". Hence bigger dots, round, and the grid everywhere.
   Hooks: #android figure img; the page's data-theme (redraws when it changes). */
(function () {
  var imgs = Array.prototype.slice.call(document.querySelectorAll("#android figure img"));
  if (!imgs.length) return;
  var st = document.createElement("style");
  st.textContent = [
    ".fx-bit { position: relative; display: block; }",
    ".fx-bit canvas { position: absolute; inset: 0; width: 100%; height: 100%; transition: opacity 0.35s var(--quart, ease); }",
    ".fx-bit:hover canvas, .fx-bit:focus-within canvas, .fx-bit.fx-real canvas { opacity: 0; }"
  ].join("\n");
  document.head.appendChild(st);
  var CELL = 5;                                              // one dot's cell, css px
  var DOT = 0.42;                                            // dot radius, share of the cell
  var GHOST = 0.13;                                          // how faint an unlit dot is

  function colours() {
    var cs = getComputedStyle(document.documentElement), dark = document.documentElement.dataset.theme === "dark";
    var v = function (n, f) { return (cs.getPropertyValue(n).trim() || f); };
    return dark ? { on: v("--white", "#f2f2f2"), off: "#000000" } : { on: v("--blue", "#0000f2"), off: v("--paper", "#fdfdfd") };
  }

  var probe = document.createElement("canvas"), pc = probe.getContext("2d", { willReadFrequently: true });

  function paint(img, cv) {
    if (!img.naturalWidth || !img.clientWidth) return;
    var W = img.clientWidth, H = img.clientHeight, dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.max(8, Math.floor(W / CELL)), h = Math.max(8, Math.floor(H / CELL));
    probe.width = w; probe.height = h;
    pc.drawImage(img, 0, 0, w, h);
    var px = pc.getImageData(0, 0, w, h).data, n = w * h, lum = new Float32Array(n), i;
    var lo = 255, hi = 0;
    for (i = 0; i < n; i++) {
      var l = 0.2126 * px[i * 4] + 0.7152 * px[i * 4 + 1] + 0.0722 * px[i * 4 + 2];
      lum[i] = l; if (l < lo) lo = l; if (l > hi) hi = l;
    }
    var span = Math.max(1, hi - lo), mean = 0;
    for (i = 0; i < n; i++) { lum[i] = (lum[i] - lo) / span; mean += lum[i]; }
    mean = Math.min(0.95, Math.max(0.02, mean / n));
    var g = Math.min(2.4, Math.max(0.5, Math.log(0.3) / Math.log(mean)));       // about 30 % of dots lit
    for (i = 0; i < n; i++) lum[i] = Math.pow(lum[i], g) * 255;
    var lit = new Uint8Array(n);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      i = y * w + x;
      var old = lum[i], neu = old < 128 ? 0 : 255, err = (old - neu) / 8;
      lit[i] = neu ? 1 : 0;
      if (x + 1 < w) lum[i + 1] += err;
      if (x + 2 < w) lum[i + 2] += err;
      if (y + 1 < h) {
        if (x > 0) lum[i + w - 1] += err;
        lum[i + w] += err;
        if (x + 1 < w) lum[i + w + 1] += err;
      }
      if (y + 2 < h) lum[i + 2 * w] += err;
    }
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    var c = cv.getContext("2d"), cw = cv.width / w, ch = cv.height / h, r = Math.min(cw, ch) * DOT;
    var col = colours(), on = new Path2D(), off = new Path2D();
    c.fillStyle = col.off;
    c.fillRect(0, 0, cv.width, cv.height);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var cx = (x + 0.5) * cw, cy = (y + 0.5) * ch, p = lit[y * w + x] ? on : off;
      p.moveTo(cx + r, cy);
      p.arc(cx, cy, r, 0, Math.PI * 2);
    }
    c.fillStyle = col.on;
    c.globalAlpha = GHOST;
    c.fill(off);
    c.globalAlpha = 1;
    c.fill(on);
  }

  var all = imgs.map(function (img) {
    var box = document.createElement("span");
    box.className = "fx-bit";
    box.tabIndex = 0;
    img.parentNode.insertBefore(box, img);
    box.appendChild(img);
    var cv = document.createElement("canvas");
    cv.setAttribute("aria-hidden", "true");
    box.appendChild(cv);
    box.addEventListener("click", function () { box.classList.toggle("fx-real"); });
    var go = function () { paint(img, cv); };
    if (img.complete) go(); else img.addEventListener("load", go);
    return go;
  });
  function every() { all.forEach(function (f) { f(); }); }
  new MutationObserver(every).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  var rt = 0;
  window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(every, 200); });
})();
