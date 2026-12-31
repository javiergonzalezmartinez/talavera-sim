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
