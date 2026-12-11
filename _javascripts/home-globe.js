/* Air routes and trade flows on the homepage globe. The data are credited on the About page. */

const RAD = Math.PI / 180;
const TAU = 2 * Math.PI;

// ---------------------------------------------------------------- the design system
const INK = {
  ocean: '#1d3463',
  land: '145,190,215',
  grid: '145,190,215',
  route: '159,184,229',
  passage: '168,197,250',
  active: '237,247,252',
};
const rgba = (c, a) => `rgba(${c},${a})`;
const LAND_BANDS = [0.09, 0.20, 0.42, 0.61];
const LAND_SIZE = [0.51, 0.69, 0.88, 1];
const LAND_Z = [0.16, 0.37, 0.65];
const WEB_WIDTH = [0.55, 0.7, 0.9], WEB_ALPHA = [0.095, 0.18, 0.29];
const FLOWN_WIDTH = [0.75, 0.95, 1.15], FLOWN_ALPHA = [0.28, 0.38, 0.5];
const NODE_R = [0.85, 1.35, 2.05], NODE_ALPHA = [0.44, 0.72, 0.90];
const SPIN = 0.35 * RAD;
const T_VIEW = 40, T_TURN = 4, T_CLICK = 1.2, T_KEY = 0.6;
const LEAD = SPIN * T_VIEW / 2;
const LAT_LIMIT = 75 * RAD;

const VIEWS = {
  air: { caption: 'Air routes, 2014', focus: [44, -35], bowed: false, speed: 1.7, dwell: 1.4,
    relays: 6, tail: 6, trailWidth: 1.4, prefer: [8, 72], pow: 0.25 },
  trade: { caption: 'Trade, 2024', focus: [33, 108], bowed: true, speed: 2.0, dwell: 0.8,
    relays: 8, tail: 11, trailWidth: 2.1, prefer: [3, 70], pow: 0.45 },
  energy: { caption: 'Energy trade, 2024', focus: [38, 52], bowed: true, speed: 1.7, dwell: 1.0,
    relays: 6, tail: 5, trailWidth: 2.6, prefer: [3, 70], pow: 0.45 },
};
const ORDER = ['air', 'trade', 'energy'];

// Plan view with swept wings and a tailplane. The nose points along the projected route.
const AIRCRAFT = new Path2D(
  'M 7 0 Q 6.6 -.7 5.1 -.8 L 1.65 -.83 -2.1 -5.75 -3.35 -5.8 -1.45 -.85 ' +
  '-4.35 -.6 -5.9 -2.25 -6.7 -2.25 -5.9 0 -6.7 2.25 -5.9 2.25 -4.35 .6 ' +
  '-1.45 .85 -3.35 5.8 -2.1 5.75 1.65 .83 5.1 .8 Q 6.6 .7 7 0 Z'
);

// ---------------------------------------------------------------- geometry on the unit sphere
function unit(lat, lon, out, k) {
  const a = lat * RAD, b = lon * RAD, c = Math.cos(a);
  out[k] = c * Math.cos(b); out[k + 1] = c * Math.sin(b); out[k + 2] = Math.sin(a);
}
const smooth = u => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));

/* A view's network: nodes, geometries (one polyline each) and directed edges over them. */
function buildNetwork(key, d) {
  const cfg = VIEWS[key];
  const nn = d.nodes.length / 3;
  const N = new Float32Array(nn * 3), NW = new Float64Array(nn);
  for (let i = 0; i < nn; i++) { unit(d.nodes[3 * i] / 100, d.nodes[3 * i + 1] / 100, N, 3 * i); NW[i] = d.nodes[3 * i + 2]; }
  const pts = [], cum = [], geo = [], edges = [];
  function addGeometry(a, b, w) {
    const ax = N[3 * a], ay = N[3 * a + 1], az = N[3 * a + 2], bx = N[3 * b], by = N[3 * b + 1], bz = N[3 * b + 2];
    const th = Math.acos(Math.max(-1, Math.min(1, ax * bx + ay * by + az * bz)));
    const n = Math.max(cfg.bowed ? 12 : 4, Math.ceil(th / (1.5 * RAD)) + 1);
    // the bow: toward the left of the direction a to b, that is along a x b
    let nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx;
    const nl = Math.hypot(nx, ny, nz) || 1; nx /= nl; ny /= nl; nz /= nl;
    const bend = cfg.bowed ? Math.min(0.12, 0.2 * th) : 0;
    const off = pts.length / 3;
    let length = 0, px = 0, py = 0, pz = 0;
    for (let i = 0; i < n; i++) {
      const s = i / (n - 1);
      const sa = th > 1e-6 ? Math.sin((1 - s) * th) / Math.sin(th) : 1 - s, sb = th > 1e-6 ? Math.sin(s * th) / Math.sin(th) : s;
      const lift = bend * Math.sin(Math.PI * s);
      let x = sa * ax + sb * bx + lift * nx, y = sa * ay + sb * by + lift * ny, z = sa * az + sb * bz + lift * nz;
      const l = Math.hypot(x, y, z); x /= l; y /= l; z /= l;
      if (i) length += Math.hypot(x - px, y - py, z - pz);
      pts.push(x, y, z); cum.push(length);
      px = x; py = y; pz = z;
    }
    geo.push({ a, b, w, off, n, len: length, cls: 0, idx: geo.length });
    return geo.length - 1;
  }
  const L = d.legs;
  if (cfg.bowed) {
    for (let k = 0; k < L.length; k += 4) {
      const [a, b, ab, ba] = [L[k], L[k + 1], L[k + 2], L[k + 3]];
      if (ab > 0) edges.push({ g: addGeometry(a, b, ab), from: a, to: b, rev: false, back: -1 });
      if (ba > 0) edges.push({ g: addGeometry(b, a, ba), from: b, to: a, rev: false, back: -1 });
    }
  } else {
    for (let k = 0; k < L.length; k += 3) {
      const g = addGeometry(L[k], L[k + 1], L[k + 2]);
      edges.push({ g, from: L[k], to: L[k + 1], rev: false, back: edges.length + 1 });
      edges.push({ g, from: L[k + 1], to: L[k], rev: true, back: edges.length - 1 });
    }
  }
  // weight classes: the heaviest tenth, the next three tenths, the rest
  const ws = geo.map(g => g.w).sort((p, q) => p - q);
  const q6 = ws[Math.floor(ws.length * 0.6)], q9 = ws[Math.floor(ws.length * 0.9)];
  geo.forEach(g => { g.cls = g.w >= q9 ? 2 : g.w >= q6 ? 1 : 0; });
  const nws = Array.from(NW).sort((p, q) => p - q);
  const n75 = nws[Math.floor(nn * 0.75)], n95 = nws[Math.floor(nn * 0.95)];
  const NC = Uint8Array.from(NW, w => (w >= n95 ? 2 : w >= n75 ? 1 : 0));
  const out = Array.from({ length: nn }, () => []);
  edges.forEach((e, i) => out[e.from].push(i));
  const wmax = Math.max(...edges.map(e => geo[e.g].w));
  const P = new Float32Array(pts), C = new Float32Array(cum);
  return {
    key, cfg, N, NC, out, geo, edges, wmax, P, C,
    flown: new Uint8Array(geo.length), walkers: [],
  };
}

// Meridians and parallels every 30 degrees, sampled once in geographic coordinates.
function graticule() {
  const lines = [];
  function line(first, last, coordinates) {
    const points = new Float32Array(3 * ((last - first) / 3 + 1));
    for (let t = first, at = 0; t <= last; t += 3, at += 3) {
      const [lat, lon] = coordinates(t);
      unit(lat, lon, points, at);
    }
    lines.push(points);
  }
  for (let lon = -180; lon < 180; lon += 30) line(-90, 90, lat => [lat, lon]);
  for (let lat = -60; lat <= 60; lat += 30) line(-180, 180, lon => [lat, lon]);
  return lines;
}

/* Land dots at a pitch (degrees): rows of constant latitude, spaced evenly along each row, from the
   run-length rows of the land raster. Returns unit vectors. */
function landDots(land, pitch) {
  const out = [];
  const step = land.step;
  for (let lat = -84 + pitch / 2; lat < 84; lat += pitch) {
    const row = land.rows[Math.min(land.h - 1, Math.floor((90 - lat) / step))];
    if (!row.length) continue;
    const n = Math.max(1, Math.round(360 * Math.cos(lat * RAD) / pitch));
    const shift = (Math.round((lat + 84) / pitch) % 2) * 0.5;      // alternate rows offset by half a pitch
    let r = 0, edge = row[0], land1 = false;                          // walk the runs as the longitude grows
    for (let i = 0; i < n; i++) {
      const lon = -180 + (i + shift) * 360 / n;
      const col = Math.floor((lon + 180) / step);
      while (col >= edge && r < row.length) { r++; land1 = !land1; edge += r < row.length ? row[r] : Infinity; }
      if (land1) { const a = lat * RAD, b = lon * RAD; out.push(Math.cos(a) * Math.cos(b), Math.cos(a) * Math.sin(b), Math.sin(a)); }
    }
  }
  return new Float32Array(out);
}

// ---------------------------------------------------------------- the globe
export async function mountGlobe(section) {
  const canvas = section.querySelector('canvas.home-globe');
  const ctx = canvas && canvas.getContext('2d');
  if (!ctx) return null;
  const data = await (await fetch(canvas.dataset.src)).json();
  const grid = graticule();
  const nets = Object.fromEntries(ORDER.map(k => [k, buildNetwork(k, data[k])]));
  // Each network is drawn in full before the next one is projected, including during a cross-fade.
  const samples = Math.max(...ORDER.map(k => nets[k].P.length / 3));
  const SX = new Float32Array(samples), SY = new Float32Array(samples), SZ = new Float32Array(samples);
  const list = section.querySelector('.home-feature-list');
  const caption = section.querySelector('.home-media__caption');
  const details = section.querySelector('.home-map-details');
  const summary = details.querySelector('summary');
  const viewButtons = [...section.querySelectorAll('[data-globe-view]')];
  const pauseButton = section.querySelector('.home-media__pause');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');

  const rnd = (() => { let s = 7; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); })();

  // ---------- layout
  let W = 0, H = 0, DPR = 1, R = 1, CX = 0, CY = 0, FY = 0, FE = 0, BASE = 0, OX = 0, OY = 0, pitch = 0, dots = new Float32Array(0), dotR = 0.75;
  let DX = new Float32Array(0), DB = new Uint8Array(0);
  const hide = { x0: 0, y0: 0, x1: 0, y1: 0 }, open = { x0: 0, y0: 0, x1: 0, y1: 0 };
  let budget = 4.2e6;                                  // device pixels of the canvas, at most
  let ratio = 1;                                       // the screen's pixel ratio when the canvas was sized
  function layout() {
    const box = section.getBoundingClientRect();
    if (!box.width || !box.height) return false;
    W = box.width; H = box.height;
    const lb = list.getBoundingClientRect(), cb = caption.getBoundingClientRect();
    Object.assign(hide, { x0: lb.left - box.left, y0: lb.top - box.top, x1: lb.right - box.left, y1: lb.bottom - box.top });
    // On wide screens the feature list and the globe share a baseline above the controls.
    BASE = cb.top - box.top - 16;
    if (W > 900) {
      OX = Math.round(hide.x1 + Math.min(32, Math.max(16, 0.022223 * W)));
      const top = hide.y0 + Math.min(20, 0.016 * W);
      R = Math.min((BASE - top) / 1.13, 0.61 * (W - OX));
      CX = OX + Math.max(R + 4, 0.60 * (W - OX));
      CY = BASE - 0.13 * R;
      Object.assign(open, { x0: OX + 8, y0: 24, x1: W - 24, y1: BASE - 12 });
    } else {
      OX = 0;
      R = Math.min(0.60 * W, (BASE - hide.y1 - 24) * 0.94);
      CX = W * 0.53;
      CY = hide.y1 + 24 + R;
      Object.assign(open, { x0: 16, y0: hide.y1 + 32, x1: W - 16, y1: BASE - 12 });
    }
    FY = (CY - R + Math.min(BASE, CY + R)) / 2;                      // the focus: middle of the visible ball
    // The canvas covers only the band where the ball can be seen: from the top of the section on a wide
    // window, from the foot of the links on a narrow one, down to the base line.
    OY = W > 900 ? 0 : Math.max(0, Math.floor(hide.y1));
    const cw = Math.max(1, Math.ceil(W - OX)), ch = Math.max(1, Math.ceil(BASE - OY));
    ratio = window.devicePixelRatio || 1;
    DPR = Math.min(2, ratio);
    if (cw * ch * DPR * DPR > budget) DPR = Math.max(1, Math.sqrt(budget / (cw * ch)));
    const bw = Math.round(cw * DPR), bh = Math.round(ch * DPR);
    Object.assign(canvas.style, { left: OX + 'px', top: OY + 'px', width: cw + 'px', height: ch + 'px' });
    if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh; }
    FE = Math.asin(Math.max(-1, Math.min(1, (CY - FY) / R)));
    dotR = W > 650 ? 1.05 : 0.9;
    const want = Math.max(0.5, (W > 650 ? 6.6 : 5.5) / R / RAD);
    if (!pitch || Math.abs(want - pitch) / pitch > 0.1) {
      pitch = want; dots = landDots(data.land, pitch);
      DX = new Float32Array(dots.length / 3 * 2); DB = new Uint8Array(dots.length / 3);
    }
    return true;
  }

  // ---------- the view: longitude and latitude of the point at the disc's centre
  let lon0 = 0, lat0 = 0;
  const M = new Float64Array(9);
  function rotate() {
    const cl = Math.cos(lat0), sl = Math.sin(lat0), co = Math.cos(lon0), so = Math.sin(lon0);
    M[0] = -so; M[1] = co; M[2] = 0;                 // screen x: east
    M[3] = -sl * co; M[4] = -sl * so; M[5] = cl;     // screen y: north
    M[6] = cl * co; M[7] = cl * so; M[8] = sl;       // depth: toward the viewer
  }
  function orientationOf(key) {
    const [lat, lon] = VIEWS[key].focus;
    return [lon * RAD + LEAD, Math.max(-LAT_LIMIT, Math.min(LAT_LIMIT, lat * RAD - FE))];
  }
  /* screen position and depth of a unit vector, the view turned by dl in longitude */
  const S3 = new Float64Array(3);
  function screenOf(x, y, z, dl = 0) {
    let m0 = M[0], m1 = M[1], m3 = M[3], m4 = M[4], m6 = M[6], m7 = M[7];
    if (dl) {
      const cl = Math.cos(lat0), sl = Math.sin(lat0), co = Math.cos(lon0 + dl), so = Math.sin(lon0 + dl);
      m0 = -so; m1 = co; m3 = -sl * co; m4 = -sl * so; m6 = cl * co; m7 = cl * so;
    }
    S3[0] = CX + R * (m0 * x + m1 * y); S3[1] = CY - R * (m3 * x + m4 * y + M[5] * z); S3[2] = m6 * x + m7 * y + M[8] * z;
    return S3;
  }
  const inOpen = (sx, sy, z) => z > 0.25 && sx > open.x0 && sx < open.x1 && sy > open.y0 && sy < open.y1;

  // ---------- relays
  let simT = 0, spinFactor = 1, spinHoldUntil = 0;
  const travel = u => {                               // progress with a 20 % ease at each end
    const a = 0.2, v = 1 / (1 - a);
    u = Math.max(0, Math.min(1, u));
    if (u < a) return 0.5 * v / a * u * u;
    if (u > 1 - a) return 1 - 0.5 * v / a * (1 - u) * (1 - u);
    return 0.5 * v * a + v * (u - a);
  };
  const durationOf = (net, e) => Math.max(3.5, net.geo[net.edges[e].g].len / (net.cfg.speed * RAD));
  const near = (net, i, j, deg) => net.N[3 * i] * net.N[3 * j] + net.N[3 * i + 1] * net.N[3 * j + 1] + net.N[3 * i + 2] * net.N[3 * j + 2] > Math.cos(deg * RAD);
  const spacing = () => Math.max(2, 64 / R / RAD);
  const crowded = (net, node, self) => net.walkers.some(w => w !== self && near(net, w.at, node, spacing()));
  const nodeScreen = (net, i, ahead) => screenOf(net.N[3 * i], net.N[3 * i + 1], net.N[3 * i + 2], ahead ? -SPIN * spinFactor * ahead : 0);
  function chooseEdge(net, node, back, self) {
    const opts = net.out[node].filter(e => e !== back);
    if (!opts.length) return -1;
    const [lo, hi] = net.cfg.prefer;
    let sum = 0;
    const ws = opts.map(e => {
      const E = net.edges[e], g = net.geo[E.g], s = nodeScreen(net, E.to, durationOf(net, e) + net.cfg.dwell);
      let w = net.flown[E.g] ? 1 : 4;
      w *= inOpen(s[0], s[1], s[2]) ? 1.8 : s[2] > 0 ? 0.3 : 0.04;
      const deg = g.len / RAD;
      w *= Math.min(1, deg / lo) * Math.min(1, hi / deg);
      w *= Math.pow(g.w / net.wmax, net.cfg.pow);
      if (crowded(net, E.to, self)) w *= 0.05;
      sum += w;
      return w;
    });
    let u = rnd() * sum;
    for (let k = 0; k < opts.length; k++) { u -= ws[k]; if (u <= 0) return opts[k]; }
    return opts[opts.length - 1];
  }
  function openNodes(net, self) {
    const res = [];
    for (let i = 0; i < net.out.length; i++) {
      if (!net.out[i].length) continue;
      const s = nodeScreen(net, i, 0);
      if (inOpen(s[0], s[1], s[2]) && !crowded(net, i, self)) res.push(i);
    }
    return res;
  }
  function depart(net, w, e, t) {
    w.e = e; w.t0 = t; w.dur = durationOf(net, e); w.state = 'go'; w.at = net.edges[e].to;
  }
  // Start one passage across the open map so both ends of a connection can be seen.
  function openingEdge(net) {
    let best = -1, bestScore = 0;
    const middleX = (open.x0 + open.x1) / 2, middleY = (open.y0 + open.y1) / 2;
    for (let e = 0; e < net.edges.length; e++) {
      const edge = net.edges[e];
      const start = nodeScreen(net, edge.from, 0);
      if (!inOpen(start[0], start[1], start[2])) continue;
      const x = start[0], y = start[1];
      const end = nodeScreen(net, edge.to, 0);
      if (!inOpen(end[0], end[1], end[2])) continue;
      const offset = Math.hypot((x + end[0]) / 2 - middleX, (y + end[1]) / 2 - middleY);
      const length = Math.hypot(x - end[0], y - end[1]);
      const score = length / (1 + 4 * offset / R);
      if (score > bestScore) { best = e; bestScore = score; }
    }
    return best;
  }
  function spawn(net) {
    net.walkers = []; net.flown.fill(0);
    const area = Math.max(0, open.x1 - open.x0) * Math.max(0, open.y1 - open.y0);
    const relays = Math.max(3, Math.round(net.cfg.relays * Math.min(1, area / (800 * 520))));
    const opening = openingEdge(net);
    let origin = -1;
    if (opening >= 0) {
      origin = net.edges[opening].from;
      const w = { at: origin, prev: -1, next: -1 };
      depart(net, w, opening, simT);
      w.t0 -= 0.32 * w.dur;
      net.walkers.push(w);
    }
    const pool = openNodes(net, null);
    // A seeded shuffle keeps the first view repeatable across browsers.
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    const picked = origin >= 0 ? [origin] : [];
    for (const node of pool) {
      if (net.walkers.length >= relays) break;
      if (picked.some(i => near(net, node, i, spacing()))) continue;
      const w = { at: node, prev: -1, next: -1 };
      const e = chooseEdge(net, node, -1, w);
      if (e < 0) continue;
      depart(net, w, e, simT);
      w.t0 -= rnd() * w.dur * 0.7;
      net.walkers.push(w);
      picked.push(node);
    }
  }
  function stepRelays(net) {
    for (const w of net.walkers) {
      if (w.state === 'go' && simT - w.t0 >= w.dur) {
        net.flown[net.edges[w.e].g] = 1;
        w.state = 'wait'; w.landed = w.t0 + w.dur; w.prev = w.e;
        let at = net.edges[w.e].to;
        const s = nodeScreen(net, at, 0);
        if (!inOpen(s[0], s[1], s[2]) || !net.out[at].length) {      // out of sight: the relay resumes in the open
          const pool = openNodes(net, w);
          if (pool.length) at = pool[Math.floor(rnd() * pool.length)];
        }
        w.at = at;
        w.next = chooseEdge(net, at, at === net.edges[w.e].to ? net.edges[w.e].back : -1, w);
        if (w.next < 0) { const pool = openNodes(net, w); if (pool.length) { w.at = pool[0]; w.next = chooseEdge(net, w.at, -1, w); } }
      }
      if (w.state === 'wait' && simT - w.landed >= net.cfg.dwell && w.next >= 0) depart(net, w, w.next, w.landed + net.cfg.dwell);
    }
  }

  // ---------- which view shows, and the camera
  let cur = 'air', prev = null, auto = true, nextSwitch = T_VIEW;
  let cam = null;
  let vLon = 0, vLat = 0;             // inertia, radians a second
  function turnTo(lon, lat, dur, swap = false) {
    const d = ((lon - lon0) % TAU + 3 * Math.PI) % TAU - Math.PI;      // the shorter way round
    const to = [lon0 + d, Math.max(-LAT_LIMIT, Math.min(LAT_LIMIT, lat))];
    vLon = vLat = 0;
    if (!dur || reduced() || paused) {
      [lon0, lat0] = to;
      cam = null;
      if (swap) finishSwap();
      return;
    }
    cam = { from: [lon0, lat0], to, elapsed: 0, dur, swap };
  }
  function finishSwap() {
    prev = null;
    rotate();
    spawn(nets[cur]);
    spawnedAt = simT;
    if (reduced() || paused) settle(nets[cur]);
  }
  function selectView(key, user) {
    if (user) auto = false;
    if (key === cur) { if (user && !prev) turnTo(...orientationOf(key), reduced() ? 0 : T_CLICK); return; }
    if (prev) finishSwap();
    prev = cur; cur = key;
    nets[cur].walkers = []; nets[cur].flown.fill(0);
    viewButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.globeView === key)));
    canvas.setAttribute('aria-label', `${VIEWS[key].caption}, on a globe. Drag or use the arrow keys to turn it.`);
    nextSwitch = simT + T_VIEW + T_TURN;
    turnTo(...orientationOf(key), user ? T_CLICK : T_TURN, true);
  }
  function settle(net) {               // reduced motion: build the lattice at once, then hold still
    const t = simT, f = spinFactor;
    spinFactor = 0;
    for (let k = 0; k < 180; k++) { simT += 0.25; stepRelays(net); }
    for (const w of net.walkers) if (w.state === 'go') w.t0 = simT - w.dur * (0.35 + 0.3 * rnd());
    const offset = simT - t;
    for (const w of net.walkers) {
      w.t0 -= offset;
      if (w.state === 'wait') w.landed -= offset;
    }
    spinFactor = f;
    simT = t;
    spawnedAt = t - 1;
  }

  // ---------- drawing
  const Q = new Float64Array(3);
  function pointOn(net, e, s) {        // the screen point at progress s along a directed edge, into Q
    const E = net.edges[e], g = net.geo[E.g], target = (E.rev ? 1 - s : s) * g.len;
    let lo = g.off, hi = g.off + g.n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (net.C[m] < target) lo = m; else hi = m; }
    const f = Math.max(0, Math.min(1, (target - net.C[lo]) / Math.max(1e-9, net.C[hi] - net.C[lo]))), P = net.P;
    const x = P[3 * lo] + f * (P[3 * hi] - P[3 * lo]), y = P[3 * lo + 1] + f * (P[3 * hi + 1] - P[3 * lo + 1]), z = P[3 * lo + 2] + f * (P[3 * hi + 2] - P[3 * lo + 2]);
    const l = Math.hypot(x, y, z);
    screenOf(x / l, y / l, z / l);
    Q[0] = S3[0]; Q[1] = S3[1]; Q[2] = S3[2];
    return Q;
  }
  function project(net) {
    const P = net.P, n = P.length / 3;
    for (let i = 0; i < n; i++) {
      const x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2];
      SX[i] = CX + R * (M[0] * x + M[1] * y);
      SY[i] = CY - R * (M[3] * x + M[4] * y + M[5] * z);
      SZ[i] = M[6] * x + M[7] * y + M[8] * z;
    }
  }
  /* add a geometry's visible part to the current path; band: -1 all, 0 near the rim, 1 the rest */
  function traceGeometry(net, g, band) {
    let on = false;
    for (let i = g.off + 1; i < g.off + g.n; i++) {
      const za = SZ[i - 1], zb = SZ[i];
      if (za <= 0 && zb <= 0) { on = false; continue; }
      if (band >= 0 && ((za + zb) / 2 < 0.25 ? 0 : 1) !== band) { on = false; continue; }
      let ax = SX[i - 1], ay = SY[i - 1], bx = SX[i], by = SY[i];
      if (za <= 0) { const t = za / (za - zb); ax += t * (bx - ax); ay += t * (by - ay); on = false; }
      else if (zb <= 0) { const t = za / (za - zb); bx = ax + t * (bx - ax); by = ay + t * (by - ay); }
      if (!on) { ctx.moveTo(ax, ay); on = true; }
      ctx.lineTo(bx, by);
      if (zb <= 0) on = false;
    }
  }
  function tracePart(net, e, s0, s1) {
    const n = Math.max(2, Math.ceil(Math.abs(s1 - s0) * (net.geo[net.edges[e].g].n - 1)) + 1);
    let on = false;
    for (let i = 0; i < n; i++) {
      pointOn(net, e, s0 + (s1 - s0) * i / (n - 1));
      if (Q[2] <= 0) { on = false; continue; }
      if (!on) { ctx.moveTo(Q[0], Q[1]); on = true; } else ctx.lineTo(Q[0], Q[1]);
    }
  }
  const TX = new Float32Array(32), TY = new Float32Array(32);
  function trail(net, e, s, alpha) {
    const span = Math.min(s, net.cfg.tail * RAD / Math.max(net.geo[net.edges[e].g].len, 1e-6));
    if (span <= 0) return;
    const K = 16;
    let n = 0;
    for (let k = 0; k <= K; k++) {
      pointOn(net, e, s - span + span * k / K);
      if (Q[2] <= 0.01) { n = 0; continue; }
      TX[n] = Q[0]; TY[n] = Q[1]; n++;
    }
    if (n < 3) return;
    const hw = net.cfg.trailWidth / 2;
    ctx.beginPath();
    for (let k = 0; k < n; k++) {                       // left edge, tail to head
      const a = Math.max(0, k - 1), b = Math.min(n - 1, k + 1);
      let nx = -(TY[b] - TY[a]), ny = TX[b] - TX[a];
      const l = Math.hypot(nx, ny) || 1, h = hw * k / (n - 1);
      nx /= l; ny /= l;
      if (k) ctx.lineTo(TX[k] + nx * h, TY[k] + ny * h); else ctx.moveTo(TX[k], TY[k]);
    }
    for (let k = n - 2; k > 0; k--) {                   // right edge, head to tail
      const a = Math.max(0, k - 1), b = Math.min(n - 1, k + 1);
      let nx = -(TY[b] - TY[a]), ny = TX[b] - TX[a];
      const l = Math.hypot(nx, ny) || 1, h = hw * k / (n - 1);
      ctx.lineTo(TX[k] - nx / l * h, TY[k] - ny / l * h);
    }
    ctx.closePath();
    const grad = ctx.createLinearGradient(TX[0], TY[0], TX[n - 1], TY[n - 1]);
    grad.addColorStop(0, rgba(INK.active, 0));
    grad.addColorStop(1, rgba(INK.active, 0.95 * alpha));
    ctx.fillStyle = grad;
    ctx.fill();
    if (net.key !== 'air') {                               // a round end at the head, as wide as the trail
      ctx.beginPath(); ctx.arc(TX[n - 1], TY[n - 1], hw, 0, TAU); ctx.fillStyle = rgba(INK.active, alpha); ctx.fill();
    }
  }
  function headingAt(net, e, s) {
    const g = net.geo[net.edges[e].g], ds = Math.min(0.02, 0.5 * RAD / Math.max(g.len, 1e-6));
    pointOn(net, e, Math.max(0, s - ds)); const x0 = Q[0], y0 = Q[1];
    pointOn(net, e, Math.min(1, s + ds));
    return Math.atan2(Q[1] - y0, Q[0] - x0);
  }
  function aircraft(net, edge, progress, opacity) {
    pointOn(net, edge, progress);
    const x = Q[0], y = Q[1], depth = Q[2];
    const alpha = opacity * smooth((depth - 0.04) / 0.28);
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(headingAt(net, edge, progress));
    const size = (W > 650 ? 1 : 0.92) * (0.82 + 0.18 * depth);
    ctx.scale(size, size);
    ctx.globalAlpha = alpha;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = INK.ocean;
    ctx.lineWidth = 1;
    ctx.stroke(AIRCRAFT);
    ctx.fillStyle = rgba(INK.active, 1);
    ctx.fill(AIRCRAFT);
    ctx.restore();
  }
  function drawNetwork(net, A, VA) {
    if (A <= 0) return;
    project(net);
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    for (let c = 0; c < 3; c++) {                       // legs not yet flown: three classes, two depth bands
      for (let band = 0; band < 2; band++) {
        ctx.beginPath();
        for (const g of net.geo) if (g.cls === c && !net.flown[g.idx]) traceGeometry(net, g, band);
        ctx.strokeStyle = rgba(INK.route, WEB_ALPHA[c] * (band ? 1 : 0.5) * A);
        ctx.lineWidth = WEB_WIDTH[c];
        ctx.stroke();
      }
    }
    for (let c = 0; c < 3; c++) {
      ctx.beginPath();
      for (const g of net.geo) if (g.cls === c && net.flown[g.idx]) traceGeometry(net, g, -1);
      ctx.strokeStyle = rgba(INK.passage, FLOWN_ALPHA[c] * A);
      ctx.lineWidth = FLOWN_WIDTH[c];
      ctx.stroke();
    }
    // Show the travelled portion up to each moving head, including the moment it crosses open ocean.
    if (VA > 0) {
      ctx.beginPath();
      for (const w of net.walkers) {
        if (w.state !== 'go') continue;
        tracePart(net, w.e, 0, travel((simT - w.t0) / w.dur));
      }
      ctx.strokeStyle = rgba(INK.passage, 0.78 * VA * A);
      ctx.lineWidth = 1.05;
      ctx.stroke();
    }
    for (let c = 0; c < 3; c++) {                       // places
      ctx.beginPath();
      const N = net.N;
      for (let i = 0; i < net.NC.length; i++) {
        if (net.NC[i] !== c) continue;
        const s = screenOf(N[3 * i], N[3 * i + 1], N[3 * i + 2]);
        if (s[2] < 0.12) continue;
        ctx.moveTo(s[0] + NODE_R[c], s[1]); ctx.arc(s[0], s[1], NODE_R[c], 0, TAU);
      }
      ctx.fillStyle = rgba(INK.active, NODE_ALPHA[c] * A);
      ctx.fill();
    }
    const VAA = A * VA;                                 // vehicles
    if (VAA <= 0) return;
    const cfg = net.cfg;
    for (const w of net.walkers) {
      if (w.state !== 'go') continue;
      const s = travel((simT - w.t0) / w.dur), fade = VAA * smooth((pointOn(net, w.e, s)[2] - 0.02) / 0.2);
      if (fade <= 0) continue;
      trail(net, w.e, s, fade);
    }
    if (net.key !== 'air') return;
    for (const w of net.walkers) {
      if (w.state === 'go') {
        aircraft(net, w.e, travel((simT - w.t0) / w.dur), VAA);
      } else {
        const elapsed = simT - w.landed;
        if (w.prev >= 0 && elapsed < 0.5) aircraft(net, w.prev, 1, VAA * (1 - elapsed / 0.5));
        if (w.next >= 0 && elapsed > cfg.dwell - 0.5) {
          aircraft(net, w.next, 0, VAA * Math.min(1, (elapsed - cfg.dwell + 0.5) / 0.5));
        }
      }
    }
  }

  function drawGrid() {
    ctx.beginPath();
    for (const line of grid) {
      let on = false;
      for (let i = 0; i < line.length; i += 3) {
        const p = screenOf(line[i], line[i + 1], line[i + 2]);
        if (p[2] <= 0.025) { on = false; continue; }
        if (on) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]);
        on = true;
      }
    }
    ctx.strokeStyle = rgba(INK.grid, 0.13);
    ctx.lineWidth = 0.65;
    ctx.stroke();
  }

  function drawLand() {
    const n = dots.length / 3;
    const r = dotR;
    let m = 0;
    for (let i = 0; i < n; i++) {
      const x = dots[3 * i], y = dots[3 * i + 1], z = dots[3 * i + 2];
      const d = M[6] * x + M[7] * y + M[8] * z;
      if (d < 0.02) continue;
      const sy = CY - R * (M[3] * x + M[4] * y + M[5] * z);
      if (sy < OY - 2 || sy > BASE + 2) continue;
      const sx = CX + R * (M[0] * x + M[1] * y);
      if (sx < OX - 2 || sx > W + 2) continue;
      DX[2 * m] = sx; DX[2 * m + 1] = sy; DB[m] = d < LAND_Z[0] ? 0 : d < LAND_Z[1] ? 1 : d < LAND_Z[2] ? 2 : 3; m++;
    }
    for (let b = 0; b < 4; b++) {
      ctx.beginPath();
      const rb = r * LAND_SIZE[b];
      for (let k = 0; k < m; k++) if (DB[k] === b) { const sx = DX[2 * k], sy = DX[2 * k + 1]; ctx.moveTo(sx + rb, sy); ctx.arc(sx, sy, rb, 0, TAU); }
      ctx.fillStyle = rgba(INK.land, LAND_BANDS[b]);
      ctx.fill();
    }
  }
  let frames = 0;
  function render() {
    frames++;
    rotate();
    ctx.setTransform(1, 0, 0, 1, 0, 0);                 // clear whole device pixels, so that no frame is kept
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(DPR, 0, 0, DPR, -OX * DPR, -OY * DPR);   // section coordinates; the canvas's edges crop the ball
    ctx.beginPath(); ctx.arc(CX, CY, R, 0, TAU); ctx.fillStyle = INK.ocean; ctx.fill();
    drawGrid();
    drawLand();
    if (prev && cam && cam.swap) {
      const u = cam.elapsed / cam.dur;
      drawNetwork(nets[prev], 1 - smooth(u / 0.35), 1);
      drawNetwork(nets[cur], smooth((u - 0.55) / 0.45), 0);
    } else drawNetwork(nets[cur], 1, Math.min(1, (simT - spawnedAt) / 0.8));
    ctx.beginPath(); ctx.arc(CX, CY, R, 0, TAU); ctx.strokeStyle = rgba(INK.land, 0.43); ctx.lineWidth = 0.8; ctx.stroke();
  }

  // ---------- the loop
  let visible = false, paused = motion.matches, raf = 0, last = 0, spawnedAt = 0, dragging = null, manual = false;
  const reduced = () => motion.matches;
  const onScreen = () => visible && !document.hidden;
  const running = () => onScreen() && !paused;
  const busy = () => dragging || cam || Math.abs(vLon) + Math.abs(vLat) > 1e-4;
  function update(dt, now) {
    const live = manual || running();
    if (cam && live) {
      cam.elapsed = Math.min(cam.dur, cam.elapsed + dt);
      const u = cam.elapsed / cam.dur, e = smooth(u);
      lon0 = cam.from[0] + (cam.to[0] - cam.from[0]) * e; lat0 = cam.from[1] + (cam.to[1] - cam.from[1]) * e;
      if (u >= 1) { const swap = cam.swap; cam = null; if (swap) finishSwap(); }
    } else if (!dragging && (vLon || vLat)) {
      lon0 += vLon * dt; lat0 = Math.max(-LAT_LIMIT, Math.min(LAT_LIMIT, lat0 + vLat * dt));
      const k = Math.exp(-dt / 0.45); vLon *= k; vLat *= k;
      if (Math.abs(vLon) + Math.abs(vLat) < 1e-4) vLon = vLat = 0;
    }
    if (!live) return;
    simT += dt;
    const target = now < spinHoldUntil ? 0 : 1;
    spinFactor += (target - spinFactor) * Math.min(1, dt / (target ? 1.5 : 0.2));
    if (!cam && !dragging) lon0 -= SPIN * spinFactor * dt;
    if (prev) stepRelays(nets[prev]);
    stepRelays(nets[cur]);
    if (auto && !details.open && !prev && !cam && simT >= nextSwitch) selectView(ORDER[(ORDER.indexOf(cur) + 1) % ORDER.length], false);
  }
  // Compare frame intervals after drawing and after skipping to choose the canvas resolution and rate.
  let level = 0, lastCall = 0, drew = false, afterDrawn = 0, afterSkipped = 0, slowSince = 0, idleFps = 30;
  const ema = (a, v) => (a ? a * 0.9 + v * 0.1 : v);
  function degrade() {
    level++; afterDrawn = afterSkipped = slowSince = 0;
    if (level === 1) budget = Math.min(budget, 2.4e6);
    else if (level === 2) budget = 1;
    else idleFps = 15;
    if (level <= 2 && layout()) render();
  }
  function frame(now) {
    raf = 0;
    if (manual || !onScreen()) return;
    const calm = !busy();
    if (lastCall && calm && now - lastCall < 250) {
      if (drew) afterDrawn = ema(afterDrawn, now - lastCall); else afterSkipped = ema(afterSkipped, now - lastCall);
    }
    lastCall = now;
    const interval = 1000 / (calm ? idleFps : 60);
    if (last && now - last < interval - 2) { drew = false; schedule(); return; }
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0;
    last = now;
    if ((window.devicePixelRatio || 1) !== ratio) layout();      // the window moved to another screen
    update(dt, now);
    render();
    drew = true;
    if (calm && level < 3 && afterSkipped && afterDrawn > 20 && afterDrawn > 2.5 * afterSkipped) {
      if (!slowSince) slowSince = now; else if (now - slowSince > 2500) degrade();
    } else slowSince = 0;
    schedule();
  }
  function schedule() {
    if (raf) return;
    if (running()) raf = requestAnimationFrame(frame);
    else { last = lastCall = 0; drew = false; afterDrawn = afterSkipped = slowSince = 0; }
  }
  function kick() {
    if (!manual && onScreen() && !raf) raf = requestAnimationFrame(frame);
  }
  function visibilityChanged() {
    if (onScreen()) { kick(); return; }
    cancelAnimationFrame(raf);
    raf = last = lastCall = 0;
    drew = false;
    afterDrawn = afterSkipped = slowSince = 0;
  }

  // ---------- input
  function geoAt(sx, sy) {             // the longitude and latitude under a screen point, or null
    const x = (sx - CX) / R, y = (CY - sy) / R, q = x * x + y * y;
    if (q > 1) return null;
    const z = Math.sqrt(1 - q);
    const px = M[0] * x + M[3] * y + M[6] * z, py = M[1] * x + M[4] * y + M[7] * z, pz = M[2] * x + M[5] * y + M[8] * z;
    return [Math.atan2(py, px), Math.asin(Math.max(-1, Math.min(1, pz)))];
  }
  function local(ev) { const b = section.getBoundingClientRect(); return [ev.clientX - b.left, ev.clientY - b.top]; }
  const onBall = (x, y) => (x - CX) ** 2 + (y - CY) ** 2 < R * R && x > OX && y > OY && y < BASE;
  function hold() { spinHoldUntil = performance.now() + 3000; nextSwitch = Math.max(nextSwitch, simT + 20); }
  canvas.addEventListener('pointerdown', ev => {
    if (ev.button !== 0) return;
    const [x, y] = local(ev);
    if (!onBall(x, y)) return;
    canvas.setPointerCapture(ev.pointerId);
    if (cam && cam.swap) finishSwap();
    cam = null; vLon = vLat = 0;
    dragging = { id: ev.pointerId, x, y, x0: x, y0: y, t0: performance.now(), t: performance.now(), moved: false,
      touch: ev.pointerType === 'touch', lon: lon0, lat: lat0 };
    canvas.dataset.drag = '';
    hold(); kick();
  });
  canvas.addEventListener('pointermove', ev => {
    const [x, y] = local(ev);
    if (!dragging) { if (onBall(x, y)) canvas.dataset.over = ''; else delete canvas.dataset.over; return; }
    if (ev.pointerId !== dragging.id) return;
    const dx = x - dragging.x, dy = y - dragging.y, now = performance.now(), dt = Math.max(1, now - dragging.t) / 1000;
    if (Math.hypot(x - dragging.x0, y - dragging.y0) > 4) dragging.moved = true;
    const g = geoAt(x, y), c = Math.max(0.35, Math.cos(g ? g[1] : lat0));
    const dLon = -dx / (R * c), dLat = dragging.touch ? 0 : dy / R;
    lon0 += dLon; lat0 = Math.max(-LAT_LIMIT, Math.min(LAT_LIMIT, lat0 + dLat));
    vLon = 0.7 * vLon + 0.3 * dLon / dt; vLat = 0.7 * vLat + 0.3 * dLat / dt;
    Object.assign(dragging, { x, y, t: now });
    hold(); kick();
  });
  function release(ev, cancel) {
    if (!dragging || ev.pointerId !== dragging.id) return;
    const click = !cancel && !dragging.moved && performance.now() - dragging.t0 < 350;
    if (performance.now() - dragging.t > 80 || paused || reduced()) vLon = vLat = 0;
    if (cancel && dragging.touch) { lon0 = dragging.lon; lat0 = dragging.lat; vLon = vLat = 0; }
    dragging = null; delete canvas.dataset.drag;
    if (click) {                        // bring the clicked place to the focus point
      const [x, y] = local(ev), p = geoAt(x, y), f = geoAt(CX, FY);
      if (p && f) { vLon = vLat = 0; turnTo(lon0 + (p[0] - f[0]), lat0 + (p[1] - f[1]), reduced() ? 0 : T_CLICK); }
    }
    hold(); kick();
  }
  canvas.addEventListener('pointerup', ev => release(ev, false));
  canvas.addEventListener('pointercancel', ev => release(ev, true));
  canvas.addEventListener('pointerleave', () => { if (!dragging) delete canvas.dataset.over; });
  canvas.addEventListener('keydown', ev => {
    const step = { ArrowLeft: [-15, 0], ArrowRight: [15, 0], ArrowUp: [0, 10], ArrowDown: [0, -10] }[ev.key];
    if (!step && ev.key !== 'Home') return;
    ev.preventDefault();
    const base = cam ? cam.to : [lon0, lat0];
    if (cam && cam.swap) finishSwap();
    if (ev.key === 'Home') turnTo(...orientationOf(cur), reduced() ? 0 : T_KEY * 2);
    else turnTo(base[0] + step[0] * RAD, base[1] + step[1] * RAD, reduced() ? 0 : T_KEY);
    hold(); kick();
  });
  function closeDetails() {
    if (!details.open) return;
    details.open = false;
    summary.focus({preventScroll: true});
  }
  details.addEventListener('keydown', event => {
    if (event.key === 'Escape' && details.open) {
      event.preventDefault();
      closeDetails();
    }
  });
  document.addEventListener('pointerdown', event => {
    if (details.open && !details.contains(event.target)) details.open = false;
  });
  details.addEventListener('focusout', event => {
    if (event.relatedTarget && !details.contains(event.relatedTarget)) details.open = false;
  });
  viewButtons.forEach(button => button.addEventListener('click', () => {
    selectView(button.dataset.globeView, true);
    closeDetails();
    hold();
    kick();
  }));
  function syncPause() {
    const label = paused ? 'Play the globe' : 'Pause the globe';
    pauseButton.setAttribute('aria-label', label);
    pauseButton.title = label;
  }
  let userPaused = false;
  pauseButton.addEventListener('click', () => {
    paused = !paused;
    userPaused = paused;
    vLon = vLat = 0;
    if (paused && cam?.swap) turnTo(...cam.to, 0, true);
    syncPause();
    kick();
  });
  motion.addEventListener('change', () => {
    paused = motion.matches || userPaused;
    if (motion.matches) {
      if (cam) turnTo(...cam.to, 0, cam.swap);
      else settle(nets[cur]);
      vLon = vLat = 0;
    }
    syncPause();
    kick();
  });
  document.addEventListener('visibilitychange', visibilityChanged);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    visibilityChanged();
  }, { threshold: 0 }).observe(section);
  (function watchRatio() {
    matchMedia(`(resolution: ${window.devicePixelRatio || 1}dppx)`).addEventListener('change', () => { if (layout()) render(); watchRatio(); }, { once: true });
  })();
  let resizeQueued = false;
  new ResizeObserver(() => {
    if (resizeQueued) return;
    resizeQueued = true;
    requestAnimationFrame(() => { resizeQueued = false; if (layout()) { render(); kick(); } });
  }).observe(section);

  // Measure the same layout the reader sees, including the caption and the map band.
  canvas.hidden = false;
  caption.hidden = false;
  layout();
  [lon0, lat0] = orientationOf(cur);
  rotate();
  spawn(nets[cur]);
  if (reduced()) settle(nets[cur]);
  canvas.setAttribute('aria-label', `${VIEWS[cur].caption}, on a globe. Drag or use the arrow keys to turn it.`);
  syncPause();
  render();
  requestAnimationFrame(() => { canvas.dataset.ready = ''; });
  kick();
  const api = {
    select: key => selectView(key, true),
    // for tests: advance the simulation without the clock
    step(dt) { visible = true; update(dt, performance.now()); render(); },
    manual(on) { manual = on; if (!on) kick(); },
    stats: () => ({ view: cur, t: simT, dots: dots.length / 3, dpr: DPR, size: [canvas.width, canvas.height], R, CX, CY, BASE, OX, OY, level, frames, flown: ORDER.map(k => nets[k].flown.reduce((s, v) => s + v, 0)) }),
    get state() { return { lon0, lat0, paused, visible, raf: !!raf }; },
  };
  if (/[?&]globe-test\b/.test(location.search)) window.bellmanGlobe = api;
  return api;
}
