// «Tu negocio»: el plan, las ventas cargadas, las preguntas, la clase, la ciudad y el PDF.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path"), vm = require("vm");
const DOCS = path.join(__dirname, "..", "docs") + "/", carga = f => { const s = {window: {}}; vm.runInNewContext(fs.readFileSync(DOCS + f, "utf8"), s); return s.window; };
const D = carga("data.js").DATA, AV = carga("avanzado.js").AVANZADO, MOTOR = require(DOCS + "motor.js"), TM = require(DOCS + "tienda/js/taller_motor.js"), E = require(DOCS + "tienda/js/escenarios.js");
const T = TM.crear(D, AV, MOTOR), m = T.m, suma = v => v.reduce((a, b) => a + b, 0), cerca = (a, b, e, t) => assert.ok(Math.abs(a - b) <= e, `${t || ""}: ${a} y ${b}`);
const bar = T.normal("cafeteria", "Calle Trinidad", 90, 900), gourmet = T.normal("gourmet", "Plaza del Reloj", 120, 800), moda = T.normal("moda", "Calle Trinidad");

test("tu local da lo mismo que el simulador de negocios, con los 23 tipos", () => {
  for (const t of D.catalogo) { const c = T.normal(t.id, "Calle Trinidad"), tipo = m.tipoDe(t.id), p = {...m.parametros(tipo, true), m2: c.m2, rentOverride: c.renta / c.m2}, k = m.cuenta(tipo, p, m.lugarDeCalle(c.calle)); cerca(T.cuenta(c).p50, k.p50, .01, t.id); }
  cerca(T.cuenta(gourmet).p50, require(DOCS + "tienda/js/plaza.js").cuenta.queda, 1, "la gourmet de la plaza");
});

test("el plan: el dinero cuadra mes a mes y el préstamo es el más pequeño que vale", () => {
  for (const c of [bar, gourmet, moda]) {
    const n = T.plan(c); let s = c.ahorros + n.pide - n.inversion, deuda = n.pide;
    for (const x of n.serie) { cerca(x.antes, x.ventas - x.compras - x.alquiler - x.personal - x.otros - x.cuota, .01, "el mes"); s += x.antes - x.interes - x.amortiza - c.retirada; deuda -= x.amortiza; cerca(x.saldo, s, .01, "el saldo"); cerca(x.deuda, deuda, .01, "la deuda"); }
    cerca(suma(n.anos.map(a => a.ventas)), suma(n.serie.map(x => x.ventas)), .01); cerca(n.inversion, suma(Object.values(n.inv)), .01);
    if (n.llega && n.pide) { assert.ok(n.min >= 0); assert.ok(T.plan({...c, prestamo: n.pide - 1000}).min < 0, "con 1.000 € menos no llega"); }
  }
  const x = T.plan({...gourmet, prestamo: 12000, interes: .06, plazo: 1}); cerca(x.cuota, 1032.80, .05, "cuota francesa"); cerca(x.serie[11].deuda, 0, .01, "devuelto en un año");
  const f = T.futuros(gourmet); assert.ok(f.mal.k.p50 < f.normal.k.p50 && f.normal.k.p50 < f.bien.k.p50); cerca(f.mal.k.personal, f.normal.k.personal, .01, "un mal año no despide a nadie");
  assert.equal(T.veredicto(T.futuros(T.normal("gimnasio", "Calle Trinidad"))).nivel, 0);
});

test("las ventas: lee los formatos de caja más comunes", () => {
  const casos = ["fecha;hora;tique;importe\n24/04/2026;10:05;1;1.234,50\n24/04/2026;11:00;2;3,20", "Date,Time,Total\n2026-04-24,10:05,1234.50\n2026-04-24,11:00,3.20", "\uFEFFFecha\tImporte total\r\n24-04-26 10:05\t1.234,50 €\r\n24-04-26 11:00\t3,20 €\r\n", "24/04/2026;10:05;1234,50\n24/04/2026;11:00;3,20"];
  for (const c of casos) { const v = T.leeVentas(c); assert.ok(!v.error, v.error + c); assert.equal(v.tiques.length, 2); cerca(suma(v.tiques.map(x => x.v)), 1237.7, .001); assert.equal(v.tiques[0].dia, "2026-04-24"); assert.equal(v.tiques[0].h, 10); }
  const l = T.leeVentas("fecha;ticket;importe\n01/02/2026;7;2,00\n01/02/2026;7;3,00\n31/02/2026;8;3,00\nTOTAL;;5,00"); assert.equal(l.tiques.length, 1, "dos líneas de un tique son un tique"); assert.equal(l.tiques[0].v, 5); assert.equal(l.malas, 2);
  for (const c of ["", "hola\nadios", "fecha;importe\nx;y"]) assert.ok(T.leeVentas(c).error);
});

test("las ventas: el ajuste recupera una tienda conocida y se comprueba con días que no ha visto", () => {
  for (const c of [bar, gourmet, moda]) { const v = T.leeVentas(T.ejemplo(c)), a = T.ajusta(c, v); assert.equal(v.malas, 0); assert.ok(a.encaja, c.tipo); cerca(T.cuenta(a.caso).ingresos / a.mes, 1, .001, "el simulador vende lo que vende la tienda"); assert.ok(a.prueba.dias > 30 && Math.abs(a.prueba.total) < .06 && a.prueba.diario < .2, JSON.stringify([a.prueba.total, a.prueba.diario])); cerca(suma(a.horas), suma(a.lista.map(x => x.v)), .5); assert.equal(a.semN[6], 0); }
  assert.ok(T.ajusta(bar, T.leeVentas("fecha;importe\n01/06/2026;100,00\n02/06/2026;100,00")).prueba === null);
});

test("las preguntas: entiende lo que se pide y el cambio va hacia donde debe", () => {
  const q = (s, c = moda) => T.pregunta(s, c), base = T.cuenta(moda);
  for (const [s, g] of [["¿y si cierro los lunes?", r => r.despues.ingresos < base.ingresos && r.despues.personal < base.personal], ["¿Y si abro los domingos?", r => r.despues.ingresos > base.ingresos && r.despues.personal > base.personal], ["subo los precios un 10 %", r => r.caso.precio === 1.1 && r.despues.ingresos < base.ingresos], ["bajar un 5 por ciento los precios", r => Math.abs(r.caso.precio - .95) < 1e-9], ["contrato a una persona más", r => r.caso.personal === moda.personal + 1], ["y si contrato a media jornada", r => r.caso.personal === moda.personal + .5], ["me bajan el alquiler 150 €", r => r.caso.renta === moda.renta - 150 && Math.abs(r.dif - 150) < 30], ["el alquiler sube a 1.500 euros", r => r.caso.renta === 1500], ["el alquiler baja un 10%", r => Math.abs(r.caso.renta - moda.renta * .9) < .01], ["cierro a las 20", r => r.caso.cierra === 20], ["abrir de 9 a 14", r => r.caso.abre === 9 && r.caso.cierra === 14], ["¿y si lo pongo en la plaza del reloj?", r => r.caso.calle === "Plaza del Reloj"], ["¿y si fuera una panadería?", r => r.caso.tipo === "panaderia"], ["cierro en agosto", r => r.dif < 0], ["vendo un 20% menos", r => Math.abs(r.despues.ingresos / base.ingresos - .8) < .001], ["cada cliente gasta 5 € más", r => r.caso.ticket === moda.ticket + 5 && r.dif > 0], ["un local de 60 m2", r => r.caso.m2 === 60], ["cierro los lunes y subo los precios un 3%", r => r.hecho.length === 2]]) { const r = q(s); assert.ok(r.entiendo, s); assert.ok(g(r), `${s}: ${r.hecho} ${r.dif}`); cerca(r.dif, r.despues.p50 - r.antes.p50, .01); }
  for (const s of ["¿cuánto gana un astronauta?", "hola", "¿qué tiempo hace?"]) assert.equal(q(s).entiendo, false, s);
  assert.match(q("¿y si cierro los domingos?").notas.join(), /ya cuentan como cerrados/);
});

test("la clase: las tiendas se quitan clientes entre ellas y ninguna sale de la nada", () => {
  const cs = [bar, {...bar, calle: "Plaza del Reloj"}, {...bar}], v = T.reparte(cs), solo = cs.map(c => T.reparte([c])[0]); v.forEach((x, i) => assert.ok(x < solo[i], "con rivales vende menos")); cerca(v[0], v[2], .01, "dos iguales venden igual");
  const t = m.tipoDe("cafeteria"); cerca(solo[0], m.ventasAno(t, {...m.parametros(t, true), m2: 90}, m.lugarDeCalle(bar.calle)).total, solo[0] * .001, "una sola es la cuenta de siempre");
  const g = T.reparteClase(cs), h = T.reparteClase([{...bar, personal: 4}, cs[1], cs[2]]); assert.ok(h[0] > g[0] * 1.2 && h[1] < g[1] * .97 && h[2] < g[2] * .97, "crecer le quita clientes a los demás"); cerca(g[0], g[2], .01);
  const r = T.ronda([bar, {...bar, anuncio: 600}, {...bar, precio: 1.2}], 1, [1e4, 1e4, 1e4]); cerca(suma(r.map(x => x.cuota_mercado)), 1, 1e-9); assert.ok(r[1].cuota_mercado > r[0].cuota_mercado && r[2].cuota_mercado < r[0].cuota_mercado); for (const x of r) cerca(x.caja, 1e4 + x.queda, .01);
});

test("abrir algo nuevo: lo que quita a los demás no pasa de lo que vende", () => {
  const o = T.abreOtro("super_proximidad", "Calle Corredera del Cristo", 12); assert.ok(o.lista.length > 50 && o.mapa <= o.vende * 1.001 && o.mapa > o.vende * .5); assert.ok(o.lista.every((x, i, a) => !i || x.v <= a[i - 1].v)); assert.equal(T.abreOtro("consultoria", "Calle Trinidad").lista.length, 0);
});

test("los seis cambios de la ciudad están completos y en calles que existen", () => {
  assert.equal(E.casos.length, 6); for (const n of E.calles) assert.ok(m.lugarDeCalle(n), n);
  for (const c of E.casos) { assert.equal(c.paso.length, E.calles.length); assert.equal(c.ventas.length, E.calles.length); assert.ok([...c.paso, ...c.ventas].every(x => x >= 0)); }
  const b = E.casos.find(c => c.id === "barrio"), s = E.casos.find(c => c.id === "super"); assert.ok(b.total.facturacion > 3 && Math.abs(s.total.facturacion) < 1, "con más vecinos se vende más; con otro supermercado, lo mismo repartido");
});

test("el PDF: está bien formado y guarda las tildes y el euro", () => {
  const p = TM.pdf(); p.pagina().texto("Peluquería (ñ) 1.200 €", 50, 60, {b: true}).linea([[10, 10], [50, 50]]); const y = p.parrafo("palabra ".repeat(60), 50, 90, 300); assert.ok(y > 130); p.pagina().caja(10, 10, 50, 50, "#1f3f8f"); const b = Buffer.from(p.bytes("Prueba")), t = b.toString("latin1");
  assert.ok(t.startsWith("%PDF-1.4") && t.endsWith("%%EOF")); assert.match(t, /\/Count 2/); assert.ok(t.includes("Peluquer\\355a \\(\\361\\) 1.200 \\200")); const x = +/startxref\n(\d+)/.exec(t)[1]; assert.equal(t.slice(x, x + 4), "xref");
  const pos = t.slice(x).split("\n").filter(l => / 00000 n/.test(l)).map(l => +l.slice(0, 10)); pos.forEach((q, i) => assert.ok(t.slice(q).startsWith(`${i + 1} 0 obj`))); for (const q of t.matchAll(/<<\/Length (\d+)>>\nstream\n([\s\S]*?)\nendstream/g)) assert.equal(q[2].length, +q[1]);
});

test("los 23 negocios tienen interior en 3D, también en un local pequeño", () => {
  const JS = DOCS + "tienda/js/"; global.THREE = require(JS + "three.js"); for (const f of ["datos", "plaza"]) require(JS + f + ".js");
  const src = fs.readFileSync(JS + "kits.js", "utf8"); for (const t of D.catalogo) if (t.id !== "gourmet") assert.match(src, new RegExp(`\\n    ${t.id}: \\{rotulo`), t.id);
});
