/* La cuenta de otros negocios en el mismo local de la Plaza del Reloj (120 m², 800 € al mes), con el simulador de negocios.
 * Escribe docs/tienda/js/negocios.js.
 *
 *   node scripts/tienda_negocios.js
 */
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const DOCS = path.join(__dirname, "..", "docs"), SALIDA = path.join(DOCS, "tienda", "js", "negocios.js");
const D = JSON.parse(fs.readFileSync(path.join(DOCS, "data.json"), "utf8")), caja = {window: {}};
vm.runInNewContext(fs.readFileSync(path.join(DOCS, "avanzado.js"), "utf8"), caja);
const AV = [caja, caja.window].flatMap(o => Object.values(o)).find(v => v && v.captacion);
const M = require(path.join(DOCS, "motor.js")).crear(D, AV), loc = M.lugarDeCalle("Plaza del Reloj"), red = (v, d = 0) => Math.round(v * 10 ** d) / 10 ** d;
const IDS = ["gourmet", "cafeteria", "restaurante", "panaderia", "heladeria", "peluqueria", "farmacia", "moda", "libreria", "floristeria", "ceramica", "gimnasio"];
const v = IDS.map(id => {
  const t = M.tipoDe(id), p = {...M.parametros(t, true), m2: 120, rentOverride: 800 / 120}, c = M.cuenta(t, p, loc), h = M.horario(t, loc, "wd"), ab = h.vals.map((x, i) => h.abierto[i] ? x : 0), s = ab.reduce((a, b) => a + b, 0) || 1;
  return {id, n: t.nombre, vende: red(c.ingresos), queda: red(c.p50), malo: red(c.p10), bueno: red(c.p90), riesgo: red(c.prob, 3), gente: c.gente, clientes: red(c.clientes, 1), ticket: p.ticket, margen: red(p.margin, 3), personal: red(c.personal), abrir: red(c.inversion), vivos5: red(M.vivosA5(t, p, c), 3), abre: p.abre, cierra: p.cierra, dias: t.dias, horas: ab.map(x => red(x / s, 4)), media: t.real && t.real.ventas_local ? red(t.real.ventas_local / 12) : null, nota: t.nota};
});
fs.writeFileSync(SALIDA, "// Lo escribe scripts/tienda_negocios.js con el simulador de negocios. No se toca a mano.\n(function (r, v) { if (typeof module === \"object\" && module.exports) module.exports = v; else r.TIENDA_NEGOCIOS = v; })(typeof self !== \"undefined\" ? self : this, " + JSON.stringify({generado: D.meta.generado, lista: v}) + ");\n");
for (const x of v) console.log(x.id.padEnd(12), x.vende, x.queda, x.riesgo, x.clientes, x.abrir, x.vivos5, x.abre + "-" + x.cierra, x.gente, x.nota);
