/* Streets as light. Every piece of about 10 m knows the month when each source first had a photo of it. */
(function () {
  "use strict";
  const VS = `#version 300 es
in vec2 corner; in vec2 pos; in vec4 info;      // info = angle, length, month Mapillary, month Panoramax
uniform mat4 mvp; uniform vec2 view; uniform float now, width, px, half_; uniform highp int layer;
out vec2 at; out vec3 col; out float power;
const vec3 M = vec3(.2, .549, .929), P = vec3(.906, .4, .141), B = vec3(1.), N = vec3(.224, .259, .302);
void main() {
  bool m = info.z < 254.5 && info.z <= now, p = info.w < 254.5 && info.w <= now;
  int state = m && p ? 3 : p ? 2 : m ? 1 : 0;
  float age = now - (m && p ? max(info.z, info.w) : m ? info.z : info.w);
  float flash = state == 0 ? 0. : exp(-max(age, 0.) * .55);
  bool show = layer == 0 ? state == 0 : layer == 4 ? state > 0 : state == layer;
  if (!show) { gl_Position = vec4(2., 2., 2., 1.); return; }
  float a = info.x * 0.01745329;
  vec2 dir = vec2(sin(a), cos(a)) * (info.y * .5 + 6.);
  vec4 c0 = mvp * vec4(pos - dir, 0., 1.), c1 = mvp * vec4(pos + dir, 0., 1.);
  vec2 s0 = c0.xy / c0.w * view, s1 = c1.xy / c1.w * view, t = s1 - s0;
  t = length(t) > .001 ? normalize(t) : vec2(1., 0.);
  vec4 c = corner.y < 0. ? c0 : c1;
  float w = (width * px / c.w) * (layer == 4 ? 1. + 1.1 * flash : 1. + .7 * flash);
  w = max(w, .8);
  vec2 off = vec2(-t.y, t.x) * corner.x * (w + 1.) + t * corner.y * (layer == 4 ? w * .35 : 0.);
  gl_Position = vec4(c.xy + off / view * c.w, 0., c.w);
  at = vec2(corner.x * (w + 1.), w);
  col = state == 3 ? B : state == 2 ? P : state == 1 ? M : N;
  col = mix(col, vec3(1.), layer == 4 ? 0. : flash * .5);
  float edge = max(abs(pos.x), abs(pos.y)) / half_;
  power = (1. - smoothstep(.96, 1., edge)) * (layer == 4 ? .42 + .5 * flash : 1.);
}`;
  const FS = `#version 300 es
precision highp float; in vec2 at; in vec3 col; in float power; uniform highp int layer; out vec4 o;
void main() {
  float x = abs(at.x), a = layer == 4 ? exp(-3.2 * abs(x) / at.y) * smoothstep(1., .55, abs(x) / at.y) : clamp(at.y + .5 - x, 0., 1.);
  a *= power; o = vec4(col * a, a);
}`;
  const GVS = `#version 300 es
in vec2 corner; uniform mat4 mvp; uniform float half_; out vec2 uv; void main() { uv = corner * .5 + .5; gl_Position = mvp * vec4(corner * half_, 0., 1.); }`;
  const GFS = `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D tex; out vec4 o; void main() { o = texture(tex, uv); }`;

  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const mul = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };

  /* cam: tx, ty = the point in the middle (dm), dist (dm), tilt (0 = from above) and turn in degrees, sx, sy = shift of the picture (-1..1) */
  function matrix(cam, aspect) {
    const r = Math.PI / 180, f = 1 / Math.tan(17 * r), a = cam.turn * r, b = cam.tilt * r, n = cam.dist * .05, z = cam.dist * 5;
    const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
    const move = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -cam.tx, -cam.ty, 0, 1];
    const turn = [ca, sa, 0, 0, -sa, ca, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
    const tilt = [1, 0, 0, 0, 0, cb, -sb, 0, 0, sb, cb, 0, 0, 0, -cam.dist, 1];
    const proj = [f / aspect, 0, 0, 0, 0, f, 0, 0, -cam.sx, -cam.sy, (z + n) / (n - z), -1, 0, 0, 2 * z * n / (n - z), 0];
    return mul(proj, mul(tilt, mul(turn, move)));
  }

  DECK.CityMap = class {
    static create(canvas, data) {
      const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
      return gl ? new DECK.CityMap(canvas, gl, data) : null;
    }
    constructor(canvas, gl, data) {
      this.canvas = canvas; this.gl = gl; this.data = data; this.n = data.n;
      this.lines = DECK.compile(gl, VS, FS, ["corner", "pos", "info"]);
      this.ground = DECK.compile(gl, GVS, GFS, ["corner"]);
      const buf = (index, size, type, arr, per) => {
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(index); gl.vertexAttribPointer(index, size, type, false, 0, 0); gl.vertexAttribDivisor(index, per);
      };
      buf(0, 2, gl.FLOAT, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), 0);
      const x = new Int16Array(bytes(data.x).buffer), y = new Int16Array(bytes(data.y).buffer), pos = new Int16Array(2 * this.n), info = new Uint8Array(4 * this.n);
      [data.a, data.l, data.Mapillary, data.Panoramax].forEach((s, k) => bytes(s).forEach((v, i) => { info[4 * i + k] = v; }));
      for (let i = 0; i < this.n; i++) { pos[2 * i] = x[i]; pos[2 * i + 1] = y[i]; }
      buf(1, 2, gl.SHORT, pos, 1); buf(2, 4, gl.UNSIGNED_BYTE, info, 1);
      this.water();
    }
    water() {
      const { gl, data } = this, S = 2048, c = document.createElement("canvas"), g = c.getContext("2d");
      c.width = c.height = S; g.fillStyle = "#16283d"; g.beginPath();
      for (const poly of data.water) for (const ring of poly) {
        for (let i = 0; i < ring.length; i += 2) g[i ? "lineTo" : "moveTo"]((ring[i] / data.half + 1) / 2 * S, (ring[i + 1] / data.half + 1) / 2 * S);
        g.closePath();
      }
      g.fill("evenodd");
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    }
    draw(cam, now, scale) {
      const { gl, canvas, lines, ground, data } = this, k = DECK.fit(canvas), W = canvas.width, H = canvas.height, m = matrix(cam, W / H);
      gl.viewport(0, 0, W, H); gl.clearColor(.051, .067, .09, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND);
      gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.useProgram(ground.p); gl.uniformMatrix4fv(ground.u.mvp, false, m); gl.uniform1f(ground.u.half_, data.half); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.useProgram(lines.p); gl.uniformMatrix4fv(lines.u.mvp, false, m); gl.uniform2f(lines.u.view, W / 2, H / 2);
      gl.uniform1f(lines.u.now, now); gl.uniform1f(lines.u.half_, data.half); gl.uniform1f(lines.u.px, cam.dist * k * scale);
      const pass = (layer, width) => { gl.uniform1i(lines.u.layer, layer); gl.uniform1f(lines.u.width, width); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, this.n); };
      pass(0, .75);
      gl.blendEquation(gl.MAX); pass(4, 17);              // the glow keeps the brightest colour: blue and orange never add up to a false white
      gl.blendEquation(gl.FUNC_ADD); pass(1, 1.7); pass(2, 1.7); pass(3, 1.7);
    }
  };

  /* The same streets on a flat 2D canvas: for the eight discs, and for browsers without WebGL.
     state(i) = 0 no photo, 1 Mapillary, 2 Panoramax, 3 both */
  const seen = {};
  DECK.streets = async function (city) {
    if (seen[city]) return seen[city];
    const d = await DECK.load(`map_${city}`), x = new Int16Array(bytes(d.x).buffer), y = new Int16Array(bytes(d.y).buffer), a = bytes(d.a), l = bytes(d.l);
    return seen[city] = { n: d.n, half: d.half, water: d.water, x, y, m: bytes(d.Mapillary), p: bytes(d.Panoramax), fresh: bytes(d.fresh),
      dx: Float32Array.from(a, (v, i) => Math.sin(v * Math.PI / 180) * (l[i] / 2 + 4)), dy: Float32Array.from(a, (v, i) => Math.cos(v * Math.PI / 180) * (l[i] / 2 + 4)) };
  };
  DECK.flat = function (canvas, s, size, state, round = true) {
    const g = canvas.getContext("2d"), k = size / 2 / s.half, X = v => size / 2 + v * k, Y = v => size / 2 - v * k, lw = size / 540;
    canvas.width = canvas.height = size;
    g.save();
    if (round) { g.beginPath(); g.arc(size / 2, size / 2, size / 2 - 1, 0, 7); g.fillStyle = "#10161f"; g.fill(); g.clip(); }
    g.fillStyle = "#16283d"; g.beginPath();
    for (const poly of s.water) for (const ring of poly) { for (let i = 0; i < ring.length; i += 2) g[i ? "lineTo" : "moveTo"](X(ring[i]), Y(ring[i + 1])); g.closePath(); }
    g.fill("evenodd");
    const path = [0, 1, 2, 3].map(() => new Path2D());
    for (let i = 0; i < s.n; i++) { const q = path[state(i)]; q.moveTo(X(s.x[i] - s.dx[i]), Y(s.y[i] - s.dy[i])); q.lineTo(X(s.x[i] + s.dx[i]), Y(s.y[i] + s.dy[i])); }
    const draw = (q, color, w, alpha) => { g.strokeStyle = color; g.lineWidth = w * lw; g.globalAlpha = alpha; g.stroke(q); };
    draw(path[0], "#39424d", 1, 1);
    for (const [q, c] of [[1, "#338ced"], [2, "#e76624"], [3, "#ffffff"]]) for (const [w, al] of [[8, .10], [4.4, .2], [1.8, 1]]) draw(path[q], c, w, al);
    g.restore();
  };
})();
