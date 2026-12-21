/* Scenes 3 to 6: a dark map, the city lights up, eight cities, and what is left when the photos must be fresh. */
DECK.make(N => {
  "use strict";
  const D = DECK, { $, $$, mix } = D, S = ["Mapillary", "Panoramax"], pct = v => `${v.toFixed(0)}%`;
  const canvas = document.createElement("canvas"), Y = N.years, years = Y.last - Y.first + 1, END = 12 * years;
  canvas.className = "full"; canvas.setAttribute("aria-hidden", "true");
  let map = null, glide = 1, now = END, on = 0;
  $(".stage", $("#s3")).append(canvas);

  const scale = () => D.tall ? .62 : Math.min(innerWidth / 1920, innerHeight / 1080);
  function cam(g = D.ease(glide)) {
    return D.tall ? { tx: 0, ty: -300, dist: mix(33000, 34000, g), tilt: mix(38, 30, g), turn: mix(-14, -6, g), sx: 0, sy: -.06 }
      : { tx: 0, ty: mix(-500, -300, g), dist: mix(19000, 22500, g), tilt: mix(56, 46, g), turn: mix(-20, -8, g), sx: .31, sy: .06 };
  }

  /* ------------------------------------------------------------ 3. the question, over the dark city */
  D.scene(3, {
    cut: [4],
    show() { on = 3; glide = 0; D.host(canvas, $("#s3")); this.resize(); },
    leave() { on = 0; },
    resize() { if (map) map.draw(cam(0), -1, scale()); },
    print() { if (map) { D.host(canvas, $("#s3")); map.draw(cam(0), -1, 1); D.snapshot($("#s3"), canvas); } }
  });

  /* ------------------------------------------------------------ 4. the city lights up */
  const el = $("#s4"), input = $("input", el), mly = Y.Paris.Mapillary, pnx = Y.Paris.Panoramax, lead = Y.first + pnx.findIndex((v, i) => v > mly[i]);
  const out = $$("dd", el), label = $(".s4-year", el), button = $(".play", el), icon = $("path", button), flat = $(".flat", el);
  $(".s4-claim", el).textContent = `Mapillary lit Paris first. Panoramax overtook it in ${lead}.`;
  let tw = null, year = 0, paris = null;
  input.min = Y.first; input.max = Y.last;
  $(".ticks", el).innerHTML = Array.from({ length: years }, (_, i) => i % 2 ? "" : `<span class="${i % 4 ? "minor" : ""}" style="left:${100 * i / (years - 1)}%">${Y.first + i}</span>`).join("");
  const svg = $(".curves", el), line = v => "M" + v.map((p, i) => `${i} ${100 - p}`).join("L");
  svg.setAttribute("viewBox", `0 0 ${years - 1} 100`);
  svg.innerHTML = `<defs><clipPath id="past"><rect x="-1" y="-20" height="140" width="0"/></clipPath></defs>` +
    ["later", "past"].map(k => `<g class="${k}"${k === "past" ? ' clip-path="url(#past)"' : ""}><path class="mly" d="${line(mly)}"/><path class="pnx" d="${line(pnx)}"/></g>`).join("");
  const past = $("rect", svg), by = t => i => (paris.m[i] < 255 && paris.m[i] <= t ? 1 : 0) + (paris.p[i] < 255 && paris.p[i] <= t ? 2 : 0);

  /* now = months since the start of the first year. The labels change once a year and show the end of that year. */
  function draw() {
    const i = D.clamp(Math.ceil(now / 12 - 1e-6) - 1, 0, years - 1);
    if (Y.first + i !== year) {
      year = Y.first + i; label.textContent = year; input.value = year; input.setAttribute("aria-valuetext", `${year}: Mapillary ${pct(mly[i])}, Panoramax ${pct(pnx[i])}`);
      out[0].textContent = pct(mly[i]); out[1].textContent = pct(pnx[i]); past.setAttribute("width", i + 1);
      if (!map && paris) D.flat(flat, paris, 1200, by(now), false);
    }
    if (map && on === 4) map.draw(cam(), now >= END ? 1e4 : now, scale());
  }
  const state = () => {
    const run = !!tw && tw.running;
    button.setAttribute("aria-label", run ? "Pause" : "Play"); icon.setAttribute("d", run ? "M5 3h5v18H5zM14 3h5v18h-5z" : "M6 3l15 9-15 9z");
    el.classList.toggle("done", !run && now >= END);
  };
  function play(from) {
    if (tw) tw.stop();
    const g0 = from ? glide : 0;
    tw = D.tween(1100 * (END - from) / 12, t => { now = mix(from, END, t); glide = mix(g0, 1, t); draw(); }, state);
    state();
  }
  const hold = () => { if (tw) tw.stop(); tw = null; };
  button.onclick = () => { if (tw && tw.running) { hold(); state(); } else play(now >= END ? 0 : now); };
  input.oninput = () => { hold(); now = 12 * (input.value - Y.first + 1); draw(); state(); };
  const last = () => { now = END; glide = 1; year = 0; draw(); state(); };
  D.scene(4, {
    cut: [3],
    show(_, { animate, entering }) {
      if (!entering) return;
      on = 4; D.host(canvas, el); hold();
      if (animate && !D.reduced) play(0); else last();
    },
    busy: () => !!tw && tw.running,
    finish() { if (tw && tw.running) tw.finish(); },
    leave() { hold(); on = 0; },
    resize() { draw(); },
    print() { hold(); last(); if (map) { D.host(canvas, el); map.draw(cam(1), 1e4, 1); D.snapshot(el, canvas); } }
  });

  /* ------------------------------------------------------------ 5 and 6. eight discs */
  const cities = ["Paris", "Lyon", "Strasbourg", "Amsterdam", "Vienna", "Zagreb", "Barcelona", "Berlin"], five = $("#s5"), six = $("#s6");
  const share = (c, age, kind = "all") => S.map(s => { const v = N.cities[c][s]; return v ? pct(v[age][kind]) : "not measured"; });
  const caption = (c, age) => { const v = share(c, age); return S.map((s, k) => `<span class="${k ? "pnx" : "mly"}">${s}</span> ${v[k]}`).join(`<i></i>`); };
  const boards = [five, six].map((root, k) => {
    const ul = $(".board", root);
    cities.forEach((c, i) => {
      const li = document.createElement("li"), disc = document.createElement(k ? "div" : "button");
      li.style.setProperty("--i", i); disc.className = "disc"; disc.innerHTML = "<canvas></canvas>".repeat(k ? 2 : 1);
      if (!k) { disc.type = "button"; disc.setAttribute("aria-label", `Open ${c}`); disc.onclick = () => openCity(c, disc); }
      const h = document.createElement("h3"), p = document.createElement("p"); h.textContent = c; p.className = "cap"; p.innerHTML = caption(c, "any");
      li.append(disc, h, p); ul.append(li);
    });
    return ul;
  });
  async function paint() {
    for (const [i, c] of cities.entries()) {
      const s = await D.streets(c), [any, fresh] = $$("canvas", boards[1].children[i]), a = $("canvas", boards[0].children[i]), size = 620;
      D.flat(any, s, size, k => (s.m[k] < 255 ? 1 : 0) + (s.p[k] < 255 ? 2 : 0));
      D.flat(fresh, s, size, k => s.fresh[k]);
      a.width = a.height = size; a.getContext("2d").drawImage(any, 0, 0);
      await new Promise(requestAnimationFrame);
    }
  }

  /* From the city view straight up, until Paris is one disc of eight */
  let zoom = null;
  function rise() {
    const W = innerWidth, H = innerHeight, d = D.box($("canvas", boards[0].children[0]), five), r = d.w / 2, x = d.x + r, y = d.y + r;
    const a = cam(1), f = 1 / Math.tan(17 * Math.PI / 180), b = { tx: 0, ty: 0, dist: f * 7500 * (H / 2) / r, tilt: 0, turn: 0, sx: x / W * 2 - 1, sy: 1 - y / H * 2 };
    five.classList.add("zooming");
    zoom = D.tween(1300, t => {
      const e = D.ease(t), c = {};
      for (const k in a) c[k] = k === "dist" ? Math.exp(mix(Math.log(a[k]), Math.log(b[k]), e)) : mix(a[k], b[k], e);
      map.draw(c, 1e4, scale() * mix(1, .62, e));
      canvas.style.clipPath = `circle(${mix(Math.hypot(W, H), r, Math.min(1, e * 1.02))}px at ${mix(W / 2, x, e)}px ${mix(H / 2, y, e)}px)`;
      if (t > .55) five.classList.add("others");
    }, () => { five.classList.remove("zooming", "others"); canvas.style.clipPath = ""; });
  }
  const box = $(".city", five); let opener = null;
  async function openCity(c, disc) {
    const big = $("canvas", box), s = await D.streets(c), q = D.box(disc, five);
    D.flat(big, s, 1100, k => (s.m[k] < 255 ? 1 : 0) + (s.p[k] < 255 ? 2 : 0));
    const rows = [["Roads", "any", "road"], ["Footpaths", "any", "footpath"], ["Roads, last 3 years", "fresh", "road"], ["Footpaths, last 3 years", "fresh", "footpath"]];
    const photos = S.map(k => N.cities[c][k] ? N.cities[c][k].photos.toLocaleString("en-US") : "not measured");
    $(".city-text", box).innerHTML = `<h2>${c}</h2><table><tr><td></td><th class="mly">Mapillary</th><th class="pnx">Panoramax</th></tr>` +
      rows.map(([t, age, kind]) => `<tr><th>${t}</th>${share(c, age, kind).map(v => `<td>${v}</td>`).join("")}</tr>`).join("") +
      `<tr><th>Photos</th>${photos.map(v => `<td>${v}</td>`).join("")}</tr></table><p class="cap">Share of the length with a photo within 15 m</p>`;
    const to = D.box(big, five);
    big.style.transform = `translate(${q.x - to.x}px, ${q.y - to.y}px) scale(${q.w / to.w})`; void big.offsetWidth; big.style.transform = "";
    box.setAttribute("aria-hidden", "false"); five.classList.add("open"); opener = disc;
  }
  const close = () => { five.classList.remove("open"); box.setAttribute("aria-hidden", "true"); if (opener && opener.matches(":focus-visible")) opener.focus(); };
  D.scene(5, {
    cut: [4, 6],
    show(_, { animate, entering, prev }) {
      if (!entering) return;
      on = 5; close();
      if (animate && prev === 4 && map && !D.reduced) { D.host(canvas, five); rise(); } else five.classList.remove("zooming", "others");
    },
    busy: () => five.classList.contains("open") || (!!zoom && zoom.running),
    finish() { if (zoom) zoom.finish(); if (five.classList.contains("open")) close(); },
    leave() { on = 0; }, escape: close, resize() {}
  });

  let wait = 0;
  const buttons = $$(".seg button", six);
  function age(fresh) {
    six.classList.toggle("fresh", !!fresh);
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", i === fresh));
    cities.forEach((c, i) => { $("p", boards[1].children[i]).innerHTML = caption(c, fresh ? "fresh" : "any"); });
  }
  const settle = () => { clearTimeout(wait); wait = 0; age(1); };
  buttons.forEach((b, i) => { b.onclick = () => { clearTimeout(wait); wait = 0; age(i); }; });
  D.scene(6, {
    cut: [5],
    show(_, { animate, entering }) {
      if (!entering) return;
      if (!animate || D.reduced) return settle();
      age(0); wait = setTimeout(settle, 1500);
    },
    busy: () => !!wait, finish() { if (wait) settle(); }, leave() { clearTimeout(wait); wait = 0; },
    print() { settle(); }
  });

  D.later.push({
    for: [3, 4], async run() {
      paris = await D.streets("Paris");
      map = D.CityMap.create(canvas, await D.load("map_Paris"));
      document.body.classList.toggle("no-gl", !map);
      if (map) map.draw(cam(0), 1e4, scale());                    // the first picture is slow, make it before the scene is shown
      year = 0; draw(); D.redraw();
    }
  }, { for: [5, 6], run: paint });
});
