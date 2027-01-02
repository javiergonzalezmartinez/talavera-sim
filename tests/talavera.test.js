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
  for (const v of T.vias) { assert.ok(v.k >= 0 && v.k <= 9); if (v.y) for (const y of v.y) assert.ok(y > -6 && y < 260); }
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
test("las fotos están y no pesan de más", () => { for (const [f, m] of [["cerca.webp", 1.6e6], ["cerca-m.webp", 9e5], ["centro.webp", 2.6e6], ["centro-m.webp", 1e6], ["arca.webp", 9e5], ["arca-m.webp", 3e5], ["lejos.jpg", 4e5], ["urbano.jpg", 2e5]]) { const n = fs.statSync(J(`img/talavera-${f}`)).size; assert.ok(n > 20000 && n < m, `${f}: ${n}`); } assert.ok(fs.statSync(J("js/talavera.js")).size < 1.1e6); });
test("la Ronda del Cañillo: casas bajas y no torres, calzada de dos carriles y acera", () => {
  const r = T.vias.filter(v => v.n === "Ronda del Cañillo"); assert.ok(r.length > 3);
  const casas = T.casas.filter(c => c.x > -40 && c.x < 420 && c.z > -410 && c.z < -290); assert.ok(casas.length > 5); assert.ok(casas.every(c => c.n <= 7), "sin torres junto al río");
  for (const v of r) { const m = T.corte(v).m; assert.ok(m > 2.5 && m < 5.5, `media calzada ${m}`); }
});
test("calles: sentido único, arena, aceras y murallas", () => {
  assert.ok(T.vias.filter(v => v.uno).length > 500); assert.ok(T.vias.filter(v => v.clara).length > 300);
  for (const v of T.vias) { const c = T.corte(v); for (const q of [0, 1]) { assert.ok(c.ace[q] >= 0 && c.ace[q] < 25); assert.ok(c.apa[q] >= 0 && c.apa[q] < 4); } }
  assert.ok(T.muros.length > 2000); for (const k of [1, 2, 3, 4, 6]) assert.ok(T.muros.some(m => m.k === k), `muro ${k}`);
});
test("los faldones quedan dentro de la planta", () => { const r = X.faldon([0, 0, 20, 0, 20, 12, 0, 12], 1, 3); assert.ok(r && r.d === 3); for (let i = 0; i < 8; i += 2) assert.ok(r.q[i] >= 3 && r.q[i] <= 17 && r.q[i + 1] >= 3 && r.q[i + 1] <= 9); });
test("el vuelo guiado no atraviesa ni edificios ni cerros", () => {
  const V = JSON.parse(/const VUELO = (\[\[.*?\]\]);/.exec(fs.readFileSync(J("js/escena.js"), "utf8"))[1]), cr = (a, b, c, d, t) => .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t), mal = [];
  for (let k = 0; k < V.length - 1; k += .02) { const i = Math.floor(k), t = k - i, P = j => V[Math.max(0, Math.min(V.length - 1, j))], [x, y, z] = [0, 1, 2].map(n => cr(P(i - 1)[n], P(i)[n], P(i + 1)[n], P(i + 2)[n], t)); const c = T.casa(x, z); if (y < T.alto(x, z) + 8 || c && y < c.y + c.h + 3) mal.push([k.toFixed(2), x | 0, y | 0, z | 0]); }
  assert.deepEqual(mal, []);
});

test("los negocios: los de verdad, en su sitio, y ninguno repetido ni inventado", () => {
  const N = require(J("js/comercios.js")), E = ["portal", "taller", "regalos", "moda", "zapatos", "farmacia", "bar", "optica", "libros", "oficina", "joyeria", "ultramarinos", "peluqueria", "telefonos", "panaderia", "flores", "ceramica"], de = n => N.LISTA.find(c => c.n === n);
  for (const c of N.TODO) { assert.ok(c.n && E.includes(c.e), c.n); if (c.e !== "portal") assert.ok(/^#[0-9a-f]{6}$/.test(c.f) && /^#[0-9a-f]{6}$/.test(c.t), c.n); }
  assert.equal(new Set(N.TODO.map(c => c.n + c.p)).size, N.TODO.length);
  const plaza = N.TODO.filter(c => Math.hypot(c.p[0], c.p[1] + 14) < 27); assert.ok(plaza.some(c => c.n === "JOYERÍA ISABEL")); assert.ok(!plaza.some(c => c.e === "farmacia"), "la farmacia está en la Corredera, no en la plaza"); assert.equal(de("FARMACIA").dir, "Corredera del Cristo, 7");
  const ronda = N.LISTA.filter(c => /Cañillo, 33/.test(c.dir)).map(c => c.n); assert.deepEqual(ronda, ["CIAGAR · NEUMÁTICOS", "REALE SEGUROS", "33"]);
  assert.ok(N.repe("Reale Seguros", -331, -330)); assert.ok(N.repe("Farmacia Ldo José Ramón", -330, -330)); assert.ok(!N.repe("Carpintería Inventada", 900, 900));
});
test("las torres de la Ronda del Cañillo se levantan y sus bajos no", () => {
  const c = T.casas.filter(c => c.x > -396 && c.x < -314 && c.z > -336 && c.z < -270); assert.ok(c.some(c => c.n >= 12), "las dos torres"); assert.ok(c.some(c => c.n <= 3), "los bajos");
});
test("el mapa grande encuentra calles, sitios y negocios, aunque se escriban sin tildes o con número", () => {
  const M = require(J("js/mapa.js")), l = M.indice(T, [{n: "El Corte Inglés", x: -500, z: -94}]), q = s => M.busca(l, s).map(o => o.n);
  assert.match(q("ronda del canillo 33")[0], /Ronda del Cañillo/); assert.equal(q("corte ingles")[0], "El Corte Inglés"); assert.ok(q("mercadona").length > 0);
  assert.deepEqual(q("zzzzz"), []); assert.deepEqual(q("a"), []); assert.ok(l.length > 1500); for (const o of l) assert.ok(Number.isFinite(o.x) && Number.isFinite(o.z), o.n);
});
test("quien vuela sabe lo alto que es cada tejado, y quien llega andando aparece en la acera", () => {
  const c = T.casas.find(c => c.t === 0 && X.dentro(c.p, c.x, c.z)); assert.ok(T.techo(c.x, c.z, .1) >= c.y + c.h - 1e-6);
  const vs = T.vias.filter(v => v.k === 3 && v.l > 60 && !v.y && T.urbano(v.p[2], v.p[3])).slice(0, 300); let hay = 0; for (const v of vs) { const i = v.s.length >> 1, x = (v.p[i * 2] + v.p[i * 2 - 2]) / 2, z = (v.p[i * 2 + 1] + v.p[i * 2 - 1]) / 2; assert.ok(T.calzada(x, z)); assert.ok(!T.patio(x, z)); const a = T.acera(x, z); if (!a) continue; hay++; assert.ok(!T.calzada(a[0], a[1]) && !T.choca(a[0], a[1], .4)); }
  assert.ok(vs.length > 100 && hay / vs.length > .8, `${hay} de ${vs.length}`);
});

test("se llega andando hasta Prado del Arca y más allá", () => {
  const calles = T.vias.filter(v => v.n && Math.hypot(v.p[0] + 5020, v.p[1] - 1290) < 600), e = T.delante(-5020, 1330, 45); assert.ok(calles.length > 30); assert.ok(!T.choca(e[0], e[1], .3, 0));
  for (const v of calles) for (let i = 1; i < v.s.length - 1; i++) assert.ok(!T.choca(v.p[i * 2], v.p[i * 2 + 1], .2, v.y ? v.y[i] : undefined), `${v.n}: calzada cortada`);
});
test("los sentidos únicos dejan llegar a todas partes: la red de calles no tiene ratoneras", () => {
  const va = new Map(), viene = new Map(), k = (v, i) => Math.round(v.p[i * 2] * 2) + "," + Math.round(v.p[i * 2 + 1] * 2), une = (m, a, b) => { if (!m.has(a)) m.set(a, []); m.get(a).push(b); };
  for (const v of T.vias) if (v.k >= 2 && v.k <= 7) for (let i = 1; i < v.s.length; i++) { const a = k(v, i - 1), b = k(v, i); une(va, a, b); une(viene, b, a); if (!v.uno) { une(va, b, a); une(viene, a, b); } }
  const anda = m => { const v0 = T.vias.filter(v => v.n === "Avenida de Pío XII" && v.k >= 2)[0], ya = new Set([k(v0, 0)]), cola = [...ya]; while (cola.length) for (const q of m.get(cola.pop()) || []) if (!ya.has(q)) { ya.add(q); cola.push(q); } return ya; };
  const a = anda(va), b = anda(viene), todos = new Set([...va.keys(), ...viene.keys()]), buenos = [...a].filter(q => b.has(q)).length; assert.ok(buenos / todos.size > .88, `${buenos} de ${todos.size}`);
});
test("la plaza de toros y los patios están abiertos, y las pistas llevan el color de la foto", () => {
  const O = require(J("js/ciudad.js")).edificios, hueco = O.some(e => { const p = []; let x = 0, z = 0; for (let i = 0; i < e[0].length; i += 2) { x += e[0][i]; z += e[0][i + 1]; p.push(x / 10, z / 10); } return X.dentro(p, -783, -420) && !X.dentro(p, -738, -423); }); assert.ok(hueco, "el ruedo no está techado");
  assert.ok(!T.casa(-978, 52), "el césped del estadio no está techado"); for (const c of ["azul", "rojo", "verde", "duro"]) assert.ok(T.manchas.some(m => m.k === 2 && m.n === c), c);
  const lago = T.agua.filter(a => a.k === 1 && Math.abs(X.area(a.r[0])) > 2000); let dentro = 0; for (let i = 0; i < T.arboles.length; i += 3) for (const a of lago) if (X.dentro(a.r[0], T.arboles[i], T.arboles[i + 1]) && !a.r.slice(1).some(r => X.dentro(r, T.arboles[i], T.arboles[i + 1]))) dentro++; assert.ok(lago.length && dentro < 60, `${dentro} árboles en los lagos`);
});
test("el menú: primero tu negocio, y el mapa en su desplegable", () => {
  const h = fs.readFileSync(J("index.html"), "utf8"), nav = h.slice(h.indexOf('<nav id="nav"'), h.indexOf("</nav>")), va = [...nav.matchAll(/href="#(\w+)"/g)].map(m => m[1]); assert.deepEqual(va.slice(0, 3), ["local", "negocios", "tienda"]); for (const s of ["dia", "genero", "cuentas", "decide", "juega", "disena", "fuentes"]) assert.ok(va.includes(s), s);
  const mas = fs.readFileSync(J("js/mas.js"), "utf8"); for (const [, id] of nav.matchAll(/data-ir="([^"]+)"/g)) assert.ok(id === "plaza" || mas.includes(`["${id}",`) || require(J("js/ciudad.js")).hitos[id], id);
});

test("las texturas del suelo están, pesan poco y citan su origen", () => { for (const f of ["asfalto", "losas", "hierba"]) { const b = fs.readFileSync(J(`img/suelo-${f}.webp`)); assert.ok(b.length > 1e4 && b.length < 9e4, f); } assert.match(fs.readFileSync(J("js/datos.js"), "utf8"), /Poly Haven, CC0/); });
