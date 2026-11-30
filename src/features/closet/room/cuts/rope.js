import * as THREE from 'three';

// Física de cuerda para accesorios que cuelgan (cintos y collares): una fila de partículas (Verlet con restricciones de
// distancia) y la malla del modelo "pegada" a esa fila, que se dobla siguiéndola.
// La simulación vive en el marco del lugar del accesorio (el padre del grupo que se mueve al abrirlo o arrastrarlo); así,
// al mover el accesorio, la cuerda se queda atrás por inercia y se balancea.

const STEP = 1 / 120; // s por paso de la simulación
const GRAVITY = -9.8;
const _v = new THREE.Vector3();

class Rope {
  // rest: posiciones iniciales (Vector3[]); closed: la última partícula se une con la primera (collar)
  constructor(rest, { closed = false, damping = 0.985, iterations = 10, bend = 0, friction = 0.4 } = {}) {
    const n = rest.length;
    Object.assign(this, { n, closed, damping, iterations, bend, friction });
    this.pos = new Float32Array(n * 3);
    this.prev = new Float32Array(n * 3);
    rest.forEach((p, i) => { p.toArray(this.pos, i * 3); p.toArray(this.prev, i * 3); });
    this.w = new Float32Array(n).fill(1); // 1 / masa
    this.rad = new Float32Array(n).fill(0.003); // grosor (para chocar con el maniquí)
    const links = closed ? n : n - 1;
    this.len = Float32Array.from({ length: links }, (_, i) => rest[i].distanceTo(rest[(i + 1) % n]));
    this.len2 = Float32Array.from({ length: Math.max(0, n - 2) }, (_, i) => rest[i].distanceTo(rest[i + 2]));
    this.pins = new Map(); // partícula -> [x, y, z] fijo
    this.collide = null; // (pos, k, r) => true si la empujó fuera de algo
    this.motion = 0; // cuánto se movió en el último paso (para dormirla)
  }

  setAll(arr) { this.pos.set(arr); this.prev.set(arr); }

  link(i, j, rest, k) {
    const { pos, w } = this;
    const wi = this.pins.has(i) ? 0 : w[i], wj = this.pins.has(j) ? 0 : w[j];
    if (wi + wj === 0) return;
    const a = i * 3, b = j * 3;
    const dx = pos[b] - pos[a], dy = pos[b + 1] - pos[a + 1], dz = pos[b + 2] - pos[a + 2];
    const d = Math.hypot(dx, dy, dz) || 1e-9;
    const c = ((d - rest) / d / (wi + wj)) * k;
    pos[a] += dx * c * wi; pos[a + 1] += dy * c * wi; pos[a + 2] += dz * c * wi;
    pos[b] -= dx * c * wj; pos[b + 1] -= dy * c * wj; pos[b + 2] -= dz * c * wj;
  }

  step(h) {
    const { pos, prev, n, damping } = this;
    for (let i = 0; i < n; i++) {
      const k = i * 3;
      if (this.pins.has(i)) continue;
      for (let d = 0; d < 3; d++) {
        const v = (pos[k + d] - prev[k + d]) * damping;
        prev[k + d] = pos[k + d];
        pos[k + d] += v + (d === 1 ? GRAVITY * h * h : 0);
      }
    }
    for (const [i, p] of this.pins) {
      const k = i * 3;
      prev[k] = pos[k]; prev[k + 1] = pos[k + 1]; prev[k + 2] = pos[k + 2];
      pos[k] = p[0]; pos[k + 1] = p[1]; pos[k + 2] = p[2];
    }
    for (let it = 0; it < this.iterations; it++) {
      // de ida y de vuelta en turnos: así no se carga hacia un lado (el collar queda parejo)
      const L = this.len.length;
      for (let c = 0; c < L; c++) { const i = it % 2 ? L - 1 - c : c; this.link(i, (i + 1) % n, this.len[i], 1); }
      if (this.bend) for (let i = 0; i < this.len2.length; i++) this.link(i, i + 2, this.len2[i], this.bend);
      if (this.collide) {
        for (let i = 0; i < n; i++) {
          if (this.pins.has(i) || !this.collide(pos, i * 3, this.rad[i])) continue;
          // roce: lo que toca el maniquí pierde parte de su velocidad
          const k = i * 3;
          for (let d = 0; d < 3; d++) prev[k + d] += (pos[k + d] - prev[k + d]) * this.friction;
        }
      }
    }
    let m = 0;
    for (let i = 0; i < n * 3; i++) m = Math.max(m, Math.abs(pos[i] - prev[i]));
    this.motion = m;
  }

  // mueve todo junto (sin cambiar su velocidad): lo que no se mueve así es lo que se queda atrás por inercia
  carry(dx, dy, dz) {
    for (let i = 0; i < this.n; i++) {
      if (this.pins.has(i)) continue;
      const k = i * 3;
      this.pos[k] += dx; this.pos[k + 1] += dy; this.pos[k + 2] += dz;
      this.prev[k] += dx; this.prev[k + 1] += dy; this.prev[k + 2] += dz;
    }
  }

  // empujón: velocidad (m/s) por partícula
  push(fn) {
    for (let i = 0; i < this.n; i++) {
      if (this.pins.has(i)) continue;
      const v = fn(i);
      if (!v) continue;
      for (let d = 0; d < 3; d++) this.prev[i * 3 + d] -= v[d] * STEP;
    }
  }
}

// Une cada vértice de las mallas al punto más cercano de la fila de reposo (segmento + fracción) con su desplazamiento;
// al doblarse la fila, el desplazamiento gira con ella. anchor: la pieza entera cuelga rígida de esa partícula (el dije).
class Skin {
  constructor(rest, closed, parts) {
    this.n = rest.length;
    this.closed = closed;
    this.rest = rest;
    this.restT = tangents(rest.flatMap((p) => p.toArray()), this.n, closed);
    this.parts = parts.map(({ mesh, anchor }) => {
      const pa = mesh.geometry.attributes.position, na = mesh.geometry.attributes.normal;
      const count = pa.count;
      const seg = new Uint16Array(count), f = new Float32Array(count), off = new Float32Array(count * 3);
      const segs = closed ? this.n : this.n - 1;
      for (let v = 0; v < count; v++) {
        _v.fromBufferAttribute(pa, v);
        let best = Infinity, bi = 0, bf = 0;
        if (anchor != null) { bi = anchor; bf = 0; } else {
          for (let s = 0; s < segs; s++) {
            const a = rest[s], b = rest[(s + 1) % this.n];
            const abx = b.x - a.x, aby = b.y - a.y, abz = b.z - a.z;
            const l2 = abx * abx + aby * aby + abz * abz || 1e-12;
            const t = Math.min(1, Math.max(0, ((_v.x - a.x) * abx + (_v.y - a.y) * aby + (_v.z - a.z) * abz) / l2));
            const d = (a.x + abx * t - _v.x) ** 2 + (a.y + aby * t - _v.y) ** 2 + (a.z + abz * t - _v.z) ** 2;
            if (d < best) { best = d; bi = s; bf = t; }
          }
        }
        seg[v] = bi; f[v] = bf;
        const a = rest[bi], b = rest[(bi + 1) % this.n];
        off[v * 3] = _v.x - (a.x + (b.x - a.x) * bf);
        off[v * 3 + 1] = _v.y - (a.y + (b.y - a.y) * bf);
        off[v * 3 + 2] = _v.z - (a.z + (b.z - a.z) * bf);
      }
      mesh.frustumCulled = false; // se dobla: su caja original ya no sirve
      return { pa, na, seg, f, off, nrm: na ? Float32Array.from(na.array) : null, anchor };
    });
    this.q = new Float32Array(this.n * 4);
  }

  // cur: posiciones de las partículas en el marco del modelo
  deform(cur) {
    const { n, q, restT } = this;
    const curT = tangents(cur, n, this.closed);
    const qa = new THREE.Quaternion(), ta = new THREE.Vector3(), tb = new THREE.Vector3();
    for (let i = 0; i < n; i++) {
      qa.setFromUnitVectors(ta.fromArray(restT, i * 3), tb.fromArray(curT, i * 3));
      qa.toArray(q, i * 4);
    }
    for (const { pa, na, seg, f, off, nrm, anchor } of this.parts) {
      const P = pa.array, N = na?.array;
      if (anchor != null) { this.hang(anchor, cur, curT, pa, na, off, nrm); continue; }
      for (let v = 0; v < seg.length; v++) {
        const i = seg[v], j = (i + 1) % n, t = f[v], s = 1 - t;
        const a = i * 3, b = j * 3, qi = i * 4, qj = j * 4;
        // giro del vértice: mezcla de los giros de las dos partículas
        const sg = q[qi] * q[qj] + q[qi + 1] * q[qj + 1] + q[qi + 2] * q[qj + 2] + q[qi + 3] * q[qj + 3] < 0 ? -t : t;
        let qx = q[qi] * s + q[qj] * sg, qy = q[qi + 1] * s + q[qj + 1] * sg, qz = q[qi + 2] * s + q[qj + 2] * sg, qw = q[qi + 3] * s + q[qj + 3] * sg;
        const ql = Math.hypot(qx, qy, qz, qw) || 1;
        qx /= ql; qy /= ql; qz /= ql; qw /= ql;
        const o = v * 3;
        rotate(off, o, qx, qy, qz, qw, P, o);
        P[o] += cur[a] * s + cur[b] * t;
        P[o + 1] += cur[a + 1] * s + cur[b + 1] * t;
        P[o + 2] += cur[a + 2] * s + cur[b + 2] * t;
        if (N) rotate(nrm, o, qx, qy, qz, qw, N, o);
      }
      pa.needsUpdate = true;
      if (na) na.needsUpdate = true;
    }
  }
}

Skin.prototype.hang = function hang(i, cur, curT, pa, na, off, nrm) {
  // el dije cuelga derecho hacia abajo (por su peso): solo gira de lado a lado siguiendo la dirección de la cadena
  const rt = this.restT, k = i * 3;
  const a0 = Math.atan2(-rt[k + 2], rt[k]), a1 = Math.atan2(-curT[k + 2], curT[k]);
  const h = Math.hypot(curT[k], curT[k + 2]) > 0.2 ? (a1 - a0) / 2 : 0;
  const qy = Math.sin(h), qw = Math.cos(h);
  const P = pa.array, N = na?.array;
  for (let o = 0; o < off.length; o += 3) {
    rotate(off, o, 0, qy, 0, qw, P, o);
    P[o] += cur[k]; P[o + 1] += cur[k + 1]; P[o + 2] += cur[k + 2];
    if (N) rotate(nrm, o, 0, qy, 0, qw, N, o);
  }
  pa.needsUpdate = true;
  if (na) na.needsUpdate = true;
};

// out[o] = q * src[s] (vector de 3)
function rotate(src, s, qx, qy, qz, qw, out, o) {
  const x = src[s], y = src[s + 1], z = src[s + 2];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  out[o] = x + qw * tx + (qy * tz - qz * ty);
  out[o + 1] = y + qw * ty + (qz * tx - qx * tz);
  out[o + 2] = z + qw * tz + (qx * ty - qy * tx);
}

// dirección de la fila en cada partícula (promedio de sus dos tramos)
function tangents(p, n, closed) {
  const t = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const a = closed ? (i - 1 + n) % n : Math.max(0, i - 1), b = closed ? (i + 1) % n : Math.min(n - 1, i + 1);
    const x = p[b * 3] - p[a * 3], y = p[b * 3 + 1] - p[a * 3 + 1], z = p[b * 3 + 2] - p[a * 3 + 2];
    const l = Math.hypot(x, y, z) || 1;
    t[i * 3] = x / l; t[i * 3 + 1] = y / l; t[i * 3 + 2] = z / l;
  }
  return t;
}

// Une cuerda y malla. Cada cuadro: frame(dt, M, home) con M = matriz del modelo dentro del marco del lugar.
class RopeRig {
  constructor(rope, skin) {
    this.rope = rope;
    this.skin = skin;
    this.M = new THREE.Matrix4().set(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); // fuerza el primer cuadro
    this.inv = new THREE.Matrix4();
    this.local = new Float32Array(rope.n * 3);
    this.acc = 0;
    this.asleep = false;
  }

  frame(dt, M, state) {
    const moved = !M.equals(this.M);
    this.setup(M, state);
    if (moved) { this.M.copy(M); this.asleep = false; }
    if (this.asleep) return;
    this.acc = Math.min(this.acc + dt, STEP * 4);
    let still = true;
    while (this.acc >= STEP) {
      this.acc -= STEP;
      this.rope.step(STEP);
      if (this.rope.motion > 2e-6) still = false;
    }
    if (still && !moved) this.asleep = true;
    this.inv.copy(M).invert();
    const { pos, n } = this.rope, out = this.local;
    for (let i = 0; i < n; i++) {
      _v.fromArray(pos, i * 3).applyMatrix4(this.inv).toArray(out, i * 3);
    }
    this.skin.deform(out);
  }

  poke(fn) { this.rope.push(fn); this.asleep = false; }
}

const CARRY = 0.88; // fracción del movimiento del gancho que se lleva todo el cinto (más alto: se mece menos)

// Cinto: cuerda abierta, colgada de su punta de arriba (el ganchito); pesada y algo tiesa, se mece despacio.
class BeltRig extends RopeRig {
  constructor(meshes, length) {
    const N = 14;
    const rest = Array.from({ length: N }, (_, i) => new THREE.Vector3(0, (-length * i) / (N - 1), 0));
    super(new Rope(rest, { damping: 0.978, iterations: 8, bend: 0.35 }), new Skin(rest, false, meshes.map((mesh) => ({ mesh }))));
    this.rest = rest;
    this.started = false;
  }

  setup(M) {
    if (!this.started) {
      this.started = true;
      const arr = new Float32Array(this.rope.n * 3);
      this.rest.forEach((p, i) => _v.copy(p).applyMatrix4(M).toArray(arr, i * 3));
      this.rope.setAll(arr);
    }
    _v.set(0, 0, 0).applyMatrix4(M);
    // pesado: casi todo el movimiento del gancho se lleva al cinto entero; solo un poco se queda atrás y lo mece
    const old = this.rope.pins.get(0);
    if (old) this.rope.carry((_v.x - old[0]) * CARRY, (_v.y - old[1]) * CARRY, (_v.z - old[2]) * CARRY);
    this.rope.pins.set(0, [_v.x, _v.y, _v.z]);
  }

  poke() { super.poke((i) => [0, 0, (-0.12 * i) / (this.rope.n - 1)]); } // al tocarlo, se va un poco hacia la pared
}

// --- Collar ---

// Maniquí de cuello (ver AccessoryWall) en el marco de su base: distancia con signo a su superficie (torso + cuello,
// cajas redondeadas), más la tabla del mueble y la pared.
const BUST = [
  { c: [0, 0.1145, 0], h: [0.108, 0.1145, 0.047], r: 0.03 }, // torso y hombros
  { c: [0, 0.2, 0], h: [0.042, 0.1, 0.047], r: 0.02 }, // cuello
];
function bustDist(x, y, z) {
  let d = Infinity;
  for (const { c, h, r } of BUST) {
    const qx = Math.abs(x - c[0]) - h[0] + r, qy = Math.abs(y - c[1]) - h[1] + r, qz = Math.abs(z - c[2]) - h[2] + r;
    const out = Math.hypot(Math.max(qx, 0), Math.max(qy, 0), Math.max(qz, 0));
    d = Math.min(d, out + Math.min(Math.max(qx, qy, qz), 0) - r);
  }
  return d;
}
function collideBust(pos, k, r, ox) {
  let hit = false;
  const x = pos[k] - ox, y = pos[k + 1], z = pos[k + 2];
  const d = bustDist(x, y, z);
  if (d < r) {
    const e = 1e-4;
    let gx = bustDist(x + e, y, z) - bustDist(x - e, y, z);
    let gy = bustDist(x, y + e, z) - bustDist(x, y - e, z);
    let gz = bustDist(x, y, z + e) - bustDist(x, y, z - e);
    const gl = Math.hypot(gx, gy, gz) || 1;
    gx /= gl; gy /= gl; gz /= gl;
    pos[k] += gx * (r - d); pos[k + 1] += gy * (r - d); pos[k + 2] += gz * (r - d);
    hit = true;
  }
  if (pos[k + 1] < -0.012 + r) { pos[k + 1] = -0.012 + r; hit = true; } // tabla del mueble
  if (pos[k + 2] < -0.1 + r) { pos[k + 2] = -0.1 + r; hit = true; } // pared
  return hit;
}

// La línea de la cadena: promedio de los vértices de la cadena por ángulo alrededor de su centro (de abajo, hacia +x).
function traceLoop(geo, K = 72) {
  geo.computeBoundingBox();
  const c = geo.boundingBox.getCenter(new THREE.Vector3());
  const sum = Array.from({ length: K }, () => [0, 0, 0, 0]);
  const pa = geo.attributes.position;
  for (let v = 0; v < pa.count; v++) {
    _v.fromBufferAttribute(pa, v);
    const a = Math.atan2(_v.y - c.y, _v.x - c.x);
    const b = sum[Math.min(K - 1, Math.floor(((a + Math.PI) / (2 * Math.PI)) * K))];
    b[0] += _v.x; b[1] += _v.y; b[2] += _v.z; b[3]++;
  }
  const pts = [];
  for (let i = 0; i < K; i++) {
    const b = sum[(i + K / 4) % K]; // empieza abajo (ángulo -90°)
    if (b[3]) pts.push(new THREE.Vector3(b[0] / b[3], b[1] / b[3], b[2] / b[3]));
  }
  return pts.length >= K * 0.6 ? pts : null;
}

// Reparte n puntos a la misma distancia a lo largo de una línea cerrada.
function resample(pts, n) {
  const L = pts.map((p, i) => p.distanceTo(pts[(i + 1) % pts.length]));
  const total = L.reduce((a, b) => a + b, 0);
  const out = [];
  let seg = 0, acc = 0;
  for (let i = 0; i < n; i++) {
    const s = (total * i) / n;
    while (acc + L[seg] < s) { acc += L[seg]; seg++; }
    out.push(pts[seg].clone().lerp(pts[(seg + 1) % pts.length], (s - acc) / (L[seg] || 1)));
  }
  return { out, total };
}

// Perímetro de una elipse (Ramanujan)
const ellipse = (a, b) => Math.PI * (3 * (a + b) - Math.sqrt((3 * a + b) * (a + 3 * b)));

const N_CHAIN = 48;
const PIN_ARC = 7; // en detalle se sostiene de la curva de arriba (como de un cuello invisible): queda abierto y gira
class NecklaceRig extends RopeRig {
  // perimeter: largo de la cadena (m); center: altura del centro del collar cuando cuelga (vista de detalle)
  constructor(meshes, { perimeter, center }) {
    // la cadena es la pieza más grande; lo demás (dije) cuelga de la partícula más cercana
    const diag = (m) => { m.geometry.computeBoundingBox(); return m.geometry.boundingBox.getSize(new THREE.Vector3()).length(); };
    const chain = meshes.reduce((a, m) => (diag(m) > diag(a) ? m : a));
    let loop = traceLoop(chain.geometry);
    if (!loop) throw new Error('sin cadena');
    // dije (todo lo que no es la cadena): cuelga junto del punto de la cadena más cercano a su parte de arriba
    const charms = meshes.filter((m) => m !== chain);
    const cb = new THREE.Box3();
    charms.forEach((m) => cb.union(m.geometry.boundingBox));
    if (charms.length) {
      const top = new THREE.Vector3((cb.min.x + cb.max.x) / 2, cb.max.y, (cb.min.z + cb.max.z) / 2);
      let k = 0;
      loop.forEach((p, i) => { if (p.distanceTo(top) < loop[k].distanceTo(top)) k = i; });
      loop = [...loop.slice(k), ...loop.slice(0, k)]; // la partícula 0 es la del dije
    }
    const { out, total } = resample(loop, N_CHAIN);
    // collar parejo: cada lado es el espejo del otro respecto al punto del dije (x = 0)
    const box = new THREE.Box3().setFromPoints(out), lc = box.getCenter(new THREE.Vector3());
    const s = perimeter / total;
    const fit = new THREE.Matrix4().makeTranslation(0, center, 0)
      .multiply(new THREE.Matrix4().makeScale(s, s, s))
      .multiply(new THREE.Matrix4().makeTranslation(-out[0].x, -lc.y, -lc.z));
    meshes.forEach((m) => m.geometry.applyMatrix4(fit));
    const rest = out.map((p) => p.applyMatrix4(fit));
    for (let i = 1; i < N_CHAIN / 2; i++) {
      const a = rest[i], b = rest[N_CHAIN - i];
      const x = (a.x - b.x) / 2, y = (a.y + b.y) / 2, z = (a.z + b.z) / 2;
      a.set(x, y, z); b.set(-x, y, z);
    }
    rest[0].x = 0; rest[N_CHAIN / 2].x = 0;

    const parts = [{ mesh: chain }];
    let half = 0;
    if (charms.length) {
      // el dije, centrado justo debajo de su punto de la cadena
      cb.makeEmpty();
      charms.forEach((m) => { m.geometry.computeBoundingBox(); cb.union(m.geometry.boundingBox); });
      const c = cb.getCenter(new THREE.Vector3());
      charms.forEach((m) => { m.geometry.translate(rest[0].x - c.x, 0, rest[0].z - c.z); parts.push({ mesh: m, anchor: 0 }); });
      half = (cb.max.z - cb.min.z) / 2;
    }
    super(new Rope(rest, { closed: true, damping: 0.982, iterations: 12, friction: 0.5 }), new Skin(rest, true, parts));
    if (charms.length) { this.rope.w[0] = 1 / 6; this.rope.rad[0] = Math.max(this.rope.rad[0], half); } // el dije pesa
    this.rest = rest;
    this.top = Math.round(N_CHAIN / 2);
    this.mode = null;
    this.pinPos = new Map();
    this.worn = this.settle(perimeter);
  }

  // Puesto en el maniquí: se suelta como un aro alrededor del cuello y se deja caer hasta que se acomoda.
  settle(perimeter) {
    const a = 0.062;
    let lo = 0.047, hi = 0.4;
    for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (ellipse(a, m) < perimeter) lo = m; else hi = m; }
    const b = lo, n = this.rope.n, arr = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const t = (2 * Math.PI * i) / n;
      arr.set([a * Math.sin(t), 0.27 - 0.015 * Math.cos(t), b * Math.cos(t)], i * 3); // la partícula 0 (dije) al frente
    }
    const rope = this.rope;
    rope.setAll(arr);
    rope.collide = (pos, k, r) => collideBust(pos, k, r, 0);
    for (let i = 0; i < 900; i++) rope.step(STEP);
    rope.prev.set(rope.pos);
    return Float32Array.from(rope.pos);
  }

  setup(M, { home, x }) {
    const rope = this.rope;
    if (home) {
      if (this.mode === 'worn') return;
      // de regreso en su lugar: se vuelve a poner en el cuello
      this.mode = 'worn';
      rope.pins.clear();
      const arr = Float32Array.from(this.worn);
      for (let i = 0; i < rope.n; i++) arr[i * 3] += x;
      rope.setAll(arr);
      rope.collide = (pos, k, r) => collideBust(pos, k, r, x);
      this.asleep = false;
      return;
    }
    // fuera del maniquí: cuelga de su curva de arriba, centrada en el eje de giro (gira sobre su propio eje)
    if (this.mode !== 'hang') {
      this.mode = 'hang';
      rope.collide = null;
      this.pinPos.clear();
      for (let d = -PIN_ARC; d <= PIN_ARC; d++) {
        const i = (this.top + d + rope.n) % rope.n;
        this.pinPos.set(i, new THREE.Vector3().fromArray(rope.pos, i * 3));
      }
    }
    const c = new THREE.Vector3(), before = new THREE.Vector3();
    for (const [i, p] of this.pinPos) {
      before.add(p);
      _v.copy(this.rest[i]).applyMatrix4(M);
      p.lerp(_v, 0.18); // se levanta del cuello poco a poco
      c.add(p);
      rope.pins.set(i, [p.x, p.y, p.z]);
    }
    // igual que el cinto: casi todo el traslado se lleva la cadena entera, solo un poco se queda atrás
    c.sub(before).multiplyScalar(CARRY / this.pinPos.size);
    rope.carry(c.x, c.y, c.z);
    this.asleep = false;
  }

  poke() { super.poke((i) => (i === 0 ? [0.08, 0, 0.04] : null)); }
}

export function beltRig(meshes, length) {
  return new BeltRig(meshes, length);
}

// null si el modelo no parece una cadena cerrada (entonces se queda rígido)
export function necklaceRig(meshes, opts) {
  try { return new NecklaceRig(meshes, opts); } catch { return null; }
}

