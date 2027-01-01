// La tienda en 3D (docs/tienda): que las cuentas cuadren, que nadie se quede dentro y que siga ajustada al simulador.
// Uso: node --test tests/tienda.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const JS = "../docs/tienda/js/";
const T = require(JS + "datos.js"), P = require(JS + "plaza.js"), R = require(JS + "resultados.js"), M = require(JS + "motor.js");

function hasta(clave, cfg = {}) {
  const e = M.abre(cfg), n = M.indice(clave);
  while (e.n < n) M.dia(e);
  return [e, M.dia(e, {detalle: true})];
}
const suma = v => v.reduce((a, b) => a + b, 0);
const cerca = (a, b, m, t) => assert.ok(Math.abs(a - b) <= m, `${t}: ${a} frente a ${b}`);
const ANO = M.ano({});

test("con la misma semilla sale exactamente el mismo día", () => {
  const [, a] = hasta("02-10"), [, b] = hasta("02-10"), [, c] = hasta("02-10", {semilla: 99});
  assert.equal(JSON.stringify(a), JSON.stringify(b));
  assert.notEqual(JSON.stringify(a.tickets), JSON.stringify(c.tickets));
});

test("un sábado: todos los clientes salen, el personal se va y los tiques suman las ventas", () => {
  const [e, d] = hasta("04-24");
  const gente = d.clientes.filter(c => c.tipo !== "proveedor");
  assert.ok(gente.length > 20);
  for (const c of d.clientes) assert.equal(c.pista.at(-1)[3], "fin", c.nombre + " no sale");
  for (const p of d.personal) assert.ok(p.pista.at(-1)[0] < 23.5 * 3600, p.nombre + " no acaba");
  for (const k of d.tickets) cerca(suma(k.lineas.map(l => l.pvp)), k.bruto, 0.02, "tique");
  cerca(suma(d.tickets.map(k => k.bruto)), d.r.ventas + d.r.iva, 0.05 * d.tickets.length, "caja del día");
  for (const a of T.ARTICULOS) {
    const s = e.stock[a.i];
    assert.ok(M.enSala(s) >= 0 && M.enAlm(s) >= 0 && (s.g ?? 0) >= -1e-6, "existencias negativas de " + a.n);
  }
});

test("las pistas van hacia delante en el tiempo", () => {
  const [, d] = hasta("12-23");
  for (const c of d.clientes.concat(d.personal)) for (let i = 1; i < c.pista.length; i++) assert.ok(c.pista[i][0] >= c.pista[i - 1][0], c.nombre);
});

test("los domingos no se vende, salvo que se elija abrir", () => {
  assert.equal(hasta("04-25")[1].tickets.length, 0);
  assert.ok(hasta("04-25", {domingo: true})[1].tickets.length > 5);
});

test("la cuenta del año cuadra línea a línea y mes a mes", () => {
  const t = ANO.total;
  cerca(t.ventas, t.tienda + t.barra + t.catas + t.cestas, 1, "ventas");
  cerca(t.queda, t.ventas - t.coste - t.merma - t.probar - t.robo - t.personal - t.alquiler - t.luz - t.comision - t.portes - t.fijos - t.roturas - t.cuota, 1, "lo que queda");
  cerca(suma(ANO.meses.map(m => m.queda)), t.queda, 1, "suma de los meses");
  // Las catas y las cestas se cobran aparte, por transferencia.
  cerca(t.efectivo + t.tarjeta, (t.tienda + t.barra) * (t.iva / t.ventas + 1), 0.01 * t.ventas, "cobros");
});

test("las cifras guardadas son las que da el motor", () => {
  cerca(suma(R.meses.map(m => m.queda)), ANO.total.queda, 5, "repetir scripts/tienda_ajuste.js");
});

test("abierta de 10 a 22 vende lo que calcula el simulador de negocios", () => {
  const largo = {horario: {lv: [[10, 22]], s: [[10, 22]]}, agosto: false, empleados: 2, media: 1, catas: 0, cestas: 0, pedido: "prevision"};
  const a = M.ano(largo), abiertos = a.serie.filter(s => s[2] > 0).length;
  const v = (a.total.tienda + a.total.barra) / abiertos * 300, meta = P.cuenta.demanda * 12;
  cerca(v, meta, 0.03 * meta, "ventas a jornada completa");
});

test("plaza.js sigue diciendo lo mismo que el simulador", () => {
  const MOTOR = require("../docs/motor.js");
  const carga = f => { const t = fs.readFileSync(path.join(__dirname, "..", "docs", f), "utf8"); return JSON.parse(t.slice(t.indexOf("=") + 1).trim().replace(/;$/, "")); };
  const m = MOTOR.crear(carga("data.js"), carga("avanzado.js")), t = m.tipoDe("gourmet");
  const c = m.cuenta(t, {...m.parametros(t, true), m2: 120, rentOverride: 800 / 120}, m.lugarDeCalle("Plaza del Reloj"));
  cerca(c.ingresos, P.cuenta.ingresos, 1, "repetir scripts/tienda_plaza.js");
});

// ------------------------------------------------------------ la plaza
const PL = require(JS + "plano.js");
const dentro = (p, x, z) => { let r = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > z) !== (p[j][1] > z) && x < (p[j][0] - p[i][0]) * (z - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) r = !r; return r; };

test("la tienda cabe en su edificio y su fachada da a la plaza", () => {
  const casa = PL.edificios.find(e => e.dir.includes("Calle Cereria 2"));
  for (const [x, z] of [[.3, .6], [7.7, .6], [4, 7]]) assert.ok(dentro(casa.p, x, z), `(${x}, ${z}) está dentro`);
  for (const [x, z] of [[1, -1], [4, -3], [7, -1]]) assert.ok(!PL.edificios.some(e => dentro(e.p, x, z)), `(${x}, ${z}) está en la calle`);
});

test("el plano trae lo que se enseña como real", () => {
  assert.equal(PL.arboles.length, 5);
  assert.equal(PL.setos.length, 3);
  assert.equal(PL.edificios.length, 111);
  assert.ok(PL.edificios.some(e => e.dir.some(d => /Plaza Reloj 12$/.test(d))));
  assert.ok(T.SUPUESTOS.some(s => s.includes("111 edificios")) && T.FUENTES.some(f => f[2].includes("111 edificios")));
});

test("la gente y los coches van por la calle, no por dentro de las casas ni de los setos", () => {
  global.self = globalThis; require("node:vm").runInThisContext(fs.readFileSync(path.join(__dirname, JS, "three.js"), "utf8")); global.TIENDA_PLANO = PL; global.TIENDA_MOTOR = M;
  require(JS + "plazareal.js"); const Z = global.TIENDA_PLAZA3D || globalThis.TIENDA_PLAZA3D;
  const malos = []; const mira = (q, x, z) => { if (PL.edificios.some(e => dentro(e.p, x, z)) || PL.setos.some(s => dentro(s, x, z))) malos.push(`${q}: ${x.toFixed(1)}, ${z.toFixed(1)}`); };
  for (const a of Z.FUERA) for (const b of Z.FUERA) if (a !== b) { const r = Z.ruta(a, b); assert.ok(r.l > 10); for (let s = 0; s < r.l; s += .5) for (const l of [-.55, .55]) { const [x, z] = Z.enRuta(r, s, l); mira(a + "-" + b, x, z); } }
  for (const [x, z] of Z.COCHES.p) mira("coches", x, z);
  assert.deepEqual([...new Set(malos)].slice(0, 12), []);
});

test("las campanas dan la hora y, en Nochevieja, cuatro cuartos y doce campanadas", () => {
  const S = require(JS + "sonido.js"), H = 3600;
  assert.equal(S.golpes(12 * H - 1, 12 * H + 60, false).length, 12);
  assert.equal(S.golpes(17 * H - 1, 17 * H + 60, false).length, 5);
  assert.equal(S.golpes(3 * H, 4 * H, false).length, 0, "de noche no suena");
  const g = S.golpes(24 * H - 30, 24 * H + 60, true); assert.equal(g.filter(x => x[0] >= 24 * H).length, 12); assert.equal(g.filter(x => x[0] < 24 * H).length, 8);
});

// ------------------------------------------------------------ mover los muebles, pedir a mano, la ciudad y los otros negocios
test("mover los muebles: lo imposible se rechaza y la tienda de siempre queda intacta", () => {
  assert.equal(M.repartoMal(""), null);
  assert.match(M.repartoMal("isla1:5.2,4"), /choca|cabe/);
  assert.match(M.repartoMal("isla1:4.4,2.3"), /No se llega|paso/);
  assert.match(M.repartoMal("vinos:0,8"), /choca|cabe/);
  const r = "vinos:0,6;aceites:0,1.3;conservas:0,3.3"; assert.equal(M.repartoMal(r), null);
  assert.equal(M.escribeReparto(M.leeReparto(r)), r);
  const a = M.abre({reparto: r}), d = [1, 2, 3, 4, 5, 6].map(() => M.dia(a).r.entran); assert.ok(d[1] > 0 && suma(d) > 100, d.join());
  const [, x] = hasta("02-10"), [, y] = hasta("02-10"); assert.equal(JSON.stringify(x.tickets), JSON.stringify(y.tickets));
  M.ponReparto(""); assert.deepEqual(T.LOCAL.muebles.vinos.cliente, [1.0, 3.2]);
});

test("pedir a mano: sin pedidos se vacía la tienda y con los que propone aguanta el año", () => {
  const corre = pide => { const e = M.abre({pedido: "mano", rampa: true}); while (e.n < 120) { if (pide) for (const p of M.propone(e)) if (p.imp >= p.min || p.rotos) M.encarga(e, p.prov, p.lineas); M.dia(e); } return e; };
  const con = corre(true), sin = corre(false), vacios = e => T.ARTICULOS.filter(a => a.pvp && a.fam !== "pan" && a.fam !== "barra" && M.hayDe(e, a) <= 0).length;
  assert.ok(vacios(sin) > 15 && vacios(con) < 8, `${vacios(sin)} y ${vacios(con)}`); assert.ok(con.fama > sin.fama);
  const e = M.abre({pedido: "mano"}), copia = JSON.parse(JSON.stringify(e, (k, v) => v instanceof Set ? {$set: [...v]} : v), (k, v) => v && v.$set ? new Set(v.$set) : v);
  for (let i = 0; i < 12; i++) assert.equal(JSON.stringify(M.dia(e).r), JSON.stringify(M.dia(copia).r), "la partida guardada sigue igual");
});

test("la ciudad: los destinos se pueden pisar y las procesiones no cruzan casas", () => {
  global.TIENDA_CIUDAD = require(JS + "ciudad.js"); global.TIENDA_NEGOCIOS = require(JS + "negocios.js"); for (const f of ["gente", "ciudad3d", "fiestas", "kits"]) require(JS + f + ".js");
  const C = globalThis.TIENDA_CIUDAD3D, F = globalThis.TIENDA_FIESTAS, Z = globalThis.TIENDA_PLAZA3D;
  assert.ok(C.EDI.length > 400 && C.hitos["Basílica Nuestra Señora del Prado"]);
  for (const n in C.hitos) { const [x, z] = C.delante(n); assert.ok(!C.choca(x, z, .28), n); }
  const p = C.PUENTES.find(b => /Catalina/.test(b.n)).p; for (let i = 1; i < p.length; i++) for (let k = 0; k <= 1; k += .1) { const x = p[i - 1][0] + (p[i][0] - p[i - 1][0]) * k, z = p[i - 1][1] + (p[i][1] - p[i - 1][1]) * k; if (Math.hypot(x, z) < 900) assert.ok(!C.choca(x, z, .28), `el puente se puede cruzar en ${x}, ${z}`); }
  for (const f of F.LISTA) { assert.ok(M.indice(f.clave) >= 0); if (!f.de) continue; const r = F.recorrido(f.de); for (let s = 0; s < r.l; s++) { const [x, z] = Z.enRuta(r, s); assert.ok(!PL.edificios.some(e => dentro(e.p, x, z)), f.id); } }
});

test("los otros negocios: cada uno tiene interior y la gourmet da lo mismo que en plaza.js", () => {
  const N = require(JS + "negocios.js").lista, K = globalThis.TIENDA_KITS.KITS; assert.equal(N.length, 12);
  for (const n of N) if (n.id !== "gourmet") { assert.ok(K[n.id], n.id); cerca(suma(n.horas), 1, .01, n.id); for (const [x, z] of K[n.id].c) assert.ok(x > 0 && x < 8 && z > .5 && z < 10.4, n.id); }
  const g = N.find(n => n.id === "gourmet"); cerca(g.vende, P.cuenta.ingresos, 1, "repetir scripts/tienda_negocios.js"); cerca(g.queda, P.cuenta.queda, 1, "repetir scripts/tienda_negocios.js");
});
