/* Scenes 7 to 9: two photos of one place, the twist, and three models at one canal. */
DECK.make(N => {
  "use strict";
  const D = DECK, { $, $$, mix } = D, S = ["Mapillary", "Panoramax"];

  /* ------------------------------------------------------------ 7. curtain and strips */
  {
    const el = $("#s7"), box = $(".cmp-box", el), handle = $(".handle", el), cut = $(".s7-cut", el), ids = Object.keys(N.pairs), strips = $(".strips", el), bars = $(".bars", el), COUNT = 9;
    let x = 50, tw = null, busy = 0;
    const set = v => { x = D.clamp(v, 0, 100); box.style.setProperty("--x", `${x}%`); handle.setAttribute("aria-valuenow", Math.round(x)); handle.setAttribute("aria-valuetext", `${Math.round(x)}% Mapillary`); };
    for (let i = 0; i < COUNT; i++) {
      const s = document.createElement("i"), b = document.createElement("i");
      s.style.setProperty("--i", i); b.style.setProperty("--i", i); b.className = i % 2 ? "pnx" : "mly"; s.className = b.className;
      strips.append(s); bars.append(b);
    }
    const thumbs = ids.map((id, i) => {
      const b = document.createElement("button"), im = new Image(); b.type = "button"; b.setAttribute("aria-label", `Place ${i + 1}`); im.src = `img/${id}_mly.jpg`; im.alt = "";
      b.append(im); b.onclick = () => pick(i); $(".thumbs", el).append(b); return b;
    });
    function pick(i) {
      const id = ids[i], p = N.pairs[id], years = S.map(s => +p.credit[s].date.slice(0, 4));
      $(".m", el).src = `img/${id}_mly.jpg`; $(".p", el).src = `img/${id}_pnx.jpg`;
      $$("i", strips).forEach((s, k) => { s.style.backgroundImage = k % 2 ? `url(img/${id}_pnx.jpg)` : "none"; });
      $(".s7-gap", el).textContent = `Cameras ${p.distance_m.toFixed(0)} m apart, photos from ${years[0]} and ${years[1]}.`;
      $$(".cmp-foot .cap", el).forEach((c, k) => { const q = p.credit[S[k]]; c.replaceChildren(D.link(`${q.author}, ${q.date}`, q.url), ", ", D.link(q.license, q.license_url)); });
      thumbs.forEach((b, k) => b.setAttribute("aria-pressed", k === i));
    }
    pick(0); set(50);
    let drag = false;
    const move = e => { const r = box.getBoundingClientRect(); set(100 * (e.clientX - r.left) / r.width); };
    box.addEventListener("pointerdown", e => { if (D.step === 0 && e.button === 0) { if (tw) tw.stop(); drag = true; box.setPointerCapture(e.pointerId); if (e.target.closest(".handle")) move(e); } });
    box.addEventListener("pointermove", e => { if (drag) move(e); });
    for (const t of ["pointerup", "pointercancel"]) box.addEventListener(t, () => { drag = false; });
    handle.addEventListener("keydown", e => {
      const d = { ArrowLeft: -4, ArrowDown: -4, ArrowRight: 4, ArrowUp: 4 }[e.key];
      if (d) { e.preventDefault(); set(x + d); } else if (e.key === "Home") set(0); else if (e.key === "End") set(100);
    });
    cut.onclick = () => D.go(D.at, D.step ? 0 : 1, true);
    D.scene(7, {
      steps: 2,
      show(step, { animate, entering }) {
        if (tw) tw.stop(); clearTimeout(busy); busy = 0;
        cut.textContent = step ? "Put it back together" : "Cut into strips";
        const a = entering ? 100 : x, b = step ? 100 : 50;
        if (!animate || D.reduced) { tw = null; set(b); return; }
        tw = D.tween(entering ? 1500 : 600, t => set(mix(a, b, D.ease(t))));
        if (step) busy = setTimeout(() => { busy = 0; }, 1300);
      },
      busy: () => !!busy || (!!tw && tw.running),
      finish() { if (tw) tw.finish(); if (busy) { clearTimeout(busy); busy = 0; el.classList.add("jump"); void el.offsetWidth; requestAnimationFrame(() => el.classList.remove("jump")); } },
      leave() { drag = false; }, drags: t => D.step === 0 && box.contains(t), print() { set(100); }
    });
  }

  /* ------------------------------------------------------------ 8. the twist */
  {
    const el = $("#s8"), T = N.twist, sides = $$(".side", el), canvas = $("canvas", el);
    let pano = null, tw = null, turned = 0, lock = 0;
    const draw = () => { if (pano) { const w = canvas.clientWidth, h = canvas.clientHeight; pano.draw({ x: w / 2, y: h / 2, unit: w / 2, d: 0, pitch: 0, yaw: T.yaw + T.turn * turned }); } };
    const wide = e => { const r = document.createRange(); r.selectNodeContents(e); const p = e.parentNode; return r.getBoundingClientRect().width / (p.getBoundingClientRect().width / p.offsetWidth || 1); };
    /* Where the numbers stand before the photos open: large, in the middle of each half */
    function layout() {
      sides.forEach((s, i) => {
        const n = $(".num", s), w = $(".what", s), a = D.box(n, el), b = D.box(w, el), k = D.tall ? 3.2 : 4, q = D.tall ? 1.1 : 1.35, nw = wide($(".cap", w));
        const cx = D.tall ? innerWidth / 2 : innerWidth * (i ? .72 : .28), cy = D.tall ? innerHeight * (i ? .7 : .34) : innerHeight * .5, set = (e, p, v) => e.style.setProperty(p, v);
        set(n, "--ns", k); set(n, "--nx", `${cx - k * a.w / 2 - a.x}px`); set(n, "--ny", `${cy - k * a.h / 2 - a.y}px`);
        set(w, "--bx", `${(nw - wide($("b", w))) / 2}px`); set(w, "--ws", q); set(w, "--wx", `${cx - q * nw / 2 - b.x}px`); set(w, "--wy", `${cy + k * a.h / 2 - b.y + 6}px`);
      });
    }
    const snap = () => { el.classList.add("jump"); void el.offsetWidth; requestAnimationFrame(() => el.classList.remove("jump")); };
    D.scene(8, {
      steps: 3,
      show(step, { animate, entering, from }) {
        if (tw) tw.stop(); tw = null; clearTimeout(lock); lock = 0;
        if (entering) { el.classList.add("jump"); layout(); void el.offsetWidth; if (animate) el.classList.remove("jump"); }
        const b = step === 2 ? 1 : 0, a = turned;
        el.classList.toggle("gl", !!pano && !D.reduced && (step === 2 || a > 0));
        const settle = () => { turned = b; draw(); if (!b) el.classList.remove("gl"); };
        if (!animate || D.reduced || !pano || a === b) { settle(); if (step === 1 && animate && from === 0) lock = setTimeout(() => { lock = 0; }, 1600); }
        else tw = D.tween(b ? 2200 : 700, t => { turned = mix(a, b, D.ease(t)); draw(); }, settle);
      },
      busy: () => lock > 0 || (!!tw && tw.running),
      finish() { if (lock) { clearTimeout(lock); lock = 0; snap(); } if (tw) tw.finish(); },
      resize() { el.classList.add("jump"); layout(); draw(); void el.offsetWidth; el.classList.remove("jump"); }
    });
    D.later.push({ for: [8], async run() {
      pano = await D.Pano.create(canvas, await D.load("pano_twist")); draw();
      if (pano && D.now.id === 8 && D.step === 2 && !D.reduced) { turned = 1; el.classList.add("gl"); draw(); }
    } });
  }

  /* ------------------------------------------------------------ 9. three models, one canal */
  {
    const el = $("#s9"), pic = $(".s9-pic", el), list = $(".s9-list", el), files = [...N.models.map(m => `canal_${m.key}`), "canal_disagree"];
    const alt = [...N.models.map(m => `Mask by ${m.label}`), "Dark photo, orange where the models disagree"];
    const layers = files.map((f, i) => { const im = new Image(); im.src = `img/${f}.jpg`; im.alt = alt[i]; im.className = "layer"; pic.append(im); return im; });
    const rows = [...N.models.map(m => [m.label, `${N.water[m.key].toFixed(0)}%`]), ["Where they disagree", ""]].map(([t, v], i) => {
      const b = document.createElement("button"), s = document.createElement("span"), w = document.createElement("b"); b.type = "button"; s.textContent = t; w.textContent = v; b.append(s, w); b.onclick = () => D.go(D.at, i, true); list.append(b); return b;
    });
    const key = (names) => { $(".s9-key", el).innerHTML = names.map(([t, c]) => `<li style="--c:${c}">${t}</li>`).join(""); }, C = N.mask.colors;
    let lock = 0;
    D.scene(9, {
      steps: 4,
      show(step, { animate }) {
        clearTimeout(lock); lock = 0;
        layers.forEach((l, i) => l.classList.toggle("in", i <= step));
        rows.forEach((b, i) => b.setAttribute("aria-pressed", i === step));
        key(step < 3 ? ["water", "building", "ground", "sky", "greenery", "other"].map(g => [g, C[g]]) : [["all agree", "#39424d"], ["one model differs", "#ff9e1a"], ["all differ", "#fff7d1"]]);
        if (animate && !D.reduced) lock = setTimeout(() => { lock = 0; }, 1100);
      },
      busy: () => !!lock, print() { this.show(3, {}); },
      finish() { if (lock) { clearTimeout(lock); lock = 0; el.classList.add("jump"); void el.offsetWidth; requestAnimationFrame(() => el.classList.remove("jump")); } }
    });
  }
});
