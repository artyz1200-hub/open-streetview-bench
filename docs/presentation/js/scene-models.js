/* Scenes 10 to 13: accuracy and speed, advice, limits, the end. */
DECK.make(N => {
  "use strict";
  const D = DECK, { $, $$ } = D, make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };

  /* ------------------------------------------------------------ 10. each model is one mark that breaks up into six classes */
  {
    const el = $("#s10"), plot = $(".plot", el), M = N.models, X = [0, 9], Y0 = [72, 90];
    const classes = Object.keys(M[0].iou).sort((a, b) => spread(b) - spread(a));
    function spread(k) { const v = M.map(m => m.iou[k]); return Math.max(...v) - Math.min(...v); }
    const px = s => 100 * (s - X[0]) / (X[1] - X[0]), py = v => 100 - 100 * (v - Y0[0]) / (Y0[1] - Y0[0]), qx = v => 100 * (v - 50) / 50, qy = i => 100 * (i + .5) / classes.length;
    const pos = (e, x, y) => { e.style.setProperty("--x", x.toFixed(3)); e.style.setProperty("--y", y.toFixed(3)); return e; };
    const axes = [0, 1].map(k => { const a = make("div", "axes"); a.dataset.at = k; plot.append(a); return a; });
    for (const v of [75, 80, 85, 90]) axes[0].append(pos(make("i", "hline"), 0, py(v)), pos(make("span", "ylab", `${v}%`), 0, py(v)));
    for (const v of [0, 2, 4, 6, 8]) axes[0].append(pos(make("span", "xlab", v ? `${v} s` : "0"), px(v), 100));
    axes[0].append(make("span", "xname", "seconds per photo"), make("span", "yname", "accuracy: mean IoU"));
    for (const v of [50, 60, 70, 80, 90, 100]) axes[1].append(pos(make("i", "vline"), qx(v), 0), pos(make("span", "xlab", `${v}%`), qx(v), 100));
    classes.forEach((c, i) => {
      const v = M.map(m => m.iou[c]), bar = pos(make("i", "range"), qx(Math.min(...v)), qy(i)); bar.style.setProperty("--w", qx(Math.max(...v)) - qx(Math.min(...v)));
      axes[1].append(bar, pos(make("span", "class", c), 0, qy(i)));
      if (spread(c) > 15) M.forEach((m, j) => axes[1].append(pos(make("span", "val", m.iou[c].toFixed(0)), qx(m.iou[c]) , qy(i))));
    });
    M.forEach((m, j) => {
      const err = pos(make("i", "err"), px(m.seconds), py(m.high)); err.style.setProperty("--h", py(m.low) - py(m.high)); err.style.setProperty("--c", m.color); axes[0].append(err);
      const right = m.seconds > 6, t = pos(make("div", "name" + (right ? " left" : "")), px(m.seconds), py(m.miou));
      t.append(make("b", "", m.label), make("span", "", `${m.miou.toFixed(1)}% [${m.low.toFixed(1)}, ${m.high.toFixed(1)}], ${m.seconds.toFixed(1)} s`)); axes[0].append(t);
      classes.forEach((c, i) => {
        const e = make("i", `mark ${{ o: "round", s: "square", D: "diamond" }[m.mark]}`); e.style.setProperty("--c", m.color); e.title = `${m.label}, ${c}: ${m.iou[c].toFixed(1)}%`;
        e.style.setProperty("--x0", px(m.seconds).toFixed(3)); e.style.setProperty("--y0", py(m.miou).toFixed(3)); e.style.setProperty("--x1", qx(m.iou[c]).toFixed(3)); e.style.setProperty("--y1", (qy(i) + (spread(c) > 15 ? 0 : (j - 1) * 2.6)).toFixed(3));
        e.style.setProperty("--i", i); plot.append(e);
      });
      const k = make("li"); k.append(Object.assign(make("i", `dot ${{ o: "round", s: "square", D: "diamond" }[m.mark]}`)), m.label, make("small", "", `${m.miou.toFixed(1)}%, ${m.seconds.toFixed(1)} s`)); k.firstChild.style.setProperty("--c", m.color); $(".s10-key", el).append(k);
    });
    $("table", el).innerHTML = `<caption>Accuracy and speed</caption><tr><th>Model</th><th>mean IoU</th><th>seconds</th>${classes.map(c => `<th>${c}</th>`).join("")}</tr>` +
      M.map(m => `<tr><th>${m.label}</th><td>${m.miou.toFixed(1)}</td><td>${m.seconds.toFixed(1)}</td>${classes.map(c => `<td>${m.iou[c].toFixed(1)}</td>`).join("")}</tr>`).join("");
    D.scene(10, { steps: 2 });
  }

  /* ------------------------------------------------------------ 11. advice, only from what we measured */
  {
    const el = $("#s11"), q = Object.fromEntries($$("select", el).map(s => [s.dataset.q, s])), pct = v => `${v.toFixed(0)}%`, [ade, city, vis] = N.models;
    Object.keys(N.cities).forEach(c => q.city.append(new Option(c, c)));
    function source() {
      const c = N.cities[q.city.value], age = q.age.value, kind = q.city.value === "Amsterdam" ? "footpath" : "road", what = kind === "road" ? "roads" : "footpaths", when = age === "fresh" ? " with photos from the last 3 years" : "";
      if (!c.Mapillary) return ["Not measured", `We could not measure Mapillary here. Panoramax covers ${pct(c.Panoramax[age][kind])} of the roads${when}.`, ""];
      const [m, p] = [c.Mapillary[age][kind], c.Panoramax[age][kind]], best = m > p ? "Mapillary" : "Panoramax";
      return [`Use ${best}`, `It covers ${pct(Math.max(m, p))} of the ${what}${when}. ${best === "Mapillary" ? "Panoramax" : "Mapillary"} covers ${pct(Math.min(m, p))}.`, best === "Mapillary" ? "mly" : "pnx"];
    }
    const model = () => ({
      fast: [`Use ${city.label}`, `${city.seconds.toFixed(1)} s per photo, ${N.faster.toFixed(1)} times faster than Mask2Former. The accuracy gap is not clear.`],
      green: [`Use ${vis.label}`, `Greenery IoU ${vis.iou.greenery.toFixed(1)}%, against ${city.iou.greenery.toFixed(1)}% and ${ade.iou.greenery.toFixed(1)}%.`],
      water: ["Use Mask2Former or ADE20K", "The Cityscapes model has no water class. We saw this in photos, we did not score it."],
      sell: ["Check the licences first", "SegFormer weights are for non-commercial use only."]
    })[q.need.value];
    function answer() {
      const [a, b, cls] = source(), [c, d] = model(), s = $(".src", el), m = $(".mod", el);
      s.className = `src ${cls}`; $("h2", s).textContent = a; $("p", s).textContent = b; $("h2", m).textContent = c; $("p", m).textContent = d;
      if (D.now && !D.reduced) $(".s11-out", el).animate([{ opacity: .2, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], { duration: 350, easing: "ease-out" });
      $$("select", el).forEach(fit);
    }
    /* A select is as wide as its word, so the sentence reads like a sentence */
    const ruler = make("span", "ruler"); $(".s11-ask", el).append(ruler);
    const fit = s => { ruler.textContent = s.options[s.selectedIndex].text; s.style.width = `calc(${Math.ceil(ruler.offsetWidth)}px + 1em)`; };
    el.addEventListener("change", answer); answer();
    D.scene(11, { show() { $$("select", el).forEach(fit); }, resize() { $$("select", el).forEach(fit); } });
  }

  D.scene(12, {});

  /* ------------------------------------------------------------ 13. the end */
  {
    const el = $("#s13"), repo = $(".repo", el), list = $(".s13-credits ul", el);
    repo.href = N.repo; repo.textContent = N.repo.replace("https://", "");
    const T = N.twist.credit, all = [N.opening.credit, ...Object.values(N.pairs).flatMap(p => Object.values(p.credit)), ...Object.values(T), N.canal.credit];
    const seen = new Set();
    for (const c of all) {
      if (seen.has(c.url)) continue;
      seen.add(c.url);
      const li = make("li", c.source === "Mapillary" ? "mly" : "pnx"); li.append(make("b", "", c.source), ` ${c.city}, `, D.link(`${c.author}, ${c.date}`, c.url), ", ", D.link(c.license, c.license_url)); list.append(li);
    }
    D.scene(13, { steps: 2 });
  }
});
