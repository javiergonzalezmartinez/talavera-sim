// El brazo de la cámara: nunca deja una pared entre la cámara y lo que se mira.
const test = require("node:test"), assert = require("node:assert"), path = require("node:path");
const J = f => path.join(__dirname, "../docs/tienda/js", f), B = require(J("brazo.js")), X = require(J("talavera3d.js")), D = require(J("talavera.js"));
const muro = (x0, x1, alto) => (x, y, z, r) => x > x0 - r && x < x1 + r && y < alto;

test("sin nada en medio, la cámara se queda donde se quiere", () => { assert.equal(B.largo(() => false, [0, 1, 0], [1, 0, 0], 12), 12); });
test("con una pared, se queda delante", () => { const l = B.largo(muro(5, 9, 10), [0, 1, 0], [1, 0, 0], 20); assert.ok(l > 3.5 && l < 4.5, l); });
test("por encima del tejado, pasa", () => { const c = Math.SQRT1_2; assert.equal(B.largo(muro(5, 9, 3), [0, 1, 0], [c, c, 0], 20), 20); });
test("si se mira un tejado desde arriba, sale del edificio y no se queda dentro", () => { const l = B.largo(muro(-5, 5, 10), [0, 1, 0], [0, 1, 0], 4); assert.ok(l > 9, l); });
test("pegado a una pared se puede mirar hacia fuera, pero no cruzarla", () => { const ll = muro(.3, 4, 10); assert.equal(B.largo(ll, [0, 1, 0], [-1, 0, 0], 10), 10); assert.ok(B.largo(ll, [0, 1, 0], [1, 0, 0], 10) < .5); });
test("en Talavera, 3.000 cámaras al azar y ninguna acaba en un edificio", async () => {
  const T = X.mundo(await X.lee(D)); let s = 5, mal = 0, cortas = 0, n = 0; const q = () => (s = s * 16807 % 2147483647) / 2147483647, lleno = (x, y, z, r) => T.macizo(x, y, z, r);
  while (n < 3000) { const v = T.vias[Math.floor(q() * T.vias.length)]; if (v.k < 2 || v.k > 4 || v.y) continue; const o = [v.p[0], T.alto(v.p[0], v.p[1]) + 1.6, v.p[1]]; if (lleno(...o, .05)) continue; n++; const a = q() * 6.283, f = q() * 1.2, d = [Math.cos(a) * Math.cos(f), Math.sin(f), Math.sin(a) * Math.cos(f)], l = B.largo(lleno, o, d, 40); if (l < 39) cortas++; for (let k = 0; k <= l; k += .1) if (T.macizo(o[0] + d[0] * k, o[1] + d[1] * k, o[2] + d[2] * k, 0)) { mal++; break; } }
  assert.equal(mal, 0); assert.ok(cortas > 300, `${cortas} se han tenido que acercar`);
});
