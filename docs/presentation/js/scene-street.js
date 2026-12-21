/* Scenes 1 and 2: a small planet, the street inside it, and what a model sees there. One WebGL picture for both. */
DECK.make(N => {
  "use strict";
  const D = DECK, { $, mix, clamp } = D, one = $("#s1"), two = $("#s2"), canvas = $("#street-canvas"), rad = Math.PI / 180;
  const home = { yaw: N.opening.yaw, pitch: 5 }, order = ["sky", "building", "greenery", "ground", "vehicle", "person", "other"];
  const waves = new Float32Array(9);
  let pano = null, tw = null, spin = 0, look = { ...home }, fall = 0, last = 0, raf = 0, on = 0, spot = null, drag = null;
  const mod = a => ((a + 180) % 360 + 360) % 360 - 180;
  const place = () => { const s = getComputedStyle($(".planet-poster", one)), r = parseFloat(s.width) / 2; return { r, x: parseFloat(s.left) + r, y: parseFloat(s.top) + r }; };
  const lens = (W, H) => Math.max(W / 2 / Math.tan(50 * rad), H / 2 / Math.tan(38 * rad));

  function draw() {
    if (on === 2) labels(canvas.clientWidth, canvas.clientHeight);
    if (!pano || !on) return;
    spot = spot || place();
    const W = canvas.clientWidth, H = canvas.clientHeight, zoom = D.ease(fall), tip = D.ease(clamp((fall - .18) / .82, 0, 1));
    const planet = spot.r / (2 / .42), street = lens(W, H), unit = Math.exp(mix(Math.log(planet), Math.log(street), zoom));
    pano.draw({
      x: mix(spot.x, W / 2, zoom), y: mix(spot.y, H / 2, zoom), unit, d: 1 - tip, pitch: mix(-90, look.pitch, tip),
      yaw: mix(look.yaw + mod(spin - look.yaw), look.yaw, tip), radius: fall >= 1 ? 1e6 : spot.r * unit / planet * (1 + 3 * zoom), ball: 1 - tip,
      waves: on === 2 ? waves : null
    });
  }
  function loop() {
    raf = 0;
    if (on !== 1 || fall > 0 || !pano || D.reduced) return;
    const n = D.clock(); spin += Math.min(60, n - last) * .0035; last = n; draw(); raf = requestAnimationFrame(loop);
  }
  const run = () => { last = D.clock(); if (!raf) raf = requestAnimationFrame(loop); };
  const turn = (yaw, pitch) => { look = { yaw, pitch: clamp(pitch, -28, 60) }; draw(); };
  const free = () => fall === 1 && on && !(tw && tw.running);

  canvas.addEventListener("pointerdown", e => { if (free()) { drag = { x: e.clientX, y: e.clientY, ...look }; canvas.setPointerCapture(e.pointerId); } });
  canvas.addEventListener("pointermove", e => {
    if (!drag) return;
    const k = 90 / Math.max(innerWidth, innerHeight);
    turn(drag.yaw - (e.clientX - drag.x) * k, drag.pitch + (e.clientY - drag.y) * k);
  });
  for (const t of ["pointerup", "pointercancel"]) canvas.addEventListener(t, () => { drag = null; });
  const key = k => { const m = { a: [-6, 0], d: [6, 0], w: [0, 4], s: [0, -4] }[k]; if (m && free()) turn(look.yaw + m[0], look.pitch + m[1]); };
  const common = { drags: t => free() && t === canvas, key, busy: () => !!tw && tw.running, finish() { if (tw) tw.finish(); }, resize() { spot = null; draw(); } };
  const leave = () => { on = 0; drag = null; cancelAnimationFrame(raf); raf = 0; };

  D.scene(1, {
    ...common, steps: 2, cut: [2], leave, printStep: 0,
    show(step, { animate, entering }) {
      on = 1; D.host(canvas, one);
      if (tw) tw.stop();
      one.classList.toggle("street", step === 1); one.classList.toggle("gl", !!pano);
      if (entering && step === 0) look = { ...home };
      const a = fall, b = step;
      if (!animate || D.reduced || !pano || a === b) { tw = null; fall = b; draw(); } else {
        if (b) look = { ...home };
        tw = D.tween(b ? 2400 : 1100, t => { fall = mix(a, b, t); draw(); }, () => { if (!b) run(); });
      }
      if (!step) run();
    },
    print() { one.classList.remove("street"); }, printed() { one.classList.toggle("gl", !!pano); }
  });

  /* ---- 2. the mask. Every label sits on its own class and follows the view. */
  const tags = {};
  for (const g of order.slice(0, 6)) {
    const e = document.createElement("span"); e.className = "tag"; e.textContent = g; e.style.setProperty("--c", N.mask.colors[g]);
    $(".s2-labels").append(e); tags[g] = e;
  }
  function labels(W, H) {
    const at = N.opening.anchors[W < H ? "tall" : "wide"], f = lens(W, H), p = look.pitch * rad;
    for (const g in tags) {
      const e = tags[g], q = at[g];
      if (!q) { e.hidden = true; continue; }
      const lon = q[0] * rad - look.yaw * rad, lat = q[1] * rad, X = Math.cos(lat) * Math.sin(lon), y = Math.sin(lat), z = Math.cos(lat) * Math.cos(lon);
      const Y = y * Math.cos(p) - z * Math.sin(p), Z = y * Math.sin(p) + z * Math.cos(p);
      const px = .5 + f * X / Z / W, py = .5 - f * Y / Z / H;
      e.hidden = Z < .1 || px < .02 || px > .98 || py < .02 || py > .95;
      const edge = 58 / W; e.style.left = `${100 * clamp(px, edge, 1 - edge)}%`; e.style.top = `${100 * py}%`;
    }
  }
  const T = 5200;
  function wave(t) {
    order.forEach((g, i) => {
      const p = clamp((t * T - 500 - i * 520) / 1300, 0, 1);
      waves[N.mask.codes[g]] = p < .5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p);
      if (tags[g]) tags[g].classList.toggle("on", p > .55);
    });
    waves[N.mask.codes.water] = waves[N.mask.codes.other]; waves[N.mask.codes.exclude] = waves[N.mask.codes.ground];
  }
  D.scene(2, {
    ...common, cut: [1], leave,
    show(_, { animate, entering, prev }) {
      if (!entering) return;
      on = 2; fall = 1; D.host(canvas, two);
      if (tw) tw.stop();
      two.classList.toggle("gl", !!pano && pano.hasMask);
      const from = prev === 1 ? { ...look } : { ...home };
      if (!animate || D.reduced || !pano) { tw = null; look = { ...home }; wave(1); draw(); return; }
      const dy = mod(from.yaw - home.yaw);
      tw = D.tween(T, t => {
        const k = D.ease(clamp(t * T / 900, 0, 1));
        look = { yaw: home.yaw + dy * (1 - k), pitch: mix(from.pitch, home.pitch, k) };
        wave(t); draw();
      });
    },
    print() { look = { ...home }; Object.values(tags).forEach(e => e.classList.add("on")); labels(1920, 1080); }
  });

  D.later.push({
    for: [1, 2], async run() {
      pano = await D.Pano.create(canvas, await D.load("pano_opening"));
      if (!pano) return;
      if (on === 1) { one.classList.add("gl"); draw(); run(); }
      const img = new Image(); img.src = await D.load("mask_opening"); await img.decode();
      const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255), colors = [];
      for (const g in N.mask.codes) colors[N.mask.codes[g]] = hex(N.mask.colors[g]);
      pano.addMask(img, colors);
      if (on === 2) two.classList.add("gl");
      draw();
    }
  });
});
