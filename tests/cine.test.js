// El aspecto de cine: que los efectos se quitan en orden y por separado, que la curva del cielo se deshace bien y que el paquete de three trae lo que se usa.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const J = f => path.join(__dirname, "../docs/tienda", f), C = require(J("js/cine.js")), lee = f => fs.readFileSync(J(f), "utf8");

test("al quitar calidad se va primero el reflejo, luego la sombra y al final el brillo", () => {
  const suma = n => { const e = C.efectos(n); return [e.espejo, e.ao, e.brillo]; };
  assert.deepStrictEqual(suma(3), [1, 1, 1]); assert.deepStrictEqual(suma(2), [0, 1, 1]); assert.deepStrictEqual(suma(1), [0, 0, 1]); assert.deepStrictEqual(suma(0), [0, 0, 0]);
  for (const n of [-4, 0, 9]) assert.equal(C.efectos(n).color, 1);
});
test("cada efecto se apaga sin tocar los demás", () => {
  for (const k of ["ao", "brillo", "bruma", "color", "espejo"]) { const e = C.efectos(3, {[k]: 0}); for (const q in e) assert.equal(e[q], q === k ? 0 : 1); }
  assert.deepStrictEqual(Object.keys(C.efectos(3, {otra: 1})).sort(), ["ao", "bruma", "brillo", "color", "espejo"].sort());
});
test("la curva de color y su contraria se anulan: el cielo sale del color elegido", () => {
  const ms = [...C.CURVA.matchAll(/mat3\(([^()]+)\)/g)].map(m => m[1].split(",").map(Number)); assert.equal(ms.length, 4); const [In, Out, OutI, InI] = ms, por = (m, c) => [0, 1, 2].map(i => m[i] * c[0] + m[i + 3] * c[1] + m[i + 6] * c[2]);
  const ida = (c, e) => por(Out, por(In, c.map(v => v * e / .6)).map(v => (v * (v + .0245786) - .000090537) / (v * (.983729 * v + .432951) + .238081)));
  const vuelta = (c, e) => por(InI, por(OutI, c).map(v => { const a = 1 - .983729 * v, b = .0245786 - .432951 * v; return (-b + Math.sqrt(b * b + 4 * a * (.000090537 + .238081 * v))) / (2 * a); })).map(v => v * .6 / e);
  for (const e of [.92, 1.34]) for (const c of [[.03, .18, .55], [.65, .75, .81], [.9, .36, .12], [.01, .015, .05]]) ida(vuelta(c, e), e).forEach((v, i) => assert.ok(Math.abs(v - c[i]) < .004, `${c} → ${v}`));
});
test("three trae todo lo que se le pide, también lo que eligen los móviles", () => {
  const THREE = new Function(lee("js/three.js") + ";return THREE")(), pide = new Set(); for (const f of fs.readdirSync(J("js")).filter(f => f.endsWith(".js") && !/^(three|talavera)\.js$/.test(f))) for (const m of lee("js/" + f).matchAll(/\b(?:G|THREE)\.([A-Z][A-Za-z0-9]{3,})/g)) pide.add(m[1]);
  assert.ok(pide.size > 50); assert.ok(pide.has("PCFShadowMap")); const falta = [...pide].filter(k => !(k in THREE)); assert.deepStrictEqual(falta, []);
});
test("cine.js se carga antes que quien lo usa", () => {
  const o = [...lee("index.html").matchAll(/src="js\/([^"]+)"/g)].map(m => m[1]), i = o.indexOf("cine.js"); assert.ok(i > o.indexOf("three.js")); for (const f of ["plazareal.js", "talavera3d.js", "ciudad3d.js", "escena.js"]) assert.ok(i < o.indexOf(f), f);
});
