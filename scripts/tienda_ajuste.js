/* Ajusta la tienda de la Plaza del Reloj al simulador de negocios y deja hechas las cuentas largas.
 *
 * 1. Busca cuánta gente tiene que entrar (KT a la tienda, KB a la barra) para que, abierta de 10 a 22 y con
 *    personal de sobra, venda lo mismo que calcula docs/motor.js para una tienda gourmet en esa plaza.
 * 2. Con la gente fija, simula el año de la base, cada palanca y 200 años con los supuestos moviéndose a la vez.
 *
 *   node scripts/tienda_ajuste.js            # escribe ajuste.js y resultados.js en docs/tienda/js
 */
"use strict";
const {Worker, isMainThread, parentPort} = require("worker_threads"), os = require("os");
const fs = require("fs"), path = require("path"), JS = path.join(__dirname, "..", "docs", "tienda", "js");
const AJ = path.join(JS, "ajuste.js"), RE = path.join(JS, "resultados.js");
const umd = (nombre, v, de) => `// Lo escribe scripts/tienda_ajuste.js${de}. No se toca a mano.\n(function (r, v) { if (typeof module === "object" && module.exports) module.exports = v; else r.${nombre} = v; })(typeof self !== "undefined" ? self : this, ${JSON.stringify(v)});\n`;
const T = require(path.join(JS, "datos.js")), P = require(path.join(JS, "plaza.js"));
function motor(aj) { fs.writeFileSync(AJ, umd("TIENDA_AJUSTE", aj, "")); for (const k of Object.keys(require.cache)) if (k.startsWith(JS)) delete require.cache[k]; return require(path.join(JS, "motor.js")); }

if (!isMainThread) {
  const M = require(path.join(JS, "motor.js"));
  parentPort.on("message", ([c, o]) => { const {vendido, ...a} = M.ano(c, o); parentPort.postMessage(a); });
} else {
const BARRA = .18;                    // parte de las ventas que hace la barra (supuesto)
const META = P.cuenta.demanda * 12;   // tienda y barra, sin IVA; las catas van aparte
const LARGO = {horario: {lv: [[10, 22]], s: [[10, 22]]}, agosto: false, empleados: 2, media: 1, catas: 0, cestas: 0, pedido: "prevision"};
let aj = {KT: 60, KB: 9, prev: T.ARTICULOS.map(a => a.peso * (a.corte ? 60 : .08))}, M;
const previa = a => { const t = {}; return a.vendido.prev.map(v => Math.round(v * 1000) / 1000); };
for (let i = 0; i < 7; i++) {
  M = motor(aj); const a = M.ano(LARGO), dias = 300 / 365 * 365, t = a.total;
  const abiertos = a.serie.filter(s => s[2] > 0).length, vt = t.tienda / abiertos * dias, vb = t.barra / abiertos * dias;
  console.log(i, "K", aj.KT.toFixed(1), aj.KB.toFixed(2), "vende", Math.round(vt), Math.round(vb), "meta", Math.round(META));
  aj = {KT: aj.KT * META * (1 - BARRA) / vt, KB: aj.KB * META * BARRA / vb, prev: previa(a)};
}
M = motor(aj); aj.prev = previa(M.ano({})); aj.KT = Math.round(aj.KT * 100) / 100; aj.KB = Math.round(aj.KB * 100) / 100; M = motor(aj);

const q0 = [];                        // las cuentas largas, repartidas entre los núcleos
const equipo = Array.from({length: Math.min(8, os.cpus().length)}, () => new Worker(__filename));
function manda(w) { const x = q0.shift(); if (!x) return; w.ocupado = true; w.once("message", v => { w.ocupado = false; x.ok(v); manda(w); }); w.postMessage(x.c); }
const calcula = (cfg, o) => new Promise(ok => { q0.push({c: [cfg, o], ok}); const w = equipo.find(w => !w.ocupado); if (w) manda(w); });

const r0 = v => Math.round(v), corto = a => ({...Object.fromEntries(Object.entries(a.total).map(([k, v]) => [k, Math.round(v * 10) / 10])), stock: r0(a.stock), minCaja: r0(a.minCaja), fin: r0(a.fin), fama: +a.fama.toFixed(3)});
const semillas = [7, 11, 23], media = async c => { const v = (await Promise.all(semillas.map(s => calcula({...c, semilla: s})))).map(corto), m = {}; for (const k in v[0]) m[k] = Math.round(v.reduce((a, x) => a + x[k], 0) / v.length * 10) / 10; return m; };
(async () => {
const base = await media({}); console.log("base", base);
const palancas = await Promise.all(T.PALANCAS.map(async p => { const m = await media(p.c); console.log(p.id.padEnd(12), r0(m.queda - base.queda), r0(m.horasDueno), r0(m.esperas / m.nEsperas), r0(m.seVan)); return {id: p.id, queda: m.queda, ventas: m.ventas, horasDueno: m.horasDueno, merma: m.merma, espera: r0(m.esperas / m.nEsperas), seVan: m.seVan}; }));

// Todo lo que no sé, moviéndose a la vez
const azar = M.azar(2027), N = +process.env.N || 200;
const sorteo = await Promise.all(Array.from({length: N}, async (_, i) => { const tiron = azar.log(1, .30), margen = azar.gauss() * .035, t = (await calcula({tiron, semilla: 100 + i})).total; return [r0(t.queda - t.ventas * margen), r0(t.ventas), +tiron.toFixed(2)]; }));
sorteo.sort((a, b) => a[0] - b[0]);
const tres = async c => { const a = await calcula({...c, rampa: true}, {dias: 1095}); return {serie: a.serie.filter((x, i) => i % 7 === 6 || i === 0).map(x => x[1]), min: r0(a.minCaja), fin: r0(a.fin), inversion: a.inversion}; };
const a1 = await calcula({}), meses = a1.meses.map(m => Object.fromEntries(Object.entries(m).map(([k, v]) => [k, Math.round(v * 10) / 10])));
// Lo mismo, pero vendiendo lo que vende una tienda media del INE en vez de lo que da la plaza
let tm = P.ine.ventas_local / base.ventas; for (let i = 0; i < 4; i++) tm *= P.ine.ventas_local / (await calcula({tiron: tm})).total.ventas;
const ine = {tiron: +tm.toFixed(3), con: await media({tiron: tm}), solo: await media({tiron: tm, empleados: 0})}; console.log("como el INE", ine.tiron, r0(ine.con.queda), r0(ine.solo.queda));
const [caja3, solo3] = await Promise.all([tres({}), tres({empleados: 0})]);
fs.writeFileSync(RE, umd("TIENDA_RESULTADOS", {base, meses, serie: a1.serie, palancas, sorteo, ine, caja3, solo3}, ""));
const q = p => sorteo[Math.floor(p * N)][0]; console.log("sorteo", q(.1), q(.5), q(.9), "bajo smi", sorteo.filter(s => s[0] < 18004).length / N, "pierde", sorteo.filter(s => s[0] < 0).length / N);
for (const w of equipo) w.terminate();
})();
}
