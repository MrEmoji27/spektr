/* Datamoshing: when the hero bars change look, the old picture does not cut away. Its blocks
   are dragged along motion vectors, the way a video smears when its key frame is lost, and
   block by block the new picture breaks through. About a second.
   Hooks: canvas#vis (the hero) and #vis-name (its look's name; changes on click and shuffle). */
(function () {
  var vis = document.getElementById("vis"), name = document.getElementById("vis-name");
  if (!vis || !name) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var SPAN = 1100, B = 20;                                   // ms; block size in css px
  var over = document.createElement("canvas");
  over.setAttribute("aria-hidden", "true");
  over.className = "fx-mosh";
  var st = document.createElement("style");
  st.textContent = ".fx-mosh { position: absolute; pointer-events: none; display: none; }";
  document.head.appendChild(st);
  vis.parentNode.insertBefore(over, vis.nextSibling);
  var oc = over.getContext("2d");
  var buf = document.createElement("canvas"), bc = buf.getContext("2d");
  var tmp = document.createElement("canvas"), tc = tmp.getContext("2d");
  var blocks = [], t0 = 0, running = false, was = name.textContent;

  function place() {
    over.style.left = vis.offsetLeft + "px"; over.style.top = vis.offsetTop + "px";
    over.style.width = vis.clientWidth + "px"; over.style.height = vis.clientHeight + "px";
    var cs = getComputedStyle(vis);
    over.style.opacity = cs.opacity;
    over.style.zIndex = cs.zIndex === "auto" ? "" : cs.zIndex;
    [over, buf, tmp].forEach(function (c) { c.width = vis.width; c.height = vis.height; });
  }

  function start() {
    place();
    bc.clearRect(0, 0, buf.width, buf.height);
    bc.drawImage(vis, 0, 0);                                 // the old picture, still on the canvas
    var k = vis.width / Math.max(1, vis.clientWidth), b = Math.round(B * k);
    var nx = Math.ceil(buf.width / b), ny = Math.ceil(buf.height / b);
    blocks = [];
    var drift = (Math.random() * 2 - 1) * 2.2 * k;           // the whole picture leans one way
    for (var y = 0; y < ny; y++) for (var x = 0; x < nx; x++) {
      var row = y / ny;
      blocks.push({
        x: x * b, y: y * b, s: b,
        dx: drift + (Math.random() * 2 - 1) * 1.6 * k,
        dy: -(0.6 + Math.random() * 3.2) * k * (0.4 + row), // bars grow up: the smear climbs
        at: 0.18 + 0.62 * Math.pow(Math.random(), 0.8)     // when this block takes the new picture
      });
    }
    vis.style.visibility = "hidden";
    over.style.display = "block";
    t0 = performance.now();
    if (!running) { running = true; requestAnimationFrame(step); }
  }

  function step(now) {
    var p = (now - t0) / SPAN;
    if (p >= 1) { finish(); return; }
    tc.clearRect(0, 0, tmp.width, tmp.height);
    for (var i = 0; i < blocks.length; i++) {
      var q = blocks[i];
      if (p >= q.at) continue;
      tc.drawImage(buf, q.x - q.dx, q.y - q.dy, q.s, q.s, q.x, q.y, q.s, q.s);
    }
    bc.clearRect(0, 0, buf.width, buf.height);
    bc.drawImage(tmp, 0, 0);
    oc.clearRect(0, 0, over.width, over.height);
    for (i = 0; i < blocks.length; i++) {
      q = blocks[i];
      if (p >= q.at) oc.drawImage(vis, q.x, q.y, q.s, q.s, q.x, q.y, q.s, q.s);
    }
    oc.drawImage(buf, 0, 0);
    requestAnimationFrame(step);
  }

  function finish() {
    running = false;
    over.style.display = "none";
    vis.style.visibility = "";
  }

  new MutationObserver(function () {
    if (name.textContent === was) return;
    was = name.textContent;
    var r = vis.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight || document.hidden) return;     // nobody would see it
    start();
  }).observe(name, { childList: true, characterData: true, subtree: true });
})();
