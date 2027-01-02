// Los negocios por dentro: que se pueda andar hasta cada sitio, que la cola quepa y que el día cuadre.
"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), path = require("node:path"), fs = require("node:fs"), JS = path.join(__dirname, "../docs/tienda/js/");
global.self = global; global.THREE = require("node:vm").runInThisContext(fs.readFileSync(JS + "three.js", "utf8") + "\n;THREE");
for (const f of ["datos", "plaza", "ajuste", "resultados", "motor", "plano", "comercios", "plazareal", "negocios", "jornada", "interior", "kits"]) { const m = require(JS + f + ".js"); if (f === "motor" && !global.TIENDA_MOTOR) global.TIENDA_MOTOR = m; if (f === "plano" && !global.TIENDA_PLANO) global.TIENDA_PLANO = m; if (f === "negocios" && !global.TIENDA_NEGOCIOS) global.TIENDA_NEGOCIOS = m; if (f === "jornada") global.TIENDA_JORNADA = m; }
const K = global.TIENDA_KITS, I = global.TIENDA_INTERIOR, J = global.TIENDA_JORNADA, N = global.TIENDA_NEGOCIOS, H = 3600;

test("cada negocio tiene su interior, y a cada sitio se llega sin atravesar muebles", () => {
  for (const id in K.KITS) { const k = K.KITS[id], m = I.MODO[id]; assert.ok(m, `falta el interior de ${id}`); assert.ok(J.ATIENDE[id], `falta a cuántos atiende una persona en ${id}`); assert.ok(I.LUZ[m.luz[0]], id);
    for (const m2 of [120, 70]) { const fondo = K.FONDO(m2), f = Math.max(.72, fondo / 10.4), pl = K.planta(K.encoge([...k.g(), ...m.mas()], f, fondo), fondo); assert.ok(!pl.choca(4, .6, .2), `${id}: un mueble tapa la puerta`); assert.ok(K.colas(pl).length >= 2, `${id} de ${m2} m²: no cabe la cola`);
      for (const [i, c] of [...k.c, ...k.p].entries()) { const z = i < k.c.length ? c[1] * f : Math.min(c[1] * f, fondo - .6); if (z > fondo - .35) continue; const p = K.camino(pl, [4, .6], [c[0], z]); let dentro = 0, l = 0;
        for (let j = 1; j < p.length; j++) { const d = Math.hypot(p[j][0] - p[j - 1][0], p[j][1] - p[j - 1][1]); l += d; for (let s = 0; s < d; s += .05) { const x = p[j - 1][0] + (p[j][0] - p[j - 1][0]) * s / d, w = p[j - 1][1] + (p[j][1] - p[j - 1][1]) * s / d; if (Math.hypot(x - c[0], w - z) > .6 && pl.ocupa(x, w)) dentro += .05; } }
        assert.ok(dentro < .3, `${id} de ${m2} m²: para ir al sitio ${i} se atraviesan ${dentro.toFixed(2)} m de muebles`); assert.ok(l < 24, `${id}: demasiada vuelta hasta el sitio ${i}`); } } }
});

test("un día: nadie ocupa el sitio de otro, nadie espera de más y las cuentas cuadran", () => {
  for (const n of N.lista) { if (!K.KITS[n.id]) continue; const k = K.KITS[n.id], turno = J.turnos(n.gente, n.horas, n.dias), v = J.dia({clientes: n.clientes, horas: n.horas, sitios: k.c.length, min: k.min, turno, tipo: n.id, ticket: n.ticket, semilla: 5});
    assert.ok(Math.abs(v.length - n.clientes) < 24, n.id); const por = {}; for (const x of v) if (x.va) (por[x.i] = por[x.i] || []).push(x); for (const l of Object.values(por)) for (let i = 1; i < l.length; i++) assert.ok(l[i].t + l[i].espera >= l[i - 1].t + l[i - 1].espera + l[i - 1].est, `${n.id}: dos en el mismo sitio`);
    for (const x of v) assert.ok(x.espera >= 0 && x.espera <= 21 * 60 && n.horas[Math.floor(x.t / H)] > 0, n.id); const s = J.resumen(v, 1e9); assert.equal(s.atendidos + s.perdidos, v.length); assert.ok(Math.abs(s.cobrado - v.filter(x => x.va).reduce((a, x) => a + x.gasto, 0)) < 1e-6); let ant = 0; for (let h = 8; h < 30; h++) { const c = J.resumen(v, h * H).cobrado; assert.ok(c >= ant); ant = c; } }
});

test("con más gente se pierden menos clientes, y los turnos gastan las horas que hay", () => {
  const n = N.lista.find(x => x.id === "farmacia"), k = K.KITS.farmacia; let ant = 1e9; for (const g of [1, 2, 3, 5]) { const t = J.turnos(g, n.horas, n.dias), r = J.media({clientes: n.clientes, horas: n.horas, sitios: k.c.length, min: k.min, turno: t, tipo: "farmacia", ticket: n.ticket}); assert.ok(r.perdidos <= ant + .5, `${g} personas: ${r.perdidos}`); ant = r.perdidos; const ab = n.horas.filter(x => x > 0).length; assert.equal(t.reduce((a, b) => a + b, 0), Math.max(ab, Math.round(g * 1780 / (n.dias * 12)))); assert.ok(t.every((x, h) => n.horas[h] > 0 ? x >= 1 : x === 0)); }
});

test("la página carga lo de dentro antes que los negocios, y se puede pasar de un modo a otro", () => {
  const h = fs.readFileSync(path.join(JS, "../index.html"), "utf8"), i = f => h.indexOf(`js/${f}.js"`); assert.ok(i("jornada") > 0 && i("jornada") < i("kits") && i("interior") < i("kits") && i("plazareal") < i("interior")); const a = fs.readFileSync(JS + "app.js", "utf8"); for (const t of ["Solo dentro", "Ver la calle", "Andar dentro"]) assert.ok(a.includes(t), t);
});

test("en la plaza, nadie anda por la línea de los coches salvo para cruzar", () => {
  const Z = global.TIENDA_PLAZA3D, C = Z.COCHES.p, lejos = (x, z) => Math.min(...C.slice(1).map((b, i) => { const a = C[i], l = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2, k = Math.max(0, Math.min(1, ((x - a[0]) * (b[0] - a[0]) + (z - a[1]) * (b[1] - a[1])) / l)); return Math.hypot(a[0] + (b[0] - a[0]) * k - x, a[1] + (b[1] - a[1]) * k - z); }));
  for (const a of Z.FUERA) for (const b of Z.FUERA) { if (a === b) continue; const r = Z.ruta(a, b); assert.ok(r.l > 10, a + b); let seguido = 0; for (let s = 0; s < r.l; s += .25) { const [x, z] = Z.enRuta(r, s); seguido = lejos(x, z) < 1.5 ? seguido + .25 : 0; assert.ok(seguido < 7, `${a} a ${b}: ${seguido} m por donde van los coches, en ${x.toFixed(0)}, ${z.toFixed(0)}`); } }
});
