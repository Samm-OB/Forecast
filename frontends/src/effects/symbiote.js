/**
 * "Symbiote" theme transition.
 *
 * A full-screen WebGL2 overlay draws a glossy liquid mass that bursts out of
 * the clicked button, reaches ahead with tapering tendrils and swallows the
 * page. The goo is painted in the NEW theme's paper colour, so once it covers
 * the screen we swap the theme underneath (invisible), then the symbiote
 * retracts back into the button and reveals the new theme.
 *
 * runSymbiote() resolves `false` (without calling onCovered) when WebGL2 is
 * unavailable or the user prefers reduced motion — callers then swap instantly.
 */

const VERT = `#version 300 es
in vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }`;

const FRAG = `#version 300 es
precision highp float;
uniform vec2  uRes;     // canvas size (device px)
uniform vec2  uOrigin;  // burst origin (device px, GL coords: y up)
uniform float uProg;    // 0 = nothing, 1 = full cover
uniform float uTime;    // seconds
uniform vec3  uBody;    // goo colour = new theme paper
uniform vec3  uEdge;    // vein / rim colour = new theme ink
out vec4 outColor;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x),
             mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) {
  float v = 0.0, a = 0.5;
  for (int i = 0; i < 4; i++) { v += a * noise(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; }
  return v;
}

// Signed field: > 0 inside the symbiote. Distances are normalised so that
// 1.0 = distance from the origin to the farthest screen corner.
float field(vec2 frag, float maxD) {
  vec2  v   = frag - uOrigin;
  float d   = length(v) / maxD;
  vec2  dir = v / (length(v) + 1e-4);
  float t   = uTime;

  float body = uProg * 1.22;

  // Tendrils: sharp ridges of angular noise that thin out with distance.
  float n1    = fbm(dir * 2.5 + vec2(t * 0.35, -t * 0.25));
  float ridge = 1.0 - abs(2.0 * noise(dir * 6.0 + n1 * 2.5 + t * 0.4) - 1.0);
  float taper = clamp((d - body) / 0.4, 0.0, 1.0);
  float tendril = pow(ridge, mix(5.0, 40.0, taper));
  float reach = 0.42 * tendril * smoothstep(0.0, 0.12, uProg) * (1.0 - smoothstep(0.8, 1.0, uProg));

  // Organic, slowly boiling outline.
  float warp = (fbm(v / maxD * 5.0 + vec2(t * 0.6, t * 0.4)) - 0.5) * 0.16 * smoothstep(0.0, 0.1, uProg);

  return body + reach + warp - d;
}

void main() {
  vec2 frag = gl_FragCoord.xy;
  float maxD = max(max(length(uOrigin), length(uOrigin - vec2(uRes.x, 0.0))),
                   max(length(uOrigin - vec2(0.0, uRes.y)), length(uOrigin - uRes)));
  float f  = field(frag, maxD);
  float px = 1.5 / maxD;
  float alpha = smoothstep(-px, px, f);
  if (alpha <= 0.0) { outColor = vec4(0.0); return; }

  // Height: a rounded bulge at the rim, flat further in, plus a surface ripple
  // near the rim only (so full cover is a perfectly flat, exact colour).
  float rim    = 1.0 - smoothstep(0.0, 0.09, f);
  float h      = smoothstep(0.0, 0.07, f);
  h += (fbm(frag / 140.0 + uTime * 0.5) - 0.5) * 0.35 * rim;

  vec3 n = normalize(vec3(-dFdx(h) * 70.0, -dFdy(h) * 70.0, 1.0));
  vec3 L = normalize(vec3(-0.45, 0.6, 0.66));
  float diffuse = 1.0 + 0.35 * (dot(n, L) - L.z);              // = 1 when flat
  float spec    = pow(max(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0), 36.0);

  // Veins in the ink colour, living only near the advancing edge.
  float vein = pow(1.0 - abs(2.0 * noise(frag / 70.0 + vec2(uTime * 0.3)) - 1.0), 14.0);
  vein *= 0.55 * rim;

  vec3 col = uBody * diffuse;
  col = mix(col, uEdge, vein + rim * 0.18);
  col += vec3(1.0) * spec * 0.55 * smoothstep(0.0, 0.02, f);

  outColor = vec4(col * alpha, alpha);   // premultiplied
}`;

let running = false;

const easeInOut = t => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const nextFrame = () => new Promise(r => requestAnimationFrame(r));

function compile(gl, type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}

/** "11,30,37" -> [r, g, b] in 0..1 */
const toVec3 = rgb => rgb.split(',').map(x => Number(x) / 255);

export function symbioteSupported() {
  if (typeof window === 'undefined') return false;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return false;
  try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; }
}

/**
 * @param {{x:number, y:number, body:string, edge:string, coverMs?:number, retractMs?:number}} opts
 *        x/y: CSS px origin; body/edge: "r,g,b" colours of the NEW theme.
 * @param {() => void} onCovered  called once the screen is fully covered.
 * @returns {Promise<boolean>} true if the animation ran.
 */
export async function runSymbiote({ x, y, body, edge, coverMs = 1050, retractMs = 950 }, onCovered) {
  if (running || !symbioteSupported()) return false;
  running = true;

  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  Object.assign(canvas.style, {
    position: 'fixed', inset: '0', width: '100vw', height: '100vh',
    zIndex: '9999', pointerEvents: 'auto', cursor: 'progress',
  });
  const W = Math.round(window.innerWidth * dpr);
  const H = Math.round(window.innerHeight * dpr);
  canvas.width = W; canvas.height = H;
  document.body.appendChild(canvas);

  const gl = canvas.getContext('webgl2', { premultipliedAlpha: true, alpha: true, antialias: false });
  let covered = false;
  try {
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VERT));
    gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);

    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'aPos');
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

    const u = name => gl.getUniformLocation(prog, name);
    gl.viewport(0, 0, W, H);
    gl.uniform2f(u('uRes'), W, H);
    gl.uniform2f(u('uOrigin'), x * dpr, H - y * dpr);
    gl.uniform3fv(u('uBody'), toVec3(body));
    gl.uniform3fv(u('uEdge'), toVec3(edge));
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    const t0 = performance.now();
    const draw = (p, now) => {
      gl.uniform1f(u('uProg'), p);
      gl.uniform1f(u('uTime'), (now - t0) / 1000);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    const animate = async (from, to, ms) => {
      const start = performance.now();
      for (;;) {
        const now = await nextFrame();
        const k = Math.min(1, (now - start) / ms);
        draw(from + (to - from) * easeInOut(k), now);
        if (k >= 1) return;
      }
    };

    await animate(0, 1, coverMs);           // burst out and swallow the page
    covered = true;
    onCovered();                            // swap theme under full cover
    await nextFrame(); await nextFrame();   // let React/CSS settle
    await animate(1, 0, retractMs);         // retract back into the button
  } catch (err) {
    console.warn('Symbiote transition failed, switching instantly', err);
    if (!covered) onCovered();
  } finally {
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    canvas.remove();
    running = false;
  }
  return true;
}
