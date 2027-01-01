// Talavera entera: que los datos se abren, que las cuentas de alturas, choques y sitios responden y que nada se sale de madre.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const J = f => path.join(__dirname, "../docs/tienda", f), X = require(J("js/talavera3d.js")), D = require(J("js/talavera.js"));
let T; test.before(async () => { T = X.mundo(await X.lee(D)); });

test("trae la ciudad entera", () => {
  assert.ok(T.casas.length > 15000, `${T.casas.length} edificios`);
  assert.ok(T.vias.reduce((s, v) => s + v.l, 0) > 800000, "más de 800 km de calles, caminos y vías");
  assert.ok(T.arboles.length / 3 > 25000); assert.ok(T.negocios.length > 2500);
  const lejos = T.casas.filter(c => Math.hypot(c.x, c.z) > 3000).length; assert.ok(lejos > 3000, `${lejos} edificios a más de 3 km`);
});
test("los números son de este mundo", () => {
  for (const c of T.casas) { assert.ok(c.h > 1.5 && c.h < 75, `altura ${c.h}`); assert.ok(c.n >= 1 && c.n <= 20); assert.ok(c.p.length >= 6); assert.ok(Number.isFinite(c.y)); }
  for (const v of T.vias) { assert.ok(v.k >= 0 && v.k <= 8); if (v.y) for (const y of v.y) assert.ok(y > -6 && y < 260); }
  assert.ok(T.casas.filter(c => c.sabe).length > 9000, "más de la mitad con plantas conocidas");
});
test("el suelo: llano en el centro, cerros al sur y río por debajo", () => {
  assert.ok(Math.abs(T.alto(0, 0) + .12) < .05); assert.ok(Math.abs(T.alto(500, -300) + .12) < .05);
  let m = 0; for (let x = -4000; x < 4000; x += 200) for (let z = -5000; z < -2500; z += 200) m = Math.max(m, T.alto(x, z)); assert.ok(m > 25, `el cerro más alto al sur mide ${m}`);
  let rio = null; for (let f = 0; f < 1 && !rio; f += .02) rio = T.mojado(186 + 170 * f, -610 - 209 * f); assert.ok(rio && rio.k === 0 && rio.y < T.alto(0, 0) - 2, "el Tajo pasa por debajo del puente viejo");
});
test("no se atraviesan las casas ni se anda sobre el agua, pero sí por los puentes", () => {
  const c = T.casas.find(c => c.t === 0 && X.dentro(c.p, c.x, c.z)); assert.ok(T.choca(c.x, c.z, .3)); assert.ok(T.choca(20000, 0, .3));
  let secos = 0, bien = 0; for (const v of T.vias) if (v.y && v.k >= 4) v.pu.forEach((p, i) => { const x = v.p[i * 2], z = v.p[i * 2 + 1]; if (!p || !T.mojado(x, z) || Math.hypot(x, z) > X.TOPE) return; secos++; if (!T.choca(x, z, .2, v.y[i])) bien++; });
  assert.ok(secos > 10 && bien / secos > .9, `${bien} de ${secos}`);
});
test("los destinos del desplegable dejan en un sitio libre y cerca", () => {
  const s = fs.readFileSync(J("js/mas.js"), "utf8"), l = JSON.parse(s.match(/const LEJANOS = (\[\[.*?\]\]);/)[1]); assert.ok(l.length >= 15);
  for (const [, n, x, z, d] of l) { const e = T.delante(x, z, d); assert.ok(!T.choca(e[0], e[1], .28, 0), `${n}: sitio ocupado`); assert.ok(Math.hypot(e[0] - x, e[1] - z) < d + 170, `${n}: queda lejos`); }
});
test("las fotos del satélite están y no pesan de más", () => { for (const f of ["cerca", "lejos", "urbano"]) { const n = fs.statSync(J(`img/talavera-${f}.jpg`)).size; assert.ok(n > 20000 && n < 700000, `${f}: ${n}`); } assert.ok(fs.statSync(J("js/talavera.js")).size < 1.1e6); });
test("el vuelo guiado no atraviesa ni edificios ni cerros", () => {
  const V = JSON.parse(/const VUELO = (\[\[.*?\]\]);/.exec(fs.readFileSync(J("js/escena.js"), "utf8"))[1]), cr = (a, b, c, d, t) => .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t), mal = [];
  for (let k = 0; k < V.length - 1; k += .02) { const i = Math.floor(k), t = k - i, P = j => V[Math.max(0, Math.min(V.length - 1, j))], [x, y, z] = [0, 1, 2].map(n => cr(P(i - 1)[n], P(i)[n], P(i + 1)[n], P(i + 2)[n], t)); const c = T.casa(x, z); if (y < T.alto(x, z) + 8 || c && y < c.y + c.h + 3) mal.push([k.toFixed(2), x | 0, y | 0, z | 0]); }
  assert.deepEqual(mal, []);
});
