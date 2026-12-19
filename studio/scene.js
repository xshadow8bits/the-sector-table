// 3D glass posts. window.SPEC (from glass3d.py) -> one 1080 x 1350 frame. World: 100 px = 1 unit, z = 0 is the page.
import * as T from 'three'; import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'; import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
await document.fonts.load('700 40px IT'); await document.fonts.ready;
const Q = window.SPEC, U = document.getElementById('u'), clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const R = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); R.setPixelRatio(window.devicePixelRatio); R.setSize(1080, 1350); R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1.1; document.body.prepend(R.domElement);
const S = new T.Scene(); S.environment = new T.PMREMGenerator(R).fromScene(new RoomEnvironment(), .04).texture; S.environmentIntensity = .35;
const cam = new T.PerspectiveCamera(20, .8, .1, 200); cam.position.z = 13.5 / (2 * Math.tan(Math.PI / 18));
const key = new T.DirectionalLight(0xffffff, 1.2); key.position.set(-6, 10, 8); S.add(key);
const P = (x, y) => [(x - 540) / 100, (675 - y) / 100], C = c => new T.Color(c);
// ---------- colours: size of the move sets the depth of the colour
const UP = [C('#1f6bff'), C('#00b6d6'), C('#00e08a')], DN = [C('#ff8a4c'), C('#ff4d5e'), C('#ff1f6b')];
const ramp = (a, k) => k < .5 ? a[0].clone().lerp(a[1], k * 2) : a[1].clone().lerp(a[2], k * 2 - 1);
const col = (v, m) => ramp(v >= 0 ? UP : DN, Math.pow(clamp(Math.abs(v) / (m || 1)), .6));
const css = { up: '#5df2bd', dn: '#ff7d93', ink: '#fff', soft: '#c3cfe8', mute: '#8d9bb8' }, sg = v => v >= 0 ? css.up : css.dn;
// ---------- backdrop: cool light on a good day, warm light on a bad one
{ const cv = document.createElement('canvas'); cv.width = 1080; cv.height = 1350; const g = cv.getContext('2d'); g.fillStyle = '#06080e'; g.fillRect(0, 0, 1080, 1350);
  const L = Q.mood === 'down' ? [['rgba(255,45,95,.40)', 110, 260, 640], ['rgba(255,120,50,.22)', 1010, 560, 560], ['rgba(70,60,255,.40)', 540, 1270, 620]] : [['rgba(30,110,255,.55)', 110, 280, 640], ['rgba(0,220,180,.34)', 985, 520, 560], ['rgba(110,60,255,.42)', 520, 1260, 620]];
  for (const [c, x, y, r] of L) { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, c); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, 1080, 1350); }
  const tx = new T.CanvasTexture(cv); tx.colorSpace = T.SRGBColorSpace; const m = new T.Mesh(new T.PlaneGeometry(10.8 * 1.0785, 13.5 * 1.0785), new T.MeshBasicMaterial({ map: tx, toneMapped: false })); m.position.z = -3; S.add(m); }
// ---------- materials and parts
const glass = (o = {}) => new T.MeshPhysicalMaterial({ color: '#dfe9ff', transmission: 1, thickness: .5, roughness: .12, ior: 1.35, clearcoat: 1, clearcoatRoughness: .03, attenuationColor: C('#9fb8ff'), attenuationDistance: 2.2, envMapIntensity: 2.4, ...o });
const G = glass(), thin = new T.MeshPhysicalMaterial({ color: '#b9c8ee', transparent: true, opacity: .16, roughness: .15, clearcoat: 1, clearcoatRoughness: .05, envMapIntensity: 2.2, depthWrite: false });
const lit = (c, e = .62) => new T.MeshPhysicalMaterial({ color: c, emissive: c, emissiveIntensity: e, roughness: .3, clearcoat: 1, clearcoatRoughness: .12 });
const add = (g, m, x, y, z = 0, rz = 0) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); o.rotation.z = rz; S.add(o); return o; };
const cap = (r, len) => new T.CapsuleGeometry(r, Math.max(.001, len - 2 * r), 20, 48);
// a tube from x to x+w (px), filled between fractions a and b
function tube(x, y, w, h, a, b, c, { vertical = false, light = false } = {}) {
  const rz = vertical ? 0 : Math.PI / 2, r = h / 200, at = (p, q) => vertical ? P(y, p - q) : P(p + q, y), L = w / 100;
  add(cap(r, L), light ? thin : G, ...at(x, w / 2), 0, rz); if (b < a) [a, b] = [b, a]; const fl = Math.max(.012, (b - a) * L);
  const rr = Math.min(r * (light ? .86 : .56), fl / 2), slim = !light && rr < r * .56 - 1e-6; add(slim /* a short fill keeps the full height */ ? new RoundedBoxGeometry(vertical ? r * 1.1 : fl, vertical ? fl : r * 1.1, r * 1.1, 4, Math.min(.03, fl / 2.2)) : cap(rr, fl), lit(c, light ? .5 : .62), ...at(x, (a + b) / 2 * w), 0, slim ? 0 : rz);
  if (!light) { const l = new T.PointLight(c, 1.5 * (b - a), 4); l.position.set(...at(x, (a + b) / 2 * w), -.9); S.add(l); }
}
const panel = (x, y, w, h, r = 26, o = {}) => add(new RoundedBoxGeometry(w / 100, h / 100, .24, 8, Math.min(r / 100, .119)), o.hot ? thinHot : thin, ...P(x + w / 2, y + h / 2), -.3);
const thinHot = thin.clone(); thinHot.opacity = .34; thinHot.color = C('#8fb2ff');
const line = (pts, c, r = .035) => { const cu = new T.CatmullRomCurve3(pts.map(([x, y]) => new T.Vector3(...P(x, y), 0)), false, 'centripetal'); add(new T.TubeGeometry(cu, pts.length * 8, r, 12), lit(c, .8), 0, 0); const e = pts[pts.length - 1]; add(new T.SphereGeometry(r * 2.6, 32, 32), lit(c, .9), ...P(...e)); };
// ---------- text
const tx = (s, x, y, o = {}) => { const e = document.createElement('div'); e.className = 't' + (o.num ? ' num' : ''); e.innerHTML = s; const z = o.size || 30; Object.assign(e.style, { top: y + 'px', fontSize: z + 'px', fontWeight: o.w || 600, color: o.c || css.ink, letterSpacing: (o.ls ?? -.01) + 'em' }); if (o.a === 'r') e.style.right = 1080 - x + 'px'; else if (o.a === 'c') { e.style.left = x - 500 + 'px'; e.style.width = '1000px'; e.style.textAlign = 'center'; } else e.style.left = x + 'px'; if (o.wrap) { e.style.whiteSpace = 'normal'; e.style.width = o.wrap + 'px'; e.style.lineHeight = o.lh || 1; } if (o.max) { U.append(e); let k = z; while (e.scrollWidth > o.max + 1 && k > 14) e.style.fontSize = --k + 'px'; } if (o.box) { U.append(e); let k = z; while (e.scrollHeight > o.box && k > 30) { k -= 2; e.style.fontSize = k + 'px'; } } U.append(e); return e; };
tx(`<svg width="44" height="44" viewBox="0 0 40 40" style="vertical-align:middle;margin-right:14px"><rect width="40" height="40" rx="9" fill="#fff"/><rect x="8" y="9" width="24" height="5" rx="1.5" fill="#E0301E"/><rect x="8" y="18" width="17" height="5" rx="1.5" fill="#0E2240"/><rect x="8" y="27" width="11" height="5" rx="1.5" fill="#0E2240"/></svg>The Sector Table`, 64, 52, { size: 27, w: 700 });
tx(Q.date, 1016, 63, { size: 25, c: css.soft, a: 'r', w: 500 });
const hw = Q.hero ? 630 : 952, h1 = tx(Q.title, 64, 134, { size: 82, w: 650, ls: -.036, wrap: hw, box: 172, lh: 1 }); h1.style.textWrap = 'balance'; h1.style.top = 134 + Math.max(0, 172 - h1.offsetHeight) / 2 + 'px';
if (Q.hero) { tx(Q.hero.value, 1018, 142, { size: 96, w: 700, ls: -.045, a: 'r', c: sg(Q.hero.sign ?? 1), max: 310 }); tx(Q.hero.label, 1016, 250, { size: 26, w: 500, c: css.soft, a: 'r' }); }
tx(Q.deck, 64, 326, { size: 29, w: 500, c: css.soft, max: 952 });
(Q.foot || []).forEach((s, i, a) => tx(s, 64, 1290 - (a.length - 1 - i) * 29, { size: 21.5, w: 500, c: css.mute, max: 740 })); tx('@thesectortable', 1016, 1289, { size: 23, w: 700, a: 'r', c: css.soft });
// ---------- the twelve posts
const K = {
  // one tube per row. Mixed signs: zero sits in the middle.
  rows() {
    const r = Q.rows, n = r.length, y0 = 400, st = Math.min(116, 850 / n), h = Math.min(60, st * .76), X0 = Q.rank ? 372 : Q.x0 || 330, W = 1016 - (Q.vw || 138) - X0, m = Q.max || Math.max(...r.map(q => Math.abs(q.v))), mix = r.some(q => q.v < 0) && r.some(q => q.v > 0) && !Q.level;
    r.forEach((q, i) => { const y = y0 + i * st + st / 2, s = Math.min(31, st * .42), k = Math.abs(q.v) / m, c = Q.level ? ramp(UP, Math.pow(clamp((k - .5) * 2), 1)) : col(q.v, m);
      tube(X0, y, W, h, mix ? .5 : 0, mix ? .5 + q.v / m / 2 : k, c);
      const nx = Q.rank ? 152 : 64; if (Q.rank) { tx(i + 1, 64, y - s / 2, { size: s, w: 700, c: css.soft, num: 1 }); if (q.move) tx((q.move > 0 ? '▲' : '▼') + Math.abs(q.move), 102, y - 10, { size: 20, w: 700, c: sg(q.move) }); }
      tx(q.n, nx, y - (q.note ? s * .95 : s * .52), { size: s, w: q.hot ? 750 : 600, max: X0 - nx - 18 }); if (q.note) tx(q.note, nx, y + s * .25, { size: 21, w: 500, c: css.mute, max: X0 - nx - 18 });
      tx(q.t, 1016, y - (s + 1) * .52, { size: s + 1, w: 700, a: 'r', num: 1, c: Q.level ? css.ink : q.v < 0 ? css.dn : css.ink }); });
    if (Q.mark) { const x = X0 + Q.mark.v / m * W; add(new T.BoxGeometry(.025, (n * st - 8) / 100, .02), new T.MeshBasicMaterial({ color: '#fff', transparent: true, opacity: .75 }), ...P(x, y0 + n * st / 2), .42); tx(Q.mark.t, x, y0 - 22, { size: 22, w: 600, a: 'c', c: css.soft }); }
  },
  top() {
    const r = Q.rows, y0 = 414, st = 33.2, X0 = 520, W = 250, m = Math.max(...r.map(q => Math.abs(q.v))); panel(44, 366, 992, 896);
    [['Since Jan 1', 896], ['Today', 1008]].forEach(([s, x]) => tx(s, x, 385, { size: 19, w: 600, a: 'r', c: css.mute }));
    r.forEach((q, i) => { const y = y0 + i * st + st / 2; tube(X0, y, W, 15, 0, Math.max(.02, Math.abs(q.v) / m), col(q.v, m * .5), { light: true });
      tx(q.rank, 98, y - 12, { size: 24, w: 700, a: 'r', num: 1, c: i < 3 ? css.up : css.soft }); tx(q.move === null ? 'NEW' : q.move ? (q.move > 0 ? '▲' : '▼') + Math.abs(q.move) : '–', 135, y - (q.move === null ? 8 : 9), { size: q.move === null ? 16 : 18, w: 700, a: 'c', c: q.move === null ? '#7fb0ff' : q.move ? sg(q.move) : css.mute });
      tx(q.n, 172, y - 13, { size: 25, w: q.hot ? 750 : 600, max: 332 }); tx(q.t, 896, y - 12.5, { size: 25, w: 700, a: 'r', num: 1, c: q.v < 0 ? css.dn : css.ink }); tx(q.d, 1008, y - 10.5, { size: 21, w: 600, a: 'r', num: 1, c: sg(q.dv) }); });
  },
  squares() {
    const g = new RoundedBoxGeometry(.262, .262, .262, 5, .065), ms = {}, mt = c => ms[c] ??= lit(C(c), .42), n = Q.months.length, st = Math.min(66, 800 / n); panel(44, 376, 992, n * st + 34);
    Q.months.forEach((q, i) => { const y = 394 + i * st + st / 2; tx(q.n, 70, y - 13, { size: 26, w: 600, c: css.soft }); q.r.forEach((v, k) => { const o = add(g, mt(v >= .01 ? '#00e08a' : v >= 0 ? '#0a6f8f' : v > -.01 ? '#8a2f55' : '#ff2d5f'), ...P(156 + k * 31.6, y), 0); o.rotation.set(-.16, .2, 0); }); tx(q.t, 1012, y - 14, { size: 28, w: 700, a: 'r', num: 1, c: sg(q.v) }); });
    [['#00e08a', 'Up 1% or more'], ['#0a6f8f', 'Up'], ['#8a2f55', 'Down'], ['#ff2d5f', 'Down 1% or more']].forEach(([c, s], i) => { const x = [78, 318, 440, 590][i]; add(g, mt(c), ...P(x, 1233), 0).rotation.set(-.16, .2, 0); tx(s, x + 26, 1221, { size: 23, w: 500, c: css.soft }); });
  },
  podium() {
    const m = Math.max(...Q.up.map(q => Math.abs(q.v)), ...Q.down.map(q => Math.abs(q.v))), H = 360, B = 860;
    [1, 0, 2].forEach((k, j) => { const q = Q.up[k], x = 222 + j * 318, f = Math.max(.05, Math.abs(q.v) / m); tube(B, x, H, 128, 0, f, col(q.v, m), { vertical: true }); tx(q.t, x, B - H - 74 + (k ? 10 : 0), { size: k ? 48 : 60, w: 700, a: 'c', ls: -.03, c: sg(q.v) }); tx(`${k + 1}. ${q.n}`, x, B + 22, { size: 30, w: 700, a: 'c', max: 1000 }); });
    tx(Q.small, 64, 956, { size: 25, w: 600, c: css.mute });
    Q.down.forEach((q, i) => { const y = 1026 + i * 76; tube(372, y, 530, 52, 0, Math.abs(q.v) / m, col(q.v, m)); tx(q.n, 64, y - 15, { size: 30, max: 296 }); tx(q.t, 1016, y - 16, { size: 31, w: 700, a: 'r', num: 1, c: sg(q.v) }); });
  },
  board() {
    Q.tiles.forEach((q, i) => { const x = 56 + (i % 2) * 492, y = 386 + Math.floor(i / 2) * 294, w = 476, h = 278; panel(x, y, w, h, 26, { hot: q.hot }); tx(q.n, x + 30, y + 28, { size: 28, w: 600, c: css.soft }); tx(q.value, x + 30, y + 70, { size: 58, w: 700, ls: -.03 }); tx(q.change, x + w - 28, y + 29, { size: 28, w: 700, a: 'r', c: sg(q.v) });
      const lo = Math.min(...q.spark), hi = Math.max(...q.spark), n = q.spark.length; line(q.spark.map((p, k) => [x + 34 + k / (n - 1) * (w - 74), y + h - 34 - (p - lo) / (hi - lo || 1) * 78]), col(q.v, Math.abs(q.v) || 1)); });
  },
  gauge() {
    const cx = 540, cy = 900, r = 3.75, t = .42, lo = 10, hi = 45, f = clamp((Q.v - lo) / (hi - lo)), [x, y] = P(cx, cy), arc = (a, b, c, rr, m) => { const o = add(new T.TorusGeometry(r, rr, 32, 160, Math.PI * (b - a)), m, x, y); o.rotation.z = Math.PI * (1 - b); };
    arc(0, 1, 0, t, G); for (const s of [0, 1]) add(new T.SphereGeometry(t, 48, 24), G, x + r * (s ? 1 : -1), y); const c = C(Q.color); arc(0, Math.max(.01, f), 0, t * .58, lit(c, .66)); const l = new T.PointLight(c, 9, 12); l.position.set(x, y + 2.4, -1.2); S.add(l);
    const at = (v, rr) => { const a = Math.PI * (1 - clamp((v - lo) / (hi - lo))); return [cx + Math.cos(a) * rr, cy - Math.sin(a) * rr]; };
    for (const v of [15, 20, 30]) { const [a, b] = at(v, 458); tx(v, a, b - 13, { size: 27, w: 600, a: 'c', c: css.soft }); }
    tx(Q.v.toFixed(1), cx, cy - 190, { size: 188, w: 700, a: 'c', ls: -.05 }); tx(Q.zone, cx, cy - 4, { size: 46, w: 700, a: 'c', c: Q.color }); tx('Calm', 165, cy + 62, { size: 27, a: 'c', c: css.mute }); tx('Scared', 915, cy + 62, { size: 27, a: 'c', c: css.mute });
    Q.facts.forEach((q, i) => { const px = 56 + i * 328; panel(px, 1030, 312, 170); tx(q.value, px + 156, 1058, { size: 56, w: 700, a: 'c', ls: -.03 }); tx(q.n, px + 156, 1134, { size: 25, w: 500, a: 'c', c: css.soft }); });
  },
  bars() {
    const b = Q.bars, n = b.length, m = Math.max(...b.map(q => Math.abs(q.v))), y0 = Q.big ? 655 : 400, y1 = Q.facts ? 1040 : 1170, hasD = b.some(q => q.v < 0), hasU = b.some(q => q.v > 0), up = Math.max(0, ...b.map(q => q.v)), dn = Math.max(0, ...b.map(q => -q.v)), k = (y1 - y0 - 40) / (up + dn), Z = y0 + 20 + up * k, st = 940 / n, w = Math.min(34, st * .74);
    if (Q.big) { tx(Q.big.value, 60, 396, { size: 250, w: 700, ls: -.05, c: sg(Q.big.sign) }); const off = 60 + 40 + String(Q.big.value).length * 138; tx(Q.big.a, off, 478, { size: 60, w: 700, ls: -.03 }); tx(Q.big.b, off, 548, { size: 32, w: 500, c: css.soft }); }
    add(cap(.02, 9.52), new T.MeshBasicMaterial({ color: '#9fb0d8', transparent: true, opacity: .7 }), ...P(540, Z), -.2, Math.PI / 2);
    b.forEach((q, i) => { const L = Math.max(5, Math.abs(q.v) * k), x = 70 + (i + .5) * st, hot = q.hot, c = hot ? C('#ffffff').lerp(col(q.v, m), .45) : col(q.v, m); add(new RoundedBoxGeometry(w / 100, L / 100, w / 100, 6, Math.min(w / 230, L / 230)), lit(c, hot ? .9 : .5), ...P(x, Z - Math.sign(q.v || 1) * (L / 2 + 3)), 0); if (q.l) tx(q.l, x, y1 + 8, { size: 23, w: 500, a: 'c', c: css.soft }); if (hot && q.t) tx(q.t, Math.min(x, 966), q.v >= 0 ? Z - L - 40 : Z + L + 12, { size: 27, w: 700, a: 'c', c: sg(q.v) }); });
    (Q.facts || []).forEach((q, i, a) => { const pw = (968 - 16 * (a.length - 1)) / a.length, px = 56 + i * (pw + 16); panel(px, 1088, pw, 150); tx(q.value, px + 28, 1112, { size: 52, w: 700, ls: -.03, c: q.sign ? sg(q.sign) : css.ink }); tx(q.n, px + 28, 1182, { size: 24, w: 500, c: css.soft, max: pw - 48 }); });
  },
};
K[Q.kind](); R.render(S, cam); window.DONE = true;
