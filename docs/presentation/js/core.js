/* The deck: data loading, scenes, steps, keys, notes, print. No libraries. */
(function () {
  "use strict";
  const store = {}, waiting = {}, scenes = [], makers = [];
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let at = -1, step = 0, second = null, began = 0;

  const D = window.DECK = {
    $, $$, scenes, N: null, later: [],
    clock: () => performance.now(),                       // tests replace this to look at the middle of an animation
    get reduced() { return still.matches; },
    get at() { return at; }, get step() { return step; }, get now() { return scenes[at]; },
    get tall() { return !D.printing && innerWidth < innerHeight; },

    /* data files call DECK.data(name, value). They are plain scripts, so they also work from file:// */
    data(name, value) { store[name] = value; (waiting[name] || []).forEach(w => w[0](value)); delete waiting[name]; },
    load(name) {
      if (name in store) return Promise.resolve(store[name]);
      return new Promise((ok, fail) => {
        if (waiting[name]) return void waiting[name].push([ok, fail]);
        waiting[name] = [[ok, fail]];
        const s = document.createElement("script");
        s.src = `data/${name}.js`; s.async = true;
        s.onerror = () => { (waiting[name] || []).forEach(w => w[1](new Error(`${name} is missing`))); delete waiting[name]; };
        document.head.append(s);
      });
    },

    /* One running animation. finish() jumps to the end, so every key press can cut it short. */
    tween(ms, draw, done) {
      const t0 = D.clock(); let raf = 0, over = false;
      const end = () => { if (over) return; over = true; cancelAnimationFrame(raf); draw(1); done && done(); };
      const tick = () => {
        if (over) return;
        const t = (D.clock() - t0) / ms;
        if (t >= 1) return end();
        draw(Math.max(0, t)); raf = requestAnimationFrame(tick);
      };
      if (ms <= 0) end(); else tick();
      return { finish: end, stop() { over = true; cancelAnimationFrame(raf); }, get running() { return !over; } };
    },
    ease: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
    mix: (a, b, t) => a + (b - a) * t,
    clamp: (v, a, b) => Math.max(a, Math.min(b, v)),
    /* Place of an element inside its scene, without the transforms that are running on it */
    box(e, root) { let x = 0, y = 0; for (let k = e; k && k !== root; k = k.offsetParent) { x += k.offsetLeft; y += k.offsetTop; } return { x, y, w: e.offsetWidth, h: e.offsetHeight }; },

    /* Numbers: path in data/numbers.js and a format */
    get: path => path.split(".").reduce((o, k) => o[k], D.N),
    num(v, f) {
      const sign = v => (v > 0 ? "+" : "") + v.toFixed(1);
      return { "0": () => v.toFixed(0), "1": () => v.toFixed(1), "%": () => `${v.toFixed(0)}%`, "int": () => v.toLocaleString("en-US"), "+1": () => sign(v), "ci": () => `[${sign(v.low)}, ${sign(v.high)}]` }[f]();
    },
    fill(root = document) {
      $$("[data-n]", root).forEach(el => { const [p, f] = el.dataset.n.split("|"); el.textContent = D.num(D.get(p), f); });
      $$("[data-credit]", root).forEach(el => {
        const c = D.get(el.dataset.credit), short = el.closest(".side, .ball");
        el.replaceChildren(D.link(`${short ? "" : `${c.city}, ${c.source}, `}${c.author}, ${c.date}`, c.url), ", ", D.link(c.license, c.license_url));
      });
    },
    link(text, url) { const a = document.createElement("a"); a.textContent = text; a.href = url; a.target = "_blank"; a.rel = "noopener"; return a; },

    make(f) { makers.push(f); },
    scene(id, def) { scenes.push(Object.assign({ id, el: $("#s" + id), steps: 1, cut: [], show() {}, leave() {}, finish() {}, busy: () => false, resize() {}, print() {} }, def)); },
    /* Two scenes can share one WebGL picture: the canvas moves to the scene that needs it */
    host(canvas, el) { const s = $(".stage", el); if (canvas.parentNode !== s) s.append(canvas); },

    /* Show scene i at a step. animate = false puts it straight into its final state. */
    go(i, s, animate) {
      if (i < 0 || i >= scenes.length) return;
      const next = scenes[i], old = scenes[at];
      s = Math.max(0, Math.min(next.steps - 1, s));
      const entering = old !== next, from = entering ? -1 : step, prev = entering && old ? old.id : 0;
      if (old && entering) { old.finish(); old.leave(); old.el.classList.remove("on"); }
      at = i; step = s;
      next.el.classList.toggle("jump", !animate);
      if (entering) next.el.classList.toggle("cut", next.cut.includes(prev));       // same picture on both sides: no fade
      next.el.dataset.step = s;
      next.show(s, { animate: !!animate, entering, from, prev });
      next.el.classList.add("on");
      if (!animate) { void next.el.offsetWidth; requestAnimationFrame(() => next.el.classList.remove("jump")); }
      $$("#progress a").forEach((a, k) => { a.classList.toggle("done", k <= i); k === i ? a.setAttribute("aria-current", "step") : a.removeAttribute("aria-current"); });
      const hash = `#${next.id}` + (next.steps > 1 ? `.${s}` : "");
      if (location.hash !== hash) history.replaceState(null, "", hash);
      notes();
    },
    next() {
      const c = scenes[at];
      if (c.busy()) return c.finish();
      if (step < c.steps - 1) return D.go(at, step + 1, true);
      if (at < scenes.length - 1) D.go(at + 1, 0, true);
    },
    prev() {
      const c = scenes[at];
      c.finish();
      if (step > 0) return D.go(at, step - 1, true);
      if (at > 0) D.go(at - 1, scenes[at - 1].steps - 1, false);
    },
    redraw() { scenes[at].resize(); },

    /* #8 opens the finished scene, #8.0 its first step */
    fromHash() {
      const m = /^#(\d+)(?:\.(\d+))?$/.exec(location.hash), i = m ? scenes.findIndex(s => s.id === +m[1]) : -1;
      if (i < 0) return D.go(0, 0, false);
      D.go(i, m[2] ? +m[2] : i === 0 ? 0 : scenes[i].steps - 1, false);
    },

    async start() {
      D.N = await D.load("numbers");
      D.fill();
      await document.fonts.ready;
      makers.forEach(f => f(D.N));
      const nav = $("#progress"), all = $("#overview");
      scenes.forEach((s, i) => {
        const name = s.el.getAttribute("aria-label"), a = document.createElement("a"), b = document.createElement("button"), pic = document.createElement("img");
        a.href = "#" + s.id; a.setAttribute("aria-label", `Scene ${s.id}: ${name}`);
        a.onclick = e => { e.preventDefault(); D.go(i, 0, true); };
        nav.append(a);
        b.type = "button"; pic.alt = ""; pic.dataset.src = `img/thumbs/${String(s.id).padStart(2, "0")}.jpg`;
        b.append(pic, `${s.id}. ${name}`); b.onclick = () => { sheet(); D.go(i, 0, true); };
        all.append(b);
      });
      addEventListener("hashchange", D.fromHash);
      let wait = 0;
      addEventListener("resize", () => { if (D.printing) return; cancelAnimationFrame(wait); wait = requestAnimationFrame(D.redraw); });
      keys(); pointer(); printing(); D.fromHash();
      document.body.classList.add("up");
      // the heavy files come after the first picture, those of the scene on screen first
      const id = D.now.id;
      for (const l of D.later.sort((a, b) => b.for.includes(id) - a.for.includes(id))) await l.run().catch(console.warn);
      await Promise.all($$("#deck img").map(i => i.decode().catch(() => {})));
      await warm();
      D.ready = true;
    }
  };

  /* The first show of a scene costs up to 0.4 s, because the browser has to send its pictures to the graphics card.
     So every scene is drawn once, almost transparent, while the first one is still on the screen. */
  async function warm() {
    for (const s of scenes) {
      if (s === scenes[at] || document.hidden) continue;
      s.el.classList.add("warm");
      await new Promise(r => setTimeout(r, 130));               // large pictures are decoded a few frames later
      s.el.classList.remove("warm");
    }
  }

  /* ------------------------------------------------------------ keys and pointer */
  function sheet(id) {
    for (const s of $$(".sheet")) s.hidden = s.id !== id || !s.hidden;
    const open = $(".sheet:not([hidden])");
    if (open && open.id === "overview") { $$("img", open).forEach(i => { i.src = i.dataset.src; }); $$("button", open)[at].focus(); }
    return !!open;
  }
  function press(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target, own = t.matches ? s => t.matches(s) : () => false, open = $(".sheet:not([hidden])"), k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === "Escape") { if (open) sheet(); else if (scenes[at].escape) scenes[at].escape(); return; }
    if (k === "o") return void sheet("overview");
    if (k === "?") return void sheet("help");
    if (open) {
      const b = $$("button", open), i = b.indexOf(document.activeElement), row = getComputedStyle(open).gridTemplateColumns.split(" ").length, d = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: row, ArrowUp: -row }[k];
      if (d && b[i + d]) { e.preventDefault(); b[i + d].focus(); }
      return;
    }
    if (own("input[type=range], [role=slider], select") && /^(Arrow|Home|End)/.test(k)) return;
    if (k === " " && own("button, a, select")) return;
    if (["ArrowRight", "PageDown", " "].includes(k)) { e.preventDefault(); if (!e.repeat) D.next(); }
    else if (["ArrowLeft", "PageUp"].includes(k)) { e.preventDefault(); if (!e.repeat) D.prev(); }
    else if (own("select")) return;
    else if (k === "f") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
    else if (k === "n") { $("#notes").hidden = !$("#notes").hidden; notes(); }
    else if (k === "p") speaker();
    else if (scenes[at].key) scenes[at].key(k);
  }
  function keys() {
    addEventListener("keydown", press);
    $("#ask").onclick = () => sheet("help");
    $("#help").onclick = () => sheet();
  }
  /* A click goes on, a drag does not. A swipe changes the scene, except where a drag has its own meaning. */
  function pointer() {
    let p = null;
    const own = t => t.closest("a, button, input, select, [role=slider], .sheet, #notes");
    addEventListener("pointerdown", e => { p = e.isPrimary && !own(e.target) && e.button === 0 ? { x: e.clientX, y: e.clientY, target: e.target } : null; });
    addEventListener("pointercancel", () => { p = null; });
    addEventListener("pointerup", e => {
      if (!p || !e.isPrimary) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y, s = scenes[at], drags = s.drags && s.drags(p.target);
      p = null;
      if (Math.hypot(dx, dy) < 8) return e.clientX < innerWidth * .12 ? D.prev() : D.next();
      if (!drags && e.pointerType === "touch" && Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) dx < 0 ? D.next() : D.prev();
    });
    // a control keeps the focus after a mouse drag, and then a clicker would move the control and not the talk
    const free = () => { const a = document.activeElement; if (a && a.matches("input[type=range], [role=slider], #deck button")) a.blur(); };
    addEventListener("pointerup", () => setTimeout(free));
    addEventListener("change", e => { if (e.target.matches("select") && !e.target.matches(":focus-visible")) e.target.blur(); });
  }

  /* ------------------------------------------------------------ speaker notes: a panel, or a second window for the laptop screen */
  const mmss = s => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
  function notes() {
    const c = scenes[at], sec = s => +$(".note", s.el).dataset.sec, sum = scenes.slice(0, at + 1).reduce((a, s) => a + sec(s), 0);
    const text = $(".note", c.el).textContent, next = scenes[at + 1];
    const head = `${c.id} of ${scenes.length}. About ${sec(c)} s, finish by ${mmss(sum)}`;
    const box = $("#notes");
    if (!box.hidden) { const h = document.createElement("p"), t = document.createElement("p"); h.className = "cap"; h.textContent = head; t.textContent = text; box.replaceChildren(h, t); }
    if (second && !second.closed) {
      const d = second.document, set = (id, v) => { d.getElementById(id).textContent = v; };
      set("head", head + (c.steps > 1 ? `. Step ${step + 1} of ${c.steps}` : "")); set("text", text); set("next", next ? "Next: " + next.el.getAttribute("aria-label") : "The end");
    }
  }
  function speaker() {
    second = open("", "deck-notes", "width=760,height=560");
    if (!second) { $("#notes").hidden = false; return notes(); }
    began = Date.now();
    second.document.body.innerHTML = `<title>Speaker notes</title><style>body{margin:0;padding:32px;background:#0d1117;color:#f0f3f6;font:28px/1.45 "Segoe UI",sans-serif}#head,#next{color:#aab3bd;font-size:18px}#time{font-size:44px;font-weight:700}</style><div id="time"></div><p id="head"></p><p id="text"></p><p id="next"></p>`;
    second.onkeydown = e => { e.preventDefault(); press(e); };
    const tick = setInterval(() => { if (second.closed) return clearInterval(tick); second.document.getElementById("time").textContent = mmss((Date.now() - began) / 1000); }, 500);
    notes();
  }

  /* ------------------------------------------------------------ print: every scene on its own page, finished */
  function printing() {
    addEventListener("beforeprint", () => {
      if (D.printing) return;
      scenes[at].finish(); D.printing = true;
      document.body.classList.add("printing");
      for (const s of scenes) { s.el.classList.add("jump"); s.el.classList.remove("gl"); s.el.dataset.step = s.printStep ?? s.steps - 1; s.print(); }
    });
    addEventListener("afterprint", () => {
      D.printing = false; document.body.classList.remove("printing");
      $$(".print-still").forEach(e => e.remove());
      const i = at, s = step; at = -1;
      scenes.forEach(x => { x.el.classList.remove("jump", "on"); if (x.printed) x.printed(); });
      D.go(i, s, false);
    });
  }
  /* A picture of a WebGL canvas for the printer */
  D.snapshot = (el, canvas) => { const i = new Image(); i.className = "print-still full"; i.src = canvas.toDataURL("image/jpeg", .9); $(".stage", el).append(i); };
})();
