/* Saca del simulador de negocios lo que necesita la tienda de la Plaza del Reloj:
 * cuánta gente pasa a cada hora, a qué horas compra, qué cuenta le sale a una tienda gourmet allí y
 * quién hay alrededor. Escribe docs/tienda/js/plaza.js.
 *
 *   node scripts/tienda_plaza.js
 */
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const DOCS = path.join(__dirname, "..", "docs"), CALLE = "Plaza del Reloj", SALIDA = path.join(DOCS, "tienda", "js", "plaza.js");
const D = JSON.parse(fs.readFileSync(path.join(DOCS, "data.json"), "utf8"));
const caja = {window: {}};
vm.runInNewContext(fs.readFileSync(path.join(DOCS, "avanzado.js"), "utf8"), caja);
const AV = [caja, caja.window].flatMap(o => Object.values(o)).find(v => v && v.captacion);
const M = require(path.join(DOCS, "motor.js")).crear(D, AV);

const tipo = M.tipoDe("gourmet"), loc = M.lugarDeCalle(CALLE), red = (v, d = 0) => Math.round(v * 10 ** d) / 10 ** d;
// La cuenta del simulador de negocios con el local que se traspasa hoy en la plaza: 120 m² y 800 € de canon.
const p = {...M.parametros(tipo, true), m2: 120, rentOverride: 800 / 120}, c = M.cuenta(tipo, p, loc);

// Ganas de comprar comida a cada hora, igual que en motor.js: qué motivos de viaje acaban en una tienda.
const R = D.reparto, motivos = Object.keys(R.tasas), suma = v => v.reduce((a, b) => a + b, 0), horas = [...Array(24).keys()];
const ciudad = horas.map(h => suma(motivos.map(m => R.tasas[m] * R.horas[m][h])) / suma(motivos.map(m => R.tasas[m])) || 1);
const ganas = cat => {
  const suyos = motivos.map(m => [m, R.tasas[m] * ((R.pesos[m] || {})[cat] || 0)]).filter(x => x[1]), t = suma(suyos.map(x => x[1]));
  return horas.map(h => suma(suyos.map(([m, w]) => w * R.horas[m][h])) / t / ciudad[h]);
};
const paso = {}, clientes = {};
for (const dia of ["wd", "we", "su"]) {
  const v = M.horario(tipo, loc, dia).vals;
  paso[dia] = v.map(x => red(x));
  for (const [clave, cat] of [["tienda", "alimentacion_otros"], ["barra", "hosteleria"]]) {
    const g = ganas(cat), q = v.map((n, h) => n * g[h]), t = suma(q);
    (clientes[clave] ||= {})[dia] = q.map(n => red(n / t, 5));
  }
}
const cerca = D.biz.map(b => ({n: b.n, c: b.c, k: b.k, s: b.s, x: Math.round(b.x - loc.x), z: Math.round(b.y - loc.y)}))
  .filter(b => Math.hypot(b.x, b.z) < 75);
const calles = D.seg.filter(s => s[4] >= 0 && Math.hypot((s[0] + s[2]) / 2 - loc.x, (s[1] + s[3]) / 2 - loc.y) < 110)
  .map(s => [...s.slice(0, 4).map((v, i) => Math.round(v - (i % 2 ? loc.y : loc.x))), D.names[s[4]], Math.round(s[6])]);

const plaza = {
  generado: D.meta.generado, calle: CALLE, paso, clientes, meses: tipo.meses, vuelven: D.costes.vuelven.mixto,
  lluvia: D.meta.supuestos.weather_wet_factor,
  cuenta: {ingresos: red(c.ingresos), tienda: red(c.tienda), demanda: red(c.demanda), eventos: red(c.eventos), margen: p.margin, gente: c.gente,
           queda: red(c.p50), malo: red(c.p10), bueno: red(c.p90), riesgo: red(c.prob, 3), clientes: red(c.clientes, 1),
           dias: tipo.dias, sitio: red(c.sitio, 3), vivos5: red(M.vivosA5(tipo, p, c), 3)},
  ine: {ventas_local: tipo.real.ventas_local, compras_pct: tipo.real.compras_pct, ocupados: tipo.real.ocupados_local,
        supervivencia5: tipo.real.supervivencia[4], actividad: tipo.real.actividad},
  normas: {cuota_autonomo: D.costes.cuota_autonomo, tarifa_plana: D.costes.tarifa_plana, smi_mes: D.costes.smi_mes,
           coste_jornada: tipo.real.coste_jornada},
  rivales: M.rivalesDe(tipo).map(b => ({n: b.n, s: b.s, m: Math.round(Math.hypot(b.x - loc.x, b.y - loc.y))})).sort((a, b) => a.m - b.m).slice(0, 8),
  cerca, calles,
};
fs.writeFileSync(SALIDA, "// Lo escribe scripts/tienda_plaza.js con los datos del simulador de negocios. No se toca a mano.\n" +
  "(function (r, v) { if (typeof module === \"object\" && module.exports) module.exports = v; else r.TIENDA_PLAZA = v; })(" +
  "typeof self !== \"undefined\" ? self : this, " + JSON.stringify(plaza) + ");\n");
console.log(SALIDA, JSON.stringify(plaza.cuenta), fs.statSync(SALIDA).size);
