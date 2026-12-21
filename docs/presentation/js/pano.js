/* A 360 photo on a sphere. One shader goes from a little planet (stereographic) to a normal view (perspective).
   d is the distance of the projection point behind the centre of the sphere: 1 = stereographic, 0 = perspective. */
(function () {
  "use strict";
  const VS = `#version 300 es
in vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }`;
  const FS = `#version 300 es
precision highp float;
uniform sampler2D tex, mask; uniform vec3 pal[9]; uniform float prog[9]; uniform float masked, wide; uniform vec2 centre; uniform float unit, d, yaw, pitch, radius, ball;
out vec4 o;
const float PI = 3.14159265;
int code(ivec2 p, ivec2 s) { return int(texelFetch(mask, ivec2((p.x + s.x) % s.x, clamp(p.y, 0, s.y - 1)), 0).r * 255. / 25. + .5); }
/* A wave for every class: behind the front the photo becomes the colour of its class */
vec3 paint(vec3 col, float u, float w) {
  ivec2 s = textureSize(mask, 0); vec2 p = vec2(fract(u), w) * vec2(s) - .5, f = fract(p); ivec2 i = ivec2(floor(p));
  int c[4] = int[4](code(i, s), code(i + ivec2(1, 0), s), code(i + ivec2(0, 1), s), code(i + ivec2(1, 1), s));
  float g[4] = float[4]((1. - f.x) * (1. - f.y), f.x * (1. - f.y), (1. - f.x) * f.y, f.x * f.y);
  int best = c[0]; float top = 0.;
  for (int a = 0; a < 4; a++) { float sum = 0.; for (int b = 0; b < 4; b++) if (c[b] == c[a]) sum += g[b]; if (sum > top) { top = sum; best = c[a]; } }
  float y = gl_FragCoord.y / wide, x = gl_FragCoord.x / wide + .022 * sin(y * 17.) + .012 * sin(y * 41. + 1.7);
  float d = prog[best] * 1.16 - .08 - x, done = smoothstep(0., .035, d);
  float grey = dot(col, vec3(.299, .587, .114));
  vec3 flat_ = best == 8 ? col * .35 : pal[best] * .82 + grey * .18;
  vec3 o = mix(col, flat_, done);
  return prog[best] < 1. ? o + .55 * exp(-abs(d) * 70.) * step(.001, prog[best]) : o;
}
void main() {
  vec2 px = gl_FragCoord.xy - centre, q = px / unit;
  float k = 1. + d, a = dot(q, q) + k * k;
  float t = (d * k + sqrt(max(0., d * d * k * k + a * (1. - d * d)))) / a;
  vec3 v = vec3(q * t, t * k - d);
  float c = cos(pitch), s = sin(pitch);
  v = vec3(v.x, v.y * c + v.z * s, -v.y * s + v.z * c);
  float lat = asin(clamp(v.y, -1., 1.)), u = (atan(v.x, v.z) + yaw) / (2. * PI) + .5;
  // the longitude jumps by one turn somewhere: take the derivative on the side without the jump
  float u2 = fract(u + .5);
  vec2 g = vec2(dFdx(u), dFdy(u)), g2 = vec2(dFdx(u2), dFdy(u2));
  if (dot(g2, g2) < dot(g, g)) g = g2;
  float w = .5 - lat / PI;
  vec3 col = textureGrad(tex, vec2(u, w), vec2(g.x, dFdx(w)), vec2(g.y, dFdy(w))).rgb;
  if (masked > .5) col = paint(col, u, w);
  vec3 bg = vec3(.051, .067, .09);
  float r = length(px), e = r / radius;
  col *= 1. - .34 * ball * smoothstep(.72, 1., e);
  float air = .17 * ball * exp(-max(0., e - 1.) * 15.);
  o = vec4(mix(bg + vec3(.55, .72, 1.) * air, col, smoothstep(radius + .8, radius - .8, r)), 1.);
}`;

  DECK.compile = function (gl, vs, fs, attribs = []) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    attribs.forEach((a, i) => gl.bindAttribLocation(p, i, a));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
    return { p, u };
  };
  /* Canvas pixels: sharp, but never more than the graphics chip of a laptop can fill 60 times a second */
  DECK.fit = function (canvas, most = 2.4e6) {
    const w = canvas.clientWidth, h = canvas.clientHeight, k = Math.min(devicePixelRatio || 1, 2, Math.sqrt(most / Math.max(1, w * h)));
    const W = Math.max(1, Math.round(w * k)), H = Math.max(1, Math.round(h * k));
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
    return W / Math.max(1, w);
  };

  DECK.Pano = class {
    static async create(canvas, uri) {
      const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
      if (!gl) return null;
      const img = new Image(); img.src = uri; await img.decode();
      return new DECK.Pano(canvas, gl, img);
    }
    constructor(canvas, gl, img) {
      this.canvas = canvas; this.gl = gl;
      const { p, u } = DECK.compile(gl, VS, FS, ["p"]);
      this.u = u; gl.useProgram(p); gl.uniform1i(u.tex, 0); gl.uniform1i(u.mask, 1);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      const most = gl.getParameter(gl.MAX_TEXTURE_SIZE);
      if (img.width > most) { const c = document.createElement("canvas"); c.width = most; c.height = most / 2; c.getContext("2d").drawImage(img, 0, 0, c.width, c.height); img = c; }
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const ext = gl.getExtension("EXT_texture_filter_anisotropic");
      if (ext) gl.texParameterf(gl.TEXTURE_2D, ext.TEXTURE_MAX_ANISOTROPY_EXT, 4);
    }
    /* img: grey PNG, value = 25 x class code. colors: list of [r, g, b] 0..1 by code */
    addMask(img, colors) {
      const { gl, u } = this;
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      const c = document.createElement("canvas"), most = Math.min(4096, gl.getParameter(gl.MAX_TEXTURE_SIZE));
      if (img.width > most) { c.width = most; c.height = most / 2; const x = c.getContext("2d"); x.imageSmoothingEnabled = false; x.drawImage(img, 0, 0, most, most / 2); img = c; }
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, img);
      for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
      gl.activeTexture(gl.TEXTURE0); gl.uniform1i(u.mask, 1); gl.uniform3fv(u["pal[0]"], new Float32Array(colors.flat()));
      this.hasMask = true;
    }
    /* Lengths in CSS pixels from the top left corner, angles in degrees */
    draw({ x, y, unit, d, yaw, pitch, radius = 1e6, ball = 0, waves = null }) {
      const { gl, u, canvas } = this, k = DECK.fit(canvas), rad = Math.PI / 180;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(u.centre, x * k, canvas.height - y * k);
      gl.uniform1f(u.unit, unit * k); gl.uniform1f(u.d, d); gl.uniform1f(u.yaw, yaw * rad); gl.uniform1f(u.pitch, pitch * rad);
      gl.uniform1f(u.radius, radius * k); gl.uniform1f(u.ball, ball);
      gl.uniform1f(u.masked, waves && this.hasMask ? 1 : 0); gl.uniform1f(u.wide, canvas.width);
      if (waves) gl.uniform1fv(u["prog[0]"], waves);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  };
})();
