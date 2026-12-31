/* La tienda por dentro, segundo a segundo. No sabe nada de pantallas.
 *
 * Es una simulación de sucesos discretos: cada cliente, cada empleado y cada furgoneta es un proceso
 * que anda, espera, pide y cobra. Un día se simula entero de golpe y deja, si se le pide, la pista de
 * todo lo que pasó para que la escena 3D lo reproduzca.
 *
 *   const est = MOTOR.abre(cfg);          // la tienda recién montada
 *   const d = MOTOR.dia(est, {detalle: true});   // un día; ``est`` queda listo para el siguiente
 *   const a = MOTOR.ano(cfg);             // un año entero, sin detalle
 *
 * El mismo cfg y la misma semilla dan siempre lo mismo. Euros de 2027. Horas en segundos desde medianoche.
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports)
    module.exports = fabrica(require("./datos.js"), require("./plaza.js"), (() => { try { return require("./ajuste.js"); } catch (e) { return null; } })());
  else raiz.TIENDA_MOTOR = fabrica(raiz.TIENDA_DATOS, raiz.TIENDA_PLAZA, raiz.TIENDA_AJUSTE);
})(typeof self !== "undefined" ? self : this, function (T, P, AJUSTE) {
  "use strict";
  const {ARTICULOS: A, POR_ID, LOCAL, PROVEEDORES, TIPOS} = T, H = 3600;
  const IVA_BARRA = .10, GRAMOS_PROBAR = 8, HORAS_CONVENIO = 1794;
  const min = n => n[0] === n[0].toUpperCase() && n[1] === n[1].toUpperCase() ? n : n[0].toLowerCase() + n.slice(1);
  const red = v => Math.round(v * 100) / 100, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), suma = v => v.reduce((a, b) => a + b, 0);

  // ------------------------------------------------------------ azar con semilla
  function azar(...claves) {
    let a = 2166136261;
    for (const c of claves) { a = Math.imul(a ^ (c | 0), 16777619); a ^= a >>> 13; a = Math.imul(a, 1540483477); a ^= a >>> 15; }
    const r = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    r.gauss = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
    r.log = (media, cv) => { const s = Math.sqrt(Math.log(1 + cv * cv)); return media * Math.exp(s * r.gauss() - s * s / 2); };
    r.poisson = l => { let n = 0; for (let q = l; q > 0; q -= 20) { const e = Math.exp(-Math.min(q, 20)); let p = r(); while (p > e) { n++; p *= r(); } } return n; };
    r.elige = (lista, peso) => { let t = 0; for (const x of lista) t += peso(x); if (!(t > 0)) return null; t *= r(); for (const x of lista) if ((t -= peso(x)) <= 0) return x; return lista[lista.length - 1]; };
    return r;
  }

  // ------------------------------------------------------------ calendario (día 0 = 1 de enero de 2027, viernes)
  const DIAS_MES = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(" ");
  const SEMANA = "domingo lunes martes miércoles jueves viernes sábado".split(" ");
  function fecha(n) {
    let d = n % 365, m = 0;
    while (d >= DIAS_MES[m]) d -= DIAS_MES[m++];
    const clave = String(m + 1).padStart(2, "0") + "-" + String(d + 1).padStart(2, "0"), ano = Math.floor(n / 365);
    return {n, d: d + 1, m: m + 1, ano, sem: (5 + n) % 7, clave, festivo: T.FESTIVOS[clave] || null, texto: SEMANA[(5 + n) % 7] + " " + (d + 1) + " de " + MESES[m]};
  }
  const indice = clave => { const [m, d] = clave.split("-").map(Number); return suma(DIAS_MES.slice(0, m - 1)) + d - 1; };
  const eventoDe = f => T.EVENTOS.find(e => f.clave >= e[0] && f.clave <= e[1]) || null;
  const enAgosto = f => f.clave >= "08-09" && f.clave <= "08-22";

  /* Las horas de apertura de un día: [[desde, hasta], …] en horas. Vacío: cerrado. */
  function franjas(cfg, f) {
    if (cfg.agosto && enAgosto(f)) return [];
    if (["01-01", "01-06", "12-25"].includes(f.clave)) return [];
    if (T.ABRE_IGUAL.includes(f.clave)) return T.DOMINGO;
    if (f.festivo) return cfg.domingo ? T.DOMINGO : [];
    if (f.sem === 0) return cfg.domingo ? T.DOMINGO : [];
    if (f.clave === "12-24" || f.clave === "12-31") return [[9.5, 15]];
    const h = T.HORARIOS[cfg.horario] || cfg.horario;
    return f.sem === 6 ? h.s : f.sem === 5 && h.v ? h.v : h.lv;
  }

  /* Quién trabaja y a qué horas. Tú abres; la persona a jornada completa refuerza las tardes y el fin de semana. */
  function turnos(cfg, f, fr) {
    if (!fr.length) return [];
    const largo = fr.length === 1 && fr[0][1] - fr[0][0] > 8, a0 = fr[0][0], fin = fr[fr.length - 1][1], gente = [];
    const vacaciones = (f.clave >= "02-15" && f.clave <= "02-28") || (!cfg.agosto && enAgosto(f));
    const entra = a => a - (a === a0 ? 1.1 + (cfg.envasado ? .4 : 0) : .3), semana = Math.floor((f.n + 5) / 7);
    const completa = cfg.empleados > 0 && !vacaciones, soloManana = fr.length === 1 && !largo;
    const relevo = largo && completa;
    gente.push({id: 0, nombre: "Tú", rol: "dueño", bloques: relevo ? [[entra(a0), a0 + 6.6]] : fr.map(([a, b]) => [entra(a), b + .1])});
    for (let i = 0; i < cfg.empleados; i++) {
      if (vacaciones) continue;
      let b = [];
      if (largo) b = [[fin - 6.6, fin + .1]];
      else if (soloManana) b = f.sem === 0 ? (semana % 2 ? [] : [[a0 - .3, fin + .1]]) : [[a0 - .3, fin + .1]];
      else b = fr.filter((x, k) => k > 0 || f.sem >= 4).map(([a, z]) => [a - .2, z + .1]);
      if (b.length) gente.push({id: 1 + i, nombre: ["Lucía", "Marcos", "Nadia"][i] || "Refuerzo " + i, rol: "empleado", bloques: b});
    }
    for (let i = 0; i < cfg.media; i++) {
      if (f.sem < 4) continue;
      const b = largo ? [[Math.max(a0, 12), Math.max(a0, 12) + (f.sem === 6 ? 8 : 6)]] : fr.filter((x, k) => f.sem > 4 || k > 0).map(([a, z]) => [a - .1, z + .1]);
      gente.push({id: 10 + i, nombre: ["Hugo", "Vera"][i] || "Refuerzo", rol: "media", bloques: b});
    }
    return gente;
  }

  /* El tiempo de un día: normales de Toledo y algo de azar. ``lluvia`` va por horas. */
  function tiempo(cfg, f) {
    const r = azar(cfg.semilla, f.n, 11), [mx, mn, ll] = T.CLIMA[f.m - 1], ruido = r.gauss() * 3.2;
    const moja = r() < ll / DIAS_MES[f.m - 1], lluvia = new Array(24).fill(false);
    if (moja) { const a = 7 + Math.floor(r() * 12), b = a + 2 + Math.floor(r() * 8); for (let h = a; h < Math.min(24, b); h++) lluvia[h] = true; }
    const max = mx + ruido - (moja ? 3 : 0), min = mn + ruido * .7 + (moja ? 1 : 0);
    return {max, min, moja, lluvia, nubes: moja ? .9 : r() * .5, t: h => (max + min) / 2 + (max - min) / 2 * Math.cos((h - 16) / 24 * 2 * Math.PI)};
  }

  // ------------------------------------------------------------ andar por la tienda sin atravesar los muebles
  const hazRutas = () => {
    const paso = .2, x0 = -10, z0 = -14, nx = 142, nz = 146, muro = new Uint8Array(nx * nz), cache = new Map();
    const tapa = (x, z, w, d, e = .16) => {
      for (let i = Math.max(0, Math.ceil((x - e - x0) / paso)); i <= (x + w + e - x0) / paso && i < nx; i++)
        for (let j = Math.max(0, Math.ceil((z - e - z0) / paso)); j <= (z + d + e - z0) / paso && j < nz; j++) muro[j * nx + i] = 1;
    };
    const L = LOCAL;
    for (const m of Object.values(L.muebles)) tapa(m.x, m.z, m.w, m.d);
    for (const m of [L.caja, L.barra, L.trasera, L.camara, L.despacho, L.aseo, L.fregadero]) tapa(m.x, m.z, m.w, m.d);
    for (const m of L.mesas) tapa(m.x - .28, m.z - .28, .56, .56, .05);
    tapa(-10, 0, 10 + L.puerta[0], .7, .05); tapa(L.puerta[1], 0, 20, .7, .05);      // fachada y escaparates
    tapa(-10, 0, 10, 15, .1); tapa(8, 0, 10, 15, .1); tapa(-10, 15, 28, .3, 0);
    tapa(0, L.tabique, 3.85, .12, .05); tapa(4.95, L.tabique, 1.6, .12, .05); tapa(7.5, L.tabique, .5, .12, .05);
    const libre = (x, z) => { const i = Math.round((x - x0) / paso), j = Math.round((z - z0) / paso); return i >= 0 && j >= 0 && i < nx && j < nz && !muro[j * nx + i]; };
    const recto = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.ceil(l / .1); for (let k = 0; k <= n; k++) if (!libre(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)) return false; return true; };
    const celda = p => {      // la libre más cercana
      let i = Math.round((p[0] - x0) / paso), j = Math.round((p[1] - z0) / paso);
      if (!muro[j * nx + i]) return j * nx + i;
      for (let r = 1; r < 8; r++) for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++)
        if (Math.max(Math.abs(a), Math.abs(b)) === r && muro[(j + b) * nx + i + a] === 0) return (j + b) * nx + i + a;
      return j * nx + i;
    };
    function busca(a, b) {
      if (recto(a, b)) return [a, b];
      const ini = celda(a), fin = celda(b), g = new Float32Array(nx * nz).fill(1e9), de = new Int32Array(nx * nz).fill(-1), cola = [[0, ini]];
      const fx = fin % nx, fz = (fin / nx) | 0;
      g[ini] = 0;
      while (cola.length) {
        let k = 0; for (let q = 1; q < cola.length; q++) if (cola[q][0] < cola[k][0]) k = q;
        const [, c] = cola[k]; cola[k] = cola[cola.length - 1]; cola.pop();
        if (c === fin) break;
        const ci = c % nx, cj = (c / nx) | 0;
        for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) {
          if (!u && !v) continue;
          const i = ci + u, j = cj + v; if (i < 0 || j < 0 || i >= nx || j >= nz) continue;
          const s = j * nx + i; if (muro[s] || (u && v && (muro[cj * nx + i] || muro[j * nx + ci]))) continue;
          const q = g[c] + (u && v ? 1.414 : 1);
          if (q < g[s] - 1e-6) { g[s] = q; de[s] = c; cola.push([q + Math.hypot(i - fx, j - fz), s]); }
        }
      }
      if (de[fin] < 0) return [a, b];
      const v = [b]; for (let c = fin; c >= 0; c = de[c]) v.push([x0 + (c % nx) * paso, z0 + ((c / nx) | 0) * paso]);
      v.push(a); v.reverse();
      const s = [v[0]]; let i = 0;
      while (i < v.length - 1) { let j = v.length - 1; while (j > i + 1 && !recto(v[i], v[j])) j--; s.push(v[j]); i = j; }
      return s;
    }
    const ir = (a, b) => {
      const k = a[0].toFixed(1) + "," + a[1].toFixed(1) + ">" + b[0].toFixed(1) + "," + b[1].toFixed(1);
      let r = cache.get(k);
      if (!r) { const v = busca(a, b); let l = 0; for (let i = 1; i < v.length; i++) l += Math.hypot(v[i][0] - v[i - 1][0], v[i][1] - v[i - 1][1]); cache.set(k, r = {v, l}); }
      return r;
    };
    // ¿se puede ir andando? Se pinta de una vez todo lo que alcanza quien entra por la puerta.
    let visto = null; const alcanza = p => { if (!visto) { visto = new Uint8Array(nx * nz); const c = [celda(L.puntos.dentro)]; visto[c[0]] = 1; while (c.length) { const k = c.pop(), i = k % nx, j = (k / nx) | 0; for (const [u, v] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const a = i + u, b = j + v, s = b * nx + a; if (a >= 0 && b >= 0 && a < nx && b < nz && !muro[s] && !visto[s]) { visto[s] = 1; c.push(s); } } } } return !!visto[celda(p)] && libre(p[0], p[1]); };
    return Object.assign(ir, {libre, alcanza});
  };
  /* El reparto de la tienda: "vinos:0,1.3;isla1:2.3,2.3". Vacío es el de siempre. Los muebles se mueven dentro de LOCAL, y con ellos el sitio desde el que se mira. */
  const SUELTOS = ["vinos", "aceites", "conservas", "isla1", "isla2", "nevera", "ceramica", "mesa1", "mesa2"], PARED = {vinos: 1, aceites: 1, conservas: 1, nevera: 1}, FONDO = {ceramica: 1};
  const ORIGEN = Object.fromEntries(SUELTOS.map(k => { const m = k.startsWith("mesa") ? LOCAL.mesas[+k[4] - 1] : LOCAL.muebles[k]; return [k, JSON.parse(JSON.stringify(m))]; }));
  let puesto = "", RUTAS = hazRutas(), vistoso = null; const hechas = new Map([["", [RUTAS, null]]]);
  const leeReparto = txt => { const o = {}; for (const t of String(txt || "").split(";")) { const m = /^(\w+):(-?[\d.]+),(-?[\d.]+)$/.exec(t); if (m && ORIGEN[m[1]]) o[m[1]] = [+m[2], +m[3]]; } return o; };
  const escribeReparto = o => SUELTOS.filter(k => o[k] && (Math.abs(o[k][0] - ORIGEN[k].x) > .01 || Math.abs(o[k][1] - ORIGEN[k].z) > .01)).map(k => k + ":" + +o[k][0].toFixed(2) + "," + +o[k][1].toFixed(2)).join(";");
  function ponReparto(txt) {
    txt = txt || ""; if (txt === puesto) return RUTAS; const o = leeReparto(txt); puesto = txt;
    for (const k of SUELTOS) { const b = ORIGEN[k], [x, z] = o[k] || [b.x, b.z], dx = x - b.x, dz = z - b.z; if (k.startsWith("mesa")) Object.assign(LOCAL.mesas[+k[4] - 1], {x, z, p: b.p.map(p => [p[0] + dx, p[1] + dz])}); else Object.assign(LOCAL.muebles[k], {x, z, cliente: [b.cliente[0] + dx, b.cliente[1] + dz]}); }
    if (!hechas.has(txt)) { if (hechas.size > 24) hechas.delete([...hechas.keys()][1]); const ru = hazRutas(); hechas.set(txt, [ru, null]); RUTAS = ru; const base = hechas.get("")[0], v = {}; for (const k in LOCAL.muebles) { const b = ORIGEN[k], c = LOCAL.muebles[k].cliente; v[k] = b ? clamp(Math.pow(Math.max(1, base(LOCAL.puntos.dentro, b.cliente).l) / Math.max(1, ru(LOCAL.puntos.dentro, c).l), .25), .85, 1.15) : 1; } hechas.get(txt)[1] = v; }
    [RUTAS, vistoso] = hechas.get(txt); return RUTAS;
  }
  /* Por qué no vale un reparto, o null si vale. */
  function repartoMal(txt) {
    const antes = puesto, ru = ponReparto(txt); let mal = null; const L = LOCAL, cs = SUELTOS.map(k => k.startsWith("mesa") ? [k, {x: L.mesas[+k[4] - 1].x - .3, z: L.mesas[+k[4] - 1].z - .3, w: .6, d: .6}] : [k, L.muebles[k]]), fijos = [["la caja", L.caja], ["la vitrina", L.muebles.vitrina], ["la barra", L.barra], ["la panera", L.muebles.panera], ["los taburetes", {x: 5.0, z: 8, w: .4, d: 1.9}]], choca = (a, b) => a.x < b.x + b.w - .01 && b.x < a.x + a.w - .01 && a.z < b.z + b.d - .01 && b.z < a.z + a.d - .01;
    const nom = k => k.startsWith("mesa") ? "Una mesa" : L.muebles[k].n;
    for (const [k, m] of cs) { if (mal) break; if (m.x < -.01 || m.x + m.w > 8.01 || m.z < .85 || m.z + m.d > L.tabique + .01) mal = nom(k) + " no cabe ahí"; for (const [n, o] of fijos) if (!mal && choca(m, o)) mal = nom(k) + " choca con " + n; for (const [j, o] of cs) if (!mal && j > k && choca(m, o)) mal = nom(k) + " choca con otro mueble"; }
    if (!mal) for (const k in L.muebles) if (k !== "panera" && !ru.alcanza(L.muebles[k].cliente)) { mal = "No se llega a: " + L.muebles[k].n.toLowerCase(); break; }
    if (!mal) for (const p of [L.puntos.caja, L.puntos.almacen, ...L.mesas.flatMap(m => m.p)]) if (!ru.alcanza(p)) { mal = "Queda tapado el paso"; break; }
    ponReparto(antes); return mal;
  }
  const PUNTO = n => LOCAL.puntos[n] || LOCAL.muebles[n].cliente;

  // ------------------------------------------------------------ reloj de sucesos
  class Senal { constructor() { this.o = []; this.ya = undefined; } da(v = true) { this.ya = v; const o = this.o; this.o = []; for (const f of o) f(v); } }
  class Reloj {
    constructor(t) { this.t = t; this.h = []; this.k = 0; }
    en(t, f) { const h = this.h, e = [t, this.k++, f]; let i = h.push(e) - 1; while (i) { const p = (i - 1) >> 1; if (h[p][0] < t || (h[p][0] === t && h[p][1] < e[1])) break; h[i] = h[p]; i = p; } h[i] = e; }
    saca() {
      const h = this.h, r = h[0], e = h.pop(), n = h.length;
      if (n) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= n) break; if (c + 1 < n && (h[c + 1][0] < h[c][0] || (h[c + 1][0] === h[c][0] && h[c + 1][1] < h[c][1]))) c++; if (h[c][0] > e[0] || (h[c][0] === e[0] && h[c][1] > e[1])) break; h[i] = h[c]; i = c; } h[i] = e; }
      return r;
    }
    corre() { while (this.h.length) { const [t, , f] = this.saca(); this.t = t; f(); } }
    lanza(it, v) {
      const r = it.next(v); if (r.done) return; const y = r.value;
      if (typeof y === "number") return this.en(this.t + Math.max(0, y), () => this.lanza(it));
      if (y.s.ya !== undefined) return this.en(this.t, () => this.lanza(it, y.s.ya));
      let ya = false; const sigue = v => { if (!ya) { ya = true; this.lanza(it, v); } };
      y.s.o.push(v => this.en(this.t, () => sigue(v)));
      if (y.max) this.en(this.t + y.max, () => sigue(false));
    }
  }

  // ------------------------------------------------------------ género
  const vende = (cfg, a) => a.pvp > 0 && !(cfg.surtido === "corto" && LENTOS.has(a.id));
  const LENTOS = new Set(["pago", "ribera", "rosado", "tostada", "aove_mini", "vinagre", "berberechos", "esparragos", "judiones", "azafran", "mermelada", "plato", "aceitera", "azul", "romero", "cecina", "manchego_v", "perdiz"]);
  function temporada(a, f, tipo) {
    let k = 1;
    if (a.navidad) k *= f.clave >= "12-01" && f.clave <= "12-24" ? a.navidad : f.clave >= "11-15" && f.clave < "12-01" ? 1 + (a.navidad - 1) * .3 : f.clave > "12-24" || f.clave <= "01-05" ? 1 + (a.navidad - 1) * .25 : 1;
    if (a.verano && f.m >= 6 && f.m <= 9) k *= a.verano;
    if (a.invierno && (f.m >= 11 || f.m <= 2)) k *= a.invierno;
    if (a.turista && tipo === "turista") k *= a.turista;
    return k;
  }
  const cuenta = v => { let t = 0; for (let i = 0; i < v.length; i++) t += v[i].q; return t; }, enSala = s => cuenta(s.sala), enAlm = s => cuenta(s.alm);
  const hayDe = (e, a) => { const s = e.stock[a.i]; return a.corte ? s.g + enAlm(s) * a.pieza * a.util * 1000 : enSala(s) + enAlm(s); };
  /* Valor a coste de lo que hay */
  function valor(e) {
    return suma(A.map(a => { const s = e.stock[a.i], u = suma(s.sala.concat(s.alm).map(l => l.q * l.c)); return u + (a.corte ? s.g * a.costeKg / 1000 : (s.abierto || 0) * a.coste); }));
  }

  // ------------------------------------------------------------ abrir la tienda
  const NADA = () => ({tienda: 0, barra: 0, catas: 0, cestas: 0, iva: 0, coste: 0, merma: 0, robo: 0, probar: 0, comision: 0, luz: 0, kwh: 0, portes: 0,
    pasan: 0, entran: 0, compran: 0, tickets: 0, gente: 0, esperas: 0, nEsperas: 0, sinGenero: 0, seVan: 0, seVanEur: 0, cerrado: 0, horasDueno: 0, horasEmp: 0,
    horasDomingo: 0, efectivo: 0, tarjeta: 0, ivaSop: 0, compras: 0, ocupado: 0, presente: 0, abiertas: 0, roturas: 0});
  function config(c) { return {...T.BASE, ...c}; }

  function abre(c, desde = 0) {
    const cfg = config(c), e = {cfg, n: desde, stock: [], prev: [], enCamino: [], pagar: [], caja: 0, fama: 1, rep: 0, sop: 0, benef: 0, irpf: 0, averia: null, lote: 100, ventasMes: 0,
      sin: new Set(), nominas: 0, luzMes: 0, abreN: desde, cestasHechas: 0, asientos: [], horasAno: 0, benefMes: 0};
    const obra = cfg.obra + cfg.equipo + cfg.traspaso, fianza = cfg.alquiler * 2;
    e.caja = cfg.ahorros + cfg.prestamo - obra * 1.21 - fianza; e.sop += obra * .21;
    let genero = 0;
    for (const a of A) {
      e.prev[a.i] = AJUSTE ? AJUSTE.prev[a.i] : a.peso * .12;
      const s = e.stock[a.i] = {sala: [], alm: [], g: 0, dia: 0, abierto: 0, abre: 0};
      if (!vende(cfg, a) && a.fam !== "barra") continue;
      const cad = a.vida ? desde + Math.round(a.vida * .85) : 1e9, lote = q => ({q, c: a.coste, cad, id: "L" + e.lote++});
      if (a.fam === "pan") continue;
      if (a.corte) { s.g = a.pieza * a.util * 1000; s.g0 = s.g; s.dia = desde; s.alm.push(lote(1)); genero += a.coste * 2; continue; }
      if (a.mueble) { s.sala.push(lote(a.cara)); genero += a.cara * a.coste; }
      const reserva = Math.ceil(Math.max(0, e.prev[a.i] * 16 - a.cara) / a.caja) * a.caja;
      if (reserva || !a.mueble) { const q = Math.max(reserva, a.mueble ? 0 : a.caja); s.alm.push(lote(q)); genero += q * a.coste; }
    }
    const ivaG = suma(A.map(a => { const s = e.stock[a.i]; return suma(s.sala.concat(s.alm).map(l => l.q * l.c)) * a.iva; }));
    genero += cfg.resto; const ivaR = cfg.resto * .10; e.caja -= genero + ivaG + ivaR; e.sop += ivaG + ivaR;
    e.inversion = {obra: cfg.obra, equipo: cfg.equipo, traspaso: cfg.traspaso, genero: red(genero), fianza, iva: red(obra * .21 + ivaG + ivaR), total: red(obra * 1.21 + genero + ivaG + ivaR + fianza)};
    e.deuda = cfg.prestamo;
    const i = cfg.interes / 12, m = cfg.anos * 12;
    e.letra = cfg.prestamo ? cfg.prestamo * i / (1 - Math.pow(1 + i, -m)) : 0;
    return e;
  }

  /* Cuánta gente querría entrar cada hora: la que pasa, por sus ganas de comprar, por el día que hace. */
  function demanda(e, f, tm) {
    const cfg = e.cfg, dt = f.sem === 0 || f.festivo ? "su" : f.sem === 6 ? "we" : "wd", ev = eventoDe(f);
    const total = suma(P.paso[dt]) / suma(P.paso.wd), mes = P.meses[f.m - 1], rampa = cfg.rampa ? Math.min(1, .5 + .5 * (e.n - e.abreN) / 182) : 1;
    const k = total * mes * (ev ? ev[3] : 1) * e.fama * rampa * cfg.tiron * Math.pow(cfg.precio, -.6);
    const [KT, KB] = AJUSTE ? [AJUSTE.KT, AJUSTE.KB] : [110, 24], moja = h => tm.lluvia[h] ? P.lluvia : 1;
    return {dt, ev, tienda: P.clientes.tienda[dt].map((q, h) => q * KT * k * moja(h)), barra: P.clientes.barra[dt].map((q, h) => cfg.barra ? q * KB * k * moja(h) : 0),
            pasan: P.paso[dt].map((q, h) => q * mes * (ev ? ev[3] : 1) * moja(h))};
  }

  /* Al mover los muebles: lo que queda más cerca de la puerta se vende algo más, y lo del fondo algo menos (supuesto). */
  const deFam = {}; for (const a of A) if (a.mueble) (deFam[a.fam] = deFam[a.fam] || []).push(a.mueble);
  const aLaVista = fam => { const m = deFam[fam]; return m ? suma(m.map(k => vistoso[k] || 1)) / m.length : 1; };

  // ------------------------------------------------------------ qué pedir a un proveedor para ``H0`` días
  const factorMesDe = n => { const x = fecha(n), ev = eventoDe(x); return P.meses[x.m - 1] * (ev ? ev[3] : 1); };
  function hacenFalta(e, pid, H0) {
    const cfg = e.cfg, stock = e.stock, f = fecha(e.n), pv = PROVEEDORES[pid], ls = []; let imp = 0;
    for (const a of A) {
      if (a.prov !== pid || (!vende(cfg, a) && a.fam !== "barra") || (a.fam === "barra" && !cfg.barra)) continue;
      const s = stock[a.i], ojo = cfg.pedido === "ojo", rj = azar(cfg.semilla, e.n, a.i, 5);
      let k = temporada(a, fecha(e.n + pv.plazo + 4)) * factorMesDe(e.n + pv.plazo + 4) / (temporada(a, f) * factorMesDe(e.n));
      if (ojo) k = Math.min(1.6, Math.max(.85, k)) * rj.log(1.12, .3);
      const espera = e.prev[a.i] * k * H0, viene = suma(e.enCamino.filter(x => x.prov === pid).flatMap(x => x.lineas).filter(l => l[0] === a.i).map(l => l[1])), tasa = a.corte ? a.pieza * a.util * 1000 : 1;
      const cestas = T.CESTA.lleva.includes(a.id) && f.clave >= "11-22" && f.clave <= "12-20" ? cfg.cestas - e.cestasHechas : 0;
      const hay = a.corte ? s.g / tasa + enAlm(s) : enSala(s) + enAlm(s), necesita = espera / tasa + (ojo ? 0 : 1.1 * Math.sqrt(espera / tasa)) + cestas;
      const minimo = a.corte ? 1.25 : a.mueble ? a.cara * .6 : 1, falta = Math.max(necesita, minimo) - hay - viene;
      const tope = a.vida && a.vida < 60 ? Math.max(1, Math.floor(e.prev[a.i] * a.vida * .8 / a.caja)) * a.caja : 1e9;
      if (falta > (a.corte ? .15 : 0)) { const n = Math.min(Math.ceil(falta / a.caja) * a.caja, tope); if (n > 0) { ls.push([a.i, n]); imp += n * a.coste; } }
    }
    return [ls, imp];
  }
  /* El pedido que haría hoy el simulador a cada proveedor: [{prov, lineas, imp, min, portes, llega}] */
  function propone(e) {
    const o = []; for (const pid in PROVEEDORES) { if (pid === "obrador") continue; const pv = PROVEEDORES[pid]; let [ls, imp] = hacenFalta(e, pid, 7 + pv.plazo + 3); if (!ls.length) continue; if (imp < pv.min) [ls, imp] = hacenFalta(e, pid, 17); o.push({prov: pid, lineas: ls, imp: red(imp), min: pv.min, portes: pv.portes + (imp < pv.min ? 15 : 0), llega: cuandoLlega(e, pid), rotos: ls.filter(l => hayDe(e, A[l[0]]) <= 0).length}); } return o.sort((a, b) => b.rotos - a.rotos || b.imp - a.imp);
  }
  const cuandoLlega = (e, pid) => { let n = e.n + 1, q = PROVEEDORES[pid].plazo; for (;; n++) { if (franjas(e.cfg, fecha(n)).length && fecha(n).sem !== 0 && fecha(n).sem !== 6) q--; if (q <= 0) break; if (n > e.n + 40) break; } return n; };
  function encarga(e, pid, lineas) { const pv = PROVEEDORES[pid], ls = lineas.filter(l => l[1] > 0), imp = suma(ls.map(([i, n]) => n * A[i].coste)); if (!ls.length) return null; const p = {prov: pid, n: cuandoLlega(e, pid), lineas: ls, portes: pv.portes + (imp < pv.min ? 15 : 0), pedido: e.n}; e.enCamino.push(p); return p; }

  // ------------------------------------------------------------ un día
  function dia(e, {detalle = false} = {}) {
    ponReparto(e.cfg.reparto);
    const cfg = e.cfg, f = fecha(e.n), fr = franjas(cfg, f), tm = tiempo(cfg, f), dem = demanda(e, f, tm), r = NADA(), rr = azar(cfg.semilla, e.n, 1);
    const D = {fecha: f, franjas: fr, tiempo: tm, evento: dem.ev ? dem.ev[2] : null, pasan: dem.pasan, r, log: [], clientes: [], personal: [], mov: [], temps: null, recibido: [], pedidos: [], tickets: []};
    const log = (tipo, txt, x) => { if (detalle) D.log.push({t: R.t, tipo, txt, ...x}); };
    let tocado = true, faltan = [];
    const mov = (a, ds, da) => { tocado = true; if (detalle) D.mov.push(a.corte ? [R.t, a.i, 0, da, stock[a.i].g / (stock[a.i].g0 || 1)] : [R.t, a.i, ds, da]); };
    const R = new Reloj(6 * H), stock = e.stock, precio = a => a.pvp * cfg.precio;
    r.pasan = suma(dem.pasan.slice(7, 24));
    if (detalle) D.stock0 = A.map(a => a.corte ? [stock[a.i].g / (stock[a.i].g0 || 1), enAlm(stock[a.i])] : [enSala(stock[a.i]), enAlm(stock[a.i])]);

    const merma = (a, q, eur, por) => { r.merma += eur; if (detalle && eur > .01) log("merma", `${a.n}: ${a.corte ? Math.round(q) + " g" : q + (q === 1 ? " unidad" : " unidades")} a la basura, ${por}`, {eur: -red(eur)}); };
    // -------- sacar género
    const toma = (s, q) => { let c = 0, n = 0; while (q > 0 && s.length) { const l = s[0], k = Math.min(q, l.q); l.q -= k; q -= k; n += k; c += k * l.c; if (l.q <= 0) s.shift(); } return [n, c]; };
    function corta(a, g) {      // devuelve [gramos, coste, segundos de más]
      const s = stock[a.i]; let extra = 0, sale = 0;
      while (g > .5) {
        if (s.g < Math.min(g, 25)) {
          const lote = s.alm[0]; if (!lote) break;
          if (s.g > 0) merma(a, s.g, s.g * a.costeKg / 1000, "resto de pieza");
          toma(s.alm, 1); mov(a, 0, -1); s.g = a.pieza * a.util * 1000; s.g0 = s.g; s.dia = e.n; extra += a.pata ? 240 : 70;
          log("genero", `Se empieza ${a.pata ? "una pata de" : "una pieza de"} ${min(a.n)} (${lote.id})`);
        }
        const k = Math.min(g, s.g); s.g -= k; g -= k; sale += k; mov(a, 0, 0);
        if (s.g < 25 && !s.alm.length) break;
      }
      return [sale, sale * a.costeKg / 1000, extra];
    }
    function gasta(id, q) {     // para la barra, las catas y las tablas: gramos o parte de una unidad
      const a = POR_ID[id], s = stock[a.i];
      if (a.corte) { const [g, c] = corta(a, q); e.vendido[a.i] += g; return g >= q * .8 ? c : -1; }
      if (s.abierto < q - 1e-9) { const de = s.alm.length ? s.alm : s.sala, n = Math.ceil(q - s.abierto - 1e-9), [k] = toma(de, n); if (k < n) return -1; mov(a, de === s.sala ? -n : 0, de === s.alm ? -n : 0); s.abierto += n; s.abre = e.n; }
      s.abierto -= q; e.vendido[a.i] += q; return q * a.coste;
    }
    e.vendido = new Float64Array(A.length); e.falto = new Float64Array(A.length);

    // -------- actores
    function actor(p, x, z) { return Object.assign(p, {x, z, pista: detalle ? [[R.t, x, z, "fuera"]] : null}); }
    const hace = (p, ac) => { if (p.pista) p.pista.push([R.t, p.x, p.z, ac]); };
    function* anda(p, a, v = 1.05) {
      const de = [p.x, p.z]; if (Math.hypot(a[0] - p.x, a[1] - p.z) < .05) return;
      const {v: vs, l} = RUTAS(de, a);
      if (p.pista) { let t = R.t; for (let i = 0; i < vs.length - 1; i++) { p.pista.push([t, vs[i][0], vs[i][1], "anda"]); t += Math.hypot(vs[i + 1][0] - vs[i][0], vs[i + 1][1] - vs[i][1]) / v; } }
      yield l / v; p.x = a[0]; p.z = a[1]; hace(p, "para");
    }

    // -------- cola de trabajo del personal
    const cola = [], ociosos = [], gente = turnos(cfg, f, fr);
    let vivos = 0, abierto = false, cierraYa = false, dentro = 0, ultimo = false;
    function pon(t) { t.desde = R.t; t.s = new Senal(); cola.push(t); if (ociosos.length) { const w = ociosos.sort((a, b) => a.id - b.id).shift(); w.aviso.da(); } return t; }
    function saca(maxPrio) {
      let k = -1; for (let i = 0; i < cola.length; i++) if (cola[i].prio <= maxPrio && (k < 0 || cola[i].prio - (R.t - cola[i].desde) / 240 < cola[k].prio - (R.t - cola[k].desde) / 240)) k = i;
      return k < 0 ? null : cola.splice(k, 1)[0];
    }
    function* ejecuta(w, t) {
      t.cogida = R.t; const t0 = R.t; yield* t.haz(w);
      if (t.cliente) r.ocupado += R.t - t0;
      if (w.tramos) w.tramos.push([t0, R.t, t.n]); t.s.da(true);
    }
    // Trabajo de fondo: se va haciendo a trozos y se deja si llega un cliente.
    function* aRatos(w, seg, donde, nombre, ac = "trabaja") {
      yield* anda(w, donde); hace(w, ac); let t0 = R.t;
      while (seg > 0) {
        const c = Math.min(seg, 40); yield c; seg -= c;
        let u = saca(3), corte = false;
        while (u) { if (!corte && w.tramos) w.tramos.push([t0, R.t, nombre]); corte = true; yield* ejecuta(w, u); u = saca(3); }
        if (corte) { yield* anda(w, donde); hace(w, ac); t0 = R.t; }
      }
      if (w.tramos) w.tramos.push([t0, R.t, nombre]);
    }
    const listaApertura = [], listaCierre = [];
    const fondo = (n, min, donde, fn, prio = 6) => pon({n, prio, *haz(w) { const seg = min * 60 * (.85 + rr() * .3); const tr = w.tramos; w.tramos = null; const t0 = R.t; w.tramos = tr;
      yield* aRatos(w, seg, PUNTO(donde), n); if (fn) fn(w); log("tarea", n, {w: w.id, min: Math.round((R.t - t0) / 60)}); }});

    // -------- lo que hace falta reponer
    function porReponer() {
      if (tocado) { tocado = false; faltan = []; for (const a of A) if (!a.corte && a.mueble && a.fam !== "pan" && stock[a.i].alm.length && enSala(stock[a.i]) < a.cara * .55) faltan.push(a); }
      return faltan;
    }
    let reponiendo = false;
    function* repone(w) {
      reponiendo = true;
      const ls = porReponer().slice(0, 5); if (!ls.length) { reponiendo = false; return; }
      const t0 = R.t; yield* anda(w, PUNTO("almacen")); hace(w, "coge"); yield 14 + 6 * ls.length;
      const lleva = ls.map(a => { const s = stock[a.i], falta = Math.max(0, a.cara - enSala(s)); const lotes = []; let q = falta; while (q > 0 && s.alm.length) { const l = s.alm[0], k = Math.min(q, l.q); lotes.push({...l, q: k}); l.q -= k; q -= k; if (l.q <= 0) s.alm.shift(); } return [a, lotes]; });
      for (const [a, lotes] of lleva) {
        yield* anda(w, LOCAL.muebles[a.mueble].cliente); hace(w, "repone"); const n = suma(lotes.map(l => l.q)); yield 8 + 2.2 * n;
        stock[a.i].sala.push(...lotes); mov(a, n, -n); log("genero", `Se reponen ${n} de «${a.n}»`, {w: w.id});
      }
      if (w.tramos) w.tramos.push([t0, R.t, "Reponer baldas"]); reponiendo = false;
    }

    // -------- cobrar
    function cobra(c, lineas, canal) {
      if (!lineas.length) return;
      let bruto = 0, neto = 0, coste = 0; for (const l of lineas) { bruto += l.pvp; neto += l.pvp / (1 + l.iva); coste += l.coste; }
      bruto = red(bruto); r[canal] += neto; r.iva += bruto - neto; r.coste += coste; r.tickets++; e.rep += bruto - neto;
      const efectivo = c.r() < (bruto > 60 ? .28 : bruto > 25 ? .48 : .62);
      if (efectivo) { r.efectivo += bruto; e.caja += bruto; } else { r.tarjeta += bruto; const k = bruto * .0055; r.comision += k; e.caja += bruto - k; }
      c.gasto = (c.gasto || 0) + bruto;
      if (detalle) { D.tickets.push({t: R.t, c: c.id, canal, lineas, bruto, efectivo}); log("venta", `${c.nombre} paga ${bruto.toFixed(2).replace(".", ",")} € ${efectivo ? "en efectivo" : c.r() < .4 ? "con el móvil" : "con tarjeta"}`, {eur: bruto, c: c.id}); }
      return efectivo;
    }
    const linea = (a, q, coste, rebaja = 1) => ({id: a.id, n: a.n, q: a.corte ? Math.round(q) : q, u: a.corte ? "g" : "ud", pvp: red(precio(a) * (a.corte ? q / 1000 : q) * rebaja), iva: a.iva, coste, rebaja: rebaja < 1});
    const reb = a => { const l = stock[a.i].sala[0]; return cfg.rebajas && l && a.vida > 1 && l.cad - e.n <= Math.max(3, a.vida * .07) ? .65 : 1; };

    const cajaCola = [], sitiosM = [[5.15, 5.4], [5.15, 6.2], [5.15, 7.0], [5.15, 4.6], [4.55, 5.0], [4.55, 5.8], [4.55, 6.6], [4.55, 7.3]].map(p => ({p, c: null}));
    const sitiosC = [[5.15, 3.2], [4.75, 2.75], [4.5, 2.2], [4.35, 1.65], [4.2, 1.2]].map(p => ({p, c: null})), asientos = [];
    for (const p of LOCAL.taburetes) asientos.push({p, c: null, cap: 1, g: asientos.length < 2 ? 0 : 1});
    const mesas = LOCAL.mesas.map(m => ({p: m.p, c: null})), barraS = LOCAL.taburetes.map(p => ({p, c: null}));
    const coge = (ls, c) => { const s = ls.find(x => !x.c); if (s) s.c = c; return s; };
    const suelta = (ls, c) => { for (const s of ls) if (s.c === c) s.c = null; };
    const lugarT = w => PUNTO(w.id === 0 ? "mostradorT" : "mostradorT2");

    function* cobraEn(w, c, lineas) {
      yield* anda(w, PUNTO("cajaT"), 1.3); hace(w, "cobra"); hace(c, "paga");
      yield 9 + 3.2 * lineas.length; const ef = cobra(c, lineas, "tienda"); yield ef ? 17 : 9;
    }
    const paciencia = c => c.r.log(420, .55) / c.t.prisa;

    // -------- elegir
    function elige(c, fam, no) {
      const ls = A.filter(a => a.fam === fam && a !== no && vende(cfg, a));
      return c.r.elige(ls, a => a.peso * temporada(a, f, c.tipo) * (a.corte || !a.mueble ? 1 : reb(a) < 1 ? 1.8 : 1));
    }
    const pierde = (a, q) => { e.falto[a.i] += q; r.sinGenero += precio(a) / (1 + a.iva) * (a.corte ? q / 1000 : q); };

    // -------- un cliente de la tienda
    function* cliente(c) {
      const izq = c.r() < .5, t = c.t, q = c.r; D.clientes.push(actor(c, ...PUNTO(izq ? "calleI" : q() < .3 ? "calleF" : "calleD")));
      if (q() < .3) { yield* anda(c, [1 + Math.floor(q() * 5) * .4, -.75]); hace(c, "mira"); yield 6 + q() * 16; }
      yield* anda(c, PUNTO("puerta")); if (cierraYa) { c.estado = "cerrado"; yield* anda(c, PUNTO("calleD")); hace(c, "fin"); return; }
      dentro += 1; r.entran++; yield* anda(c, PUNTO("dentro"));
      const quiere = q() < t.compra, estante = [], corte = [], lleva = [], pagar = []; let queja = 0;
      if (quiere) {
        const nav = f.clave >= "12-10" && f.clave <= "12-24", kp = Math.pow(cfg.precio, -1.2) * (cfg.surtido === "corto" ? .95 : 1);
        for (const fam in t.fam) {
          if (q() >= t.fam[fam] * kp * (vistoso ? aLaVista(fam) : 1) * (nav && fam === "dulce" ? 2 : nav && fam === "vino" ? 1.35 : 1)) continue;
          const veces = q() < (fam === "queso" || fam === "iberico" ? .22 : .10) ? 2 : 1;
          for (let k = 0; k < veces; k++) { const a = elige(c, fam); if (a) (a.corte ? corte : estante).push([a, a.corte ? Math.max(80, Math.round(q.log(t.cuanto, .35) / 10) * 10) : q() < .16 ? 2 : 1]); }
        }
        if (!estante.length && !corte.length) { const a = elige(c, q() < .5 ? "queso" : "dulce"); if (a) (a.corte ? corte : estante).push([a, a.corte ? 150 : 1]); }
      }
      // las baldas
      const porMueble = new Map(); for (const [a, n] of estante) porMueble.set(a.mueble, (porMueble.get(a.mueble) || []).concat([[a, n]]));
      if (!quiere) for (const m of ["vinos", "isla1", "ceramica", "aceites", "isla2"]) if (q() < .4) porMueble.set(m, []);
      const orden = [...porMueble.keys()].sort((a, b) => LOCAL.muebles[a].z - LOCAL.muebles[b].z);
      for (const m of orden) {
        const b = LOCAL.muebles[m], pz = b.isla || b.w > 1 ? 0 : (q() - .5) * Math.max(0, b.d - .9), px = b.w > 1.5 ? (q() - .5) * (b.w - 1) : 0;
        yield* anda(c, [b.cliente[0] + Math.round(px * 2) / 2, b.cliente[1] + Math.round(pz * 2) / 2]); hace(c, "mira"); yield q.log(porMueble.get(m).length ? 26 : 32, .6) / t.prisa;
        for (let [a, n] of porMueble.get(m)) {
          for (let intento = 0; intento < 2 && a; intento++) {
            const k = reb(a), [h, coste] = toma(stock[a.i].sala, n);
            if (h) { mov(a, -h, 0); hace(c, "coge"); yield 4; e.vendido[a.i] += h; lleva.push(linea(a, h, coste, k)); if (h < n) pierde(a, n - h); break; }
            pierde(a, n); queja += .18; log("falta", `${c.nombre} busca «${a.n}» y no queda`, {c: c.id});
            a = !intento && q() < .45 ? elige(c, a.fam, a) : null; if (a && a.corte) a = null;
          }
        }
        if (q() < .0045) { const a = A.find(x => x.mueble === m && stock[x.i].sala.length); if (a) { const [h, coste] = toma(stock[a.i].sala, 1); r.robo += coste; mov(a, -h, 0); } }
      }
      // el mostrador
      if (corte.length) {
        let s = coge(sitiosM, c); yield* anda(c, s ? s.p : [4.2, 6.5]); hace(c, "espera"); const t0 = R.t;
        const tarea = pon({n: "Mostrador", prio: 2, cliente: c, *haz(w) {
          c.atendido.da(true); yield* anda(w, lugarT(w), 1.3); hace(w, "corta"); hace(c, "pide"); yield 9 + q.log(38, .8);      // saludar, preguntar, charlar
          let probado = false;
          for (let i = 0; i < corte.length; i++) {
            let [a, g] = corte[i];
            if (hayDe(e, a) < g * .7) { pierde(a, g); queja += .18; log("falta", `${c.nombre} pide ${min(a.n)} y no queda`, {c: c.id}); a = q() < .5 ? elige(c, a.fam, a) : null; if (!a || !a.corte || hayDe(e, a) < g) continue; }
            const envasado = cfg.envasado && q() < .4; if (a.pata) { yield* anda(w, PUNTO("cortadora"), 1.2); hace(w, "corta"); }
            const real = g * (envasado ? 1 : 1 + Math.abs(q.gauss()) * .05), [sale, coste, extra] = corta(a, real);
            yield (envasado ? 9 : a.seg * real / 100 + 13) + extra; if (sale < 20) continue;
            e.vendido[a.i] += sale; const l = linea(a, sale, coste); pagar.push(l);
            log("corte", `${c.nombre} pide ${g} g de ${min(a.n)}; salen ${Math.round(sale)} g, ${l.pvp.toFixed(2).replace(".", ",")} €`, {c: c.id, w: w.id});
            if (cfg.probar && !probado) {
              probado = true; const b = elige(c, q() < .5 ? "queso" : "iberico", a);
              if (b && b.corte && hayDe(e, b) > 300) { const [, k] = corta(b, GRAMOS_PROBAR); r.probar += k; yield 13; if (q() < 1 / 6) { corte.push([b, Math.max(80, Math.round(t.cuanto * .8 / 10) * 10)]); log("probar", `${c.nombre} prueba ${min(b.n)} y se lleva un poco`, {c: c.id}); } }
            }
          }
          suelta(sitiosM, c); const todo = lleva.concat(pagar);
          if (todo.length) { const sc = coge(sitiosC, c); R.lanza(anda(c, sc ? sc.p : [4.8, 3.2])); yield* cobraEn(w, c, todo); suelta(sitiosC, c); c.pagado = true; }
        }});
        const ok = yield {s: c.atendido, max: paciencia(c)}; r.esperas += R.t - t0; r.nEsperas++; if (detalle) c.espera = R.t - t0; queja += clamp((R.t - t0 - 120) / 900, 0, .5);
        if (!ok) {
          cola.splice(cola.indexOf(tarea), 1); suelta(sitiosM, c); r.seVan++; const eur = suma(corte.map(([a, g]) => precio(a) / (1 + a.iva) * g / 1000)); r.seVanEur += eur;
          for (const [a, g] of corte) e.falto[a.i] += g; queja += .6; c.estado = "harto"; log("cola", `${c.nombre} se cansa de esperar en el mostrador y lo deja`, {c: c.id, eur: -red(eur)});
        } else yield {s: tarea.s};
      }
      if (lleva.length && !c.pagado) {
        const s = coge(sitiosC, c); yield* anda(c, s ? s.p : [3.9, 2.0]); hace(c, "espera"); const t0 = R.t;
        const tarea = pon({n: "Cobrar", prio: 1, cliente: c, *haz(w) { c.cobrando.da(true); if (s && s.p[1] !== 3.2) R.lanza(anda(c, [5.15, 3.2])); yield* cobraEn(w, c, lleva); }});
        const ok = yield {s: c.cobrando, max: paciencia(c)}; r.esperas += R.t - t0; r.nEsperas++; c.espera = (c.espera || 0) + R.t - t0;
        if (!ok) { // deja las cosas en su sitio
          cola.splice(cola.indexOf(tarea), 1); r.seVan++; r.seVanEur += suma(lleva.map(l => l.pvp / (1 + l.iva))); queja += .7; c.estado = "harto";
          for (const l of lleva) { const a = POR_ID[l.id]; stock[a.i].sala.unshift({q: l.q, c: l.coste / l.q, cad: a.vida ? e.n + Math.round(a.vida / 2) : 1e9, id: "dev"}); mov(a, l.q, 0); e.vendido[a.i] -= l.q; }
          log("cola", `${c.nombre} deja la compra: nadie le cobra`, {c: c.id});
        } else { yield {s: tarea.s}; c.pagado = true; }
        suelta(sitiosC, c);
      }
      if (c.pagado) { r.compran++; c.estado = c.estado || "compra"; }
      if (cfg.barra && q() < t.barra && R.t < finHoy() - 20 * 60) { c.n = 1 + (q() < .45 ? 1 : 0); yield* tapeo(c); }
      nota(1 - queja); yield* anda(c, PUNTO("dentro")); dentro--; yield* anda(c, PUNTO(q() < .5 ? "calleI" : "calleD")); hace(c, "fin");
    }
    let sumNota = 0, nNota = 0; const nota = v => { sumNota += clamp(v, 0, 1); nNota++; };
    const finHoy = () => { const h = R.t / H; const x = fr.find(y => h < y[1]); return (x ? x[1] : 0) * H; };

    // -------- la barra
    function* tapeo(c) {
      const q = c.r, mesa = c.n > 1 ? coge(mesas, c) : null, sitio = mesa ? mesa.p : (() => { const l = barraS.filter(s => !s.c).slice(0, c.n); if (l.length < c.n) return null; for (const s of l) s.c = c; return l.map(s => s.p); })();
      if (!sitio) { r.seVan++; r.seVanEur += 9 * c.n; log("cola", `${c.nombre} quería sentarse y no hay sitio`, {c: c.id}); nota(.4); return; }
      yield* anda(c, sitio[0]); c.sitio = sitio; c.asiento = sitio; c.sentado = [R.t, 1e9]; hace(c, "espera"); r.gente += c.n;
      const manana = R.t < 12.5 * H, lineas = []; let rondas = q() < .32 ? 2 : 1, bien = true;
      for (let k = 0; k < rondas && bien; k++) {
        const pide = [];
        for (let i = 0; i < c.n; i++) pide.push(q.elige(T.CARTA.filter(x => x.bebe), x => x.peso * (x.id === "cafe" ? (manana ? 6 : .5) : x.id === "vermut_c" ? (R.t > 12 * H && R.t < 15 * H ? 2.5 : .5) : manana ? .25 : 1)));
        if (q() < (manana ? .4 : .78)) pide.push(q.elige(T.CARTA.filter(x => !x.bebe), x => x.peso * (c.n > 1 && x.pvp > 9 ? 2.2 : 1)));
        const t0 = R.t, tarea = pon({n: "Barra", prio: 2.4, cliente: c, *haz(w) {
          c.barra.da(true); yield* anda(w, PUNTO("barraT"), 1.3); hace(w, "sirve"); yield 12;
          for (const x of pide) {
            let coste = 0; for (const id in x.usa) { const k = gasta(id, x.usa[id]); if (k < 0) { coste = -1; e.falto[POR_ID[id].i] += x.usa[id]; break; } coste += k; }
            if (coste < 0) { r.sinGenero += x.pvp / 1.1; continue; }
            yield x.seg; lineas.push({id: x.id, n: x.n, q: 1, u: "ud", pvp: red(x.pvp * cfg.precio), iva: IVA_BARRA, coste});
          }
          log("barra", `${c.n > 1 ? c.nombre + " y compañía piden" : c.nombre + " pide"} ${pide.map(x => min(x.n)).join(", ")}`, {c: c.id, w: w.id});
        }});
        c.barra = new Senal(); const ok = yield {s: c.barra, max: paciencia(c) * 1.3}; r.esperas += R.t - t0; r.nEsperas++;
        if (!ok) { cola.splice(cola.indexOf(tarea), 1); r.seVan++; r.seVanEur += suma(pide.map(x => x.pvp / 1.1)); nota(.2); bien = false; log("cola", `${c.nombre} se levanta: nadie atiende la barra`, {c: c.id}); break; }
        yield {s: tarea.s}; hace(c, "come"); yield Math.min(q.log(manana ? 780 : 1250, .4), Math.max(300, finHoy() - R.t + 300));
      }
      if (lineas.length) { const tarea = pon({n: "Cobrar", prio: 1.2, cliente: c, *haz(w) { yield* anda(w, PUNTO("barraT"), 1.3); hace(w, "cobra"); yield 14; cobra(c, lineas, "barra"); yield 8; }}); hace(c, "paga"); yield {s: tarea.s}; c.estado = "barra"; nota(.92); }
      if (mesa) mesa.c = null; else suelta(barraS, c); c.sitio = null; c.sentado[1] = R.t;
    }
    function* soloBarra(c) {
      D.clientes.push(actor(c, ...PUNTO(c.r() < .5 ? "calleI" : "calleD"))); yield* anda(c, PUNTO("puerta"));
      if (cierraYa) return; dentro++; r.entran++; yield* anda(c, PUNTO("dentro")); yield* tapeo(c); yield* anda(c, PUNTO("dentro")); dentro--; yield* anda(c, PUNTO(c.r() < .5 ? "calleI" : "calleD")); hace(c, "fin");
    }

    // -------- recibir género
    function llega(p) {
      const P0 = PROVEEDORES[p.prov];
      pon({n: "Recibir a " + min(P0.n), prio: P0.min_desc < 5 ? 3 : 3.6, *haz(w) {
        const t0 = R.t, v = actor({id: "prov" + p.prov, tipo: "proveedor", nombre: P0.n, n: 1, r: rr, estado: "reparto"}, 4.5, -9); D.clientes.push(v);
        R.lanza((function* () { yield* anda(v, PUNTO("recibe")); hace(v, "entrega"); yield 100 + 22 * p.lineas.length; yield* anda(v, PUNTO("dentro")); yield* anda(v, [4.5, -9]); hace(v, "fin"); })());
        yield* anda(w, [4.2, 1.3]); hace(w, "recibe"); yield 60 + 16 * p.lineas.length; let malas = 0, imp = 0, iva = 0;
        if (P0.frio) { yield 25; log("higiene", `${P0.n}: el género llega a ${(2.4 + rr() * 2.2).toFixed(1).replace(".", ",")} °C`, {w: w.id}); }
        for (const [i, q] of p.lineas) {
          const a = A[i], falla = rr() < .015, n = falla ? Math.max(0, q - a.caja) : q; if (falla) malas++; if (!n) continue;
          const l = {q: n, c: a.coste, cad: a.vida ? e.n + Math.round(a.vida * (a.vida === 1 ? 1 : .8 + rr() * .2)) : 1e9, id: "L" + e.lote++};
          if (a.fam === "pan") { stock[i].sala.push(l); mov(a, n, 0); } else { stock[i].alm.push(l); mov(a, 0, n); }
          imp += n * a.coste; iva += n * a.coste * a.iva;
        }
        r.compras += imp; r.portes += p.portes; r.ivaSop += iva + p.portes * .21; e.sop += iva + p.portes * .21; e.pagar.push({n: e.n + 30, imp: imp * 1 + iva + p.portes * 1.21, prov: p.prov});
        D.recibido.push({t: R.t, prov: p.prov, imp: red(imp), lineas: p.lineas});
        log("genero", `${P0.n} deja ${p.lineas.length} ${p.lineas.length === 1 ? "artículo" : "artículos"} por ${Math.round(imp)} €${malas ? "; faltaba una caja y se apunta en el albarán" : ""}`, {w: w.id, eur: -red(imp)});
        if (p.lineas.length > 1) yield* aRatos(w, 12 * p.lineas.length, PUNTO("almacen"), "Guardar el género", "repone");
        void t0;
      }});
    }

    // -------- caducidades, piezas abiertas
    function caducados() {
      for (const a of A) {
        const s = stock[a.i];
        for (const [zona, ds, da] of [["sala", 1, 0], ["alm", 0, 1]]) s[zona] = s[zona].filter(l => { if (l.cad > e.n) return true; merma(a, l.q, l.q * l.c, "caducado"); mov(a, -l.q * ds, -l.q * da); return false; });
        if (a.corte && s.g > 0) { const seca = s.g * .004; r.merma += seca * a.costeKg / 1000; s.g -= seca; if (e.n - s.dia > a.abierta) { merma(a, s.g, s.g * a.costeKg / 1000, "llevaba demasiado abierto"); s.g = 0; } }
        if (!a.corte && s.abierto > 0 && a.fam === "vino" && e.n - s.abre > 3) { merma(a, Math.round(s.abierto * 100) / 100, s.abierto * a.coste, "botella abierta más de tres días"); s.abierto = 0; }
      }
    }

    // -------- pedidos del cierre
    function pide() {
      const man = fecha(e.n + 1);
      for (const pid in PROVEEDORES) {
        const pv = PROVEEDORES[pid];
        if (pid === "obrador") {
          let nx = e.n + 1; const fm = fecha(nx); if (!franjas(cfg, fm).length) continue;
          const ls = A.filter(a => a.prov === pid).map(a => [a.i, Math.max(2, Math.round(e.prev[a.i] * factorDia(fm) * (cfg.pedido === "ojo" ? 1.3 * (.85 + rr() * .4) : 1.12)))]);
          e.enCamino.push({prov: pid, n: nx, lineas: ls, portes: 0}); continue;
        }
        if (cfg.pedido === "mano") continue;
        if (!pv.pide.includes(f.sem) && !(pv.pide.includes((f.sem + 1) % 7) && !franjas(cfg, man).length && f.sem !== 6)) continue;
        if (e.enCamino.some(x => x.prov === pid && x.pedido === e.n)) continue;
        const hace1 = H0 => hacenFalta(e, pid, H0);
        let [ls, imp] = hace1(7 + pv.plazo + 3); if (!ls.length) continue;
        if (imp < pv.min) [ls, imp] = hace1(17); if (imp < pv.min) [ls, imp] = hace1(24);
        const roto = A.some(a => a.prov === pid && vende(cfg, a) && hayDe(e, a) <= 0); if (imp < pv.min && !roto) continue;
        const n = cuandoLlega(e, pid);
        e.enCamino.push({prov: pid, n, lineas: ls, portes: pv.portes + (imp < pv.min ? 15 : 0), pedido: e.n}); D.pedidos.push({prov: pid, n, imp: red(imp), lineas: ls});
        log("pedido", `Pedido a ${min(pv.n)}: ${ls.length} artículos, ${Math.round(imp)} €. Llega el ${fecha(n).texto}`);
      }
    }
    const factorMes = factorMesDe;
    const factorDia = x => { const dt = x.sem === 0 || x.festivo ? "su" : x.sem === 6 ? "we" : "wd"; return cfg.pedido === "ojo" ? 1 : suma(P.paso[dt]) / suma(P.paso.wd) * (x.sem === 6 ? 1.1 : 1); };

    // -------- el personal
    function* persona(w) {
      for (let b = 0; b < w.bloques.length; b++) {
        const [a, z] = w.bloques[b], llegaT = a * H - rr() * 240; if (R.t < llegaT) yield llegaT - R.t;
        yield* anda(w, PUNTO("puerta")); vivos++; const t0 = R.t; log("personal", `${w.nombre === "Tú" ? "Llegas" : "Llega " + w.nombre}`, {w: w.id}); yield* anda(w, PUNTO("cuadro")); hace(w, "trabaja"); yield 40;
        for (;;) {
          const t = saca(9); if (t) { yield* ejecuta(w, t); continue; }
          if (!reponiendo && porReponer().length && R.t < z * H - 300) { yield* repone(w); continue; }
          const quedaCierre = cierraYa && (dentro > 0 || !ultimo), solo = vivos === 1;
          if (R.t >= z * H && !(quedaCierre && (solo || w.bloques.length - 1 === b))) break;
          if (R.t >= z * H && !solo && !quedaCierre) break;
          yield* anda(w, lugarT(w)); hace(w, "espera"); w.aviso = new Senal(); ociosos.push(w); yield {s: w.aviso, max: 120}; const k = ociosos.indexOf(w); if (k >= 0) ociosos.splice(k, 1);
        }
        vivos--; const hs = (R.t - t0) / H; if (w.id === 0) r.horasDueno += hs; else { r.horasEmp += hs; if (f.sem === 0 || f.festivo) r.horasDomingo += hs; } r.presente += R.t - t0;
        yield* anda(w, PUNTO("dentro")); yield* anda(w, PUNTO("calleI")); hace(w, "fin"); log("personal", w.nombre === "Tú" ? "Sales" : "Sale " + w.nombre, {w: w.id});
      }
    }

    // ======== el guion del día
    let nid = 0; const nuevo = (tipo, t) => { const q = azar(cfg.semilla, e.n, 100 + nid, 3); return {id: nid++, tipo, t, r: q, nombre: T.NOMBRES[(e.n * 5 + nid * 7) % T.NOMBRES.length], n: 1, atendido: new Senal(), cobrando: new Senal(), barra: new Senal()}; };
    if (fr.length) {
      for (const w of gente) { actor(w, ...PUNTO("calleI")); w.tramos = detalle ? [] : null; w.aviso = new Senal(); D.personal.push(w); R.lanza(persona(w)); }
      const a0 = fr[0][0] * H, fin = fr[fr.length - 1][1] * H;
      R.en(a0 - 1.12 * H, () => {
        for (const [n, min, donde, que] of T.APERTURA) fondo(n, min, donde, () => {
          if (que === "caducados") caducados();
          if (que === "repaso") { const v = e.enCamino.filter(p => p.n <= e.n).map(p => min(PROVEEDORES[p.prov].n)), bajo = A.filter(a => a.pvp && vende(cfg, a) && a.fam !== "pan" && hayDe(e, a) <= 0).map(a => a.n);
            log("repaso", `Repaso del día. Hoy llega: ${v.join(", ") || "nada"}. ${bajo.length ? "No queda: " + bajo.slice(0, 4).join(", ") + (bajo.length > 4 ? " y " + (bajo.length - 4) + " más" : "") + "." : "No falta nada."}${dem.ev ? " " + dem.ev[2] + "." : ""}`); }
          if (que === "temperaturas") log("higiene", `Cámara a ${(2.6 + rr()).toFixed(1).replace(".", ",")} °C, vitrina a ${(3.4 + rr() * 1.2).toFixed(1).replace(".", ",")} °C`);
        }, 4);
        if (cfg.envasado) fondo("Cortar y envasar para el día", 25, "cortadora", null, 4.5);
      });
      for (const [n, min, donde, cuando] of T.PERIODICAS) if (cuando(f.sem, f.d, f.m)) R.en(a0 + (.5 + rr() * 1.5) * H, () => fondo(n, min, donde, null, 8));
      for (const [a, b] of fr) { R.en(a * H, () => { abierto = true; cierraYa = false; log("puerta", "Se abre la puerta"); }); if (b * H < fin) R.en(b * H, () => { cierraYa = true; ultimo = true; log("puerta", "Se cierra a mediodía"); }); r.abiertas += b - a; }
      if (fr.length > 1) R.en(fr[1][0] * H - 1200, () => { ultimo = false; });
      // furgonetas
      for (const p of e.enCamino.filter(p => p.n <= e.n)) { let h = PROVEEDORES[p.prov].hora; if (!fr.some(([a, b]) => h > a - .8 && h < b - .3)) h = fr[0][0] + .6; R.en((h + rr() * .5) * H, () => llega(p)); }
      e.enCamino = e.enCamino.filter(p => p.n > e.n);
      // cestas de empresa
      if (f.clave >= "12-09" && f.clave <= "12-22" && cfg.cestas > e.cestasHechas) {
        const quedan = Math.max(1, Math.round((indice("12-22") - e.n % 365) * 6 / 7) + 1), n = Math.ceil((cfg.cestas - e.cestasHechas) / quedan);
        R.en(a0 + H, () => fondo("Montar cestas de empresa", 5 * n, "despacho", () => {
          let hechas = 0; const L = [];
          for (let k = 0; k < n; k++) { const as = T.CESTA.lleva.map(id => POR_ID[id]); if (as.some(a => enSala(stock[a.i]) + enAlm(stock[a.i]) < 1)) break;
            for (const a of as) { const s = stock[a.i], de = s.alm.length ? s.alm : s.sala, [, c] = toma(de, 1); mov(a, de === s.sala ? -1 : 0, de === s.alm ? -1 : 0); L.push({neto: a.pvp / (1 + a.iva) * (1 - T.CESTA.desc), iva: a.iva, c}); } hechas++; r.coste += T.CESTA.caja; }
          for (const l of L) { r.cestas += l.neto; r.iva += l.neto * l.iva; e.rep += l.neto * l.iva; r.coste += l.c; e.caja += l.neto * (1 + l.iva); } e.cestasHechas += hechas;
          if (hechas) log("venta", `Salen ${hechas} cestas para empresas`, {eur: red(suma(L.map(l => l.neto * (1 + l.iva))))}); if (hechas < n) log("falta", `Faltan artículos para ${n - hechas} cestas`);
        }, 5));
      }
      // clientes
      const abreH = h => suma(fr.map(([a, b]) => Math.max(0, Math.min(h + 1, b) - Math.max(h, a)))), horas = suma(fr.map(([a, b]) => b - a));
      for (const [clase, v] of [["tienda", dem.tienda], ["barra", dem.barra]]) {
        const fuera = suma(v.map((q, h) => h >= 8 && h < 23 ? q * (1 - abreH(h)) : 0)); if (clase === "tienda") r.cerrado += fuera * (1 - P.vuelven);
        for (let h = 7; h < 24; h++) {
          const ab = abreH(h); if (!ab) continue; const q = azar(cfg.semilla, e.n, h, clase === "tienda" ? 21 : 22), n = q.poisson(v[h] * ab + fuera * P.vuelven * ab / horas), tr = fr.find(([a, b]) => b > h && a < h + 1), i0 = Math.max(h, tr[0]), i1 = Math.min(h + 1, tr[1]);
          for (let k = 0; k < n; k++) {
            const t = (i0 + q() * (i1 - i0)) * H; if (clase === "barra" && t > tr[1] * H - 1500) continue;
            let c;
            if (clase === "tienda") { const nav = f.clave >= "12-10" && f.clave <= "12-24", id = q.elige(Object.keys(TIPOS), x => TIPOS[x].parte * (f.sem === 6 ? TIPOS[x].sabado || 1 : f.sem === 0 ? TIPOS[x].domingo || 1 : 1) * (nav ? TIPOS[x].navidad || 1 : 1)); c = nuevo(id, TIPOS[id]); }
            else { c = nuevo("tapeo", T.TAPEO); c.n = q.elige([1, 2, 3, 4], x => [0, .25, .5, 0, 0][x]) || 2; }
            R.en(t, () => R.lanza(clase === "tienda" ? cliente(c) : soloBarra(c)));
          }
        }
      }
      // cierre y catas
      const juev = f.sem === 4 && f.d <= 7 * Math.min(cfg.catas, 4), vier = f.sem === 5 && cfg.catas > 4 && f.d <= 7 * (cfg.catas - 4), cata = (juev || vier) && fin >= 20 * H;
      R.en(fin, () => {
        cierraYa = true; log("puerta", "Se cierra la puerta");
        if (cata) {
          const n = clamp(Math.round(16 * (.8 + rr.gauss() * .12)), 6, 16); D.cata = {n, t0: R.t + 600, t1: R.t + 600 + 95 * 60};
          pon({n: "Cata", prio: 3, *haz(w) {
            yield* anda(w, PUNTO("isla2")); hace(w, "trabaja"); yield 900; log("cata", `Empieza la cata: ${n} personas`); yield* anda(w, [3.9, 7.0]); hace(w, "habla"); yield 85 * 60; let coste = 0;
            for (const [id, q] of [["manchego_v", 22], ["cabra", 20], ["romero", 18], ["bellota", 18], ["lomo", 22], ["men_joven", .14], ["men_vieja", .14], ["ucles", .1], ["hogaza", .1]]) { const c = gasta(id, q * n); coste += c > 0 ? c : POR_ID[id].corte ? q * n * POR_ID[id].costeKg / 1000 : q * n * POR_ID[id].coste; }
            const neto = n * 32 * cfg.precio / 1.1; r.catas += neto; r.iva += neto * .1; e.rep += neto * .1; r.coste += coste; e.caja += neto * 1.1; log("venta", `La cata deja ${Math.round(neto * 1.1)} €`, {eur: red(neto * 1.1)});
            const c = nuevo("cata", TIPOS.cocinillas), L = []; for (let k = 0; k < n; k++) if (rr() < .28) { const a = elige(c, "vino"); if (!a) continue; const [h, k2] = toma(stock[a.i].sala, 1); if (h) { mov(a, -1, 0); e.vendido[a.i]++; L.push(linea(a, 1, k2)); } } c.nombre = "La gente de la cata"; if (L.length) cobra(c, L, "tienda");
          }});
        }
        for (const [n, min, donde, que] of T.CIERRE) { if (n.startsWith("Lavavasos") && !cfg.barra) continue; listaCierre.push(fondo(n, min, donde, () => {
          if (que === "arqueo") { const des = red(rr() < .7 ? 0 : rr.gauss() * 3); r.roturas -= des; log("caja", `Caja: ${Math.round(r.efectivo)} € en efectivo y ${Math.round(r.tarjeta)} € con tarjeta. ${des ? (des > 0 ? "Sobran " : "Faltan ") + Math.abs(des).toFixed(2).replace(".", ",") + " €" : "Cuadra"}`); }
          if (que === "pedidos") pide();
        }, que === "pedidos" || que === "arqueo" ? 5 : 5.5)); }
        R.lanza((function* () { for (const t of listaCierre) yield {s: t.s}; ultimo = true; })());
      });
      R.corre();
    } else { e.enCamino.filter(p => p.n <= e.n).forEach(p => { p.n = e.n + 1; }); if (fecha(e.n + 1) && franjas(cfg, fecha(e.n + 1)).length) { R.t = 20 * H; pideCerrado(); } if (cfg.rebajas !== null) caducados(); }
    function pideCerrado() { if (e.enCamino.some(p => p.prov === "obrador" && p.n === e.n + 1)) return; const fm = fecha(e.n + 1); e.enCamino.push({prov: "obrador", n: e.n + 1, portes: 0, lineas: A.filter(a => a.prov === "obrador").map(a => [a.i, Math.max(2, Math.round(e.prev[a.i] * factorDia(fm) * 1.2))])}); }

    // el pan que sobra no vale mañana
    for (const a of A) if (a.fam === "pan") { const s = stock[a.i], q = enSala(s); if (q) { merma(a, q, q * a.coste, "pan de hoy"); if (detalle) D.mov.push([23 * H, a.i, -q, 0]); s.sala = []; } s.abierto = 0; }
    // previsión: lo vendido y lo que faltó
    if (fr.length) for (const a of A) { const v = e.vendido[a.i] + e.falto[a.i] * .8; e.prev[a.i] += .045 * (v / (cfg.pedido === "ojo" ? 1 : Math.max(.3, factorDia(f) * factorMes(e.n))) - e.prev[a.i]); }
    else for (const a of A) if (cfg.pedido === "ojo") e.prev[a.i] *= 1;
    // fama: sube con quien sale contento y baja con quien se harta
    if (nNota > 5) { r.nota = sumNota / nNota; e.fama = clamp(e.fama + (.93 + (r.nota - .93) * 1.1 - .93) * .05 + (1 - e.fama) * .01, .8, 1.15); }
    energia(e, D, r, fr, tm, rr, log, merma);
    cuentas(e, f, fr, r);
    e.n++;
    return D;
  }

  // ------------------------------------------------------------ luz y frío, de cinco en cinco minutos
  function energia(e, D, r, fr, tm, rr, log, merma) {
    const Q = T.EQUIPOS, L = T.LUZ, open = h => fr.some(([a, b]) => h >= a && h < b), gente = fr.length ? h => fr.some(([a, b]) => h >= a - 1.1 && h < b + .8) : () => false;
    let ti = 20, tv = 4, tc = 3, kwh = 0, eur = 0; const usos = {}, serie = [], finde = D.fecha.sem === 0 || D.fecha.sem === 6 || D.fecha.festivo;
    if (!e.averia && rr() < 1 / 900) e.averia = {h: 1 + rr() * 22, vista: false};
    const av = e.averia; let calor = 0;
    for (let k = 0; k < 288; k++) {
      const h = k / 12, to = tm.t(h), ab = open(h), cerca = gente(h), dt = 1 / 12, sol = Math.max(0, Math.sin((h - 7) / 13 * Math.PI)) * (1 - tm.nubes);
      const meta = cerca ? (to > 22 ? 24.5 : 20.5) : null; let clima = 0;
      const libre = ti + ((to - ti) * (.10 + (ab ? .16 : 0)) + (ab ? 1.1 : 0) + sol * .5) * dt; ti = libre;
      if (meta != null && ((to > 22 && libre > meta) || (to <= 22 && libre < meta))) { const falta = meta - libre; ti += clamp(falta, -.5, .5); clima = Math.min(1, Math.abs(clamp(falta, -.5, .5)) * 2.1 + .08); }
      const duty = (b, set) => clamp(b + .022 * (ti - 22) + (ab ? .06 : 0), .15, 1) * (set ? 1 : 1), deshielo = k % 96 < 3, roto = av && h >= av.h && !av.fin;
      tv += (roto ? (ti - tv) * .28 * dt : deshielo ? 6 * dt : (Q.vitrina.pone + (ab ? .5 : 0) - tv) * 2.2 * dt) + (ab ? (rr() - .5) * .2 : 0); tc += (Q.camara.pone + (cerca ? .5 : 0) - tc) * 1.5 * dt + (cerca ? (rr() - .5) * .15 : 0);
      const w = {vitrina: roto ? 0 : Q.vitrina.w * duty(.5), camara: Q.camara.w * duty(.34), nevera: Q.nevera.w * duty(.45), luces: ab ? Q.luces.w : cerca ? Q.luces.w * .5 : 0, rotulo: h > 18 && h < 23.5 || ab ? Q.rotulo.w : 0,
        cafetera: e.cfg.barra && ab ? Q.cafetera.w * .13 : 0, lavavasos: e.cfg.barra && ab ? Q.lavavasos.w * Math.min(.35, r.gente / 260) : 0, clima: Q.clima.w * clima, varios: Q.varios.w};
      let p = 0; for (const x in w) { p += w[x]; usos[x] = (usos[x] || 0) + w[x] * dt / 1000; }
      const precio = finde || h < 8 ? L.valle : (h >= 10 && h < 14) || (h >= 18 && h < 22) ? L.punta : L.llano; kwh += p * dt / 1000; eur += p * dt / 1000 * precio;
      if (roto) { if (tv > 8) calor += dt; const visto = cerca || e.cfg.alarma; if (visto && (e.cfg.alarma ? tv > 6 : h - av.h > .7 || av.dia)) { av.fin = true; av.tirar = calor > 3; } else if (k === 287) av.dia = true; }
      serie.push([+ti.toFixed(1), +tv.toFixed(1), +tc.toFixed(1), Math.round(p), +to.toFixed(1)]);
    }
    r.kwh = kwh; r.luz = (eur + L.potencia * L.kw / 365) * (1 + L.impuesto); D.temps = serie; D.usos = usos;
    if (av && av.fin) {
      let tirado = 0; if (av.tirar) for (const a of T.ARTICULOS) if (a.corte && a.fam === "queso" || a.id === "cecina") { const s = e.stock[a.i], g = s.g * .6; if (g > 0) { tirado += g * a.costeKg / 1000; s.g -= g; } }
      r.merma += tirado; r.roturas += 260; D.averia = {tirado: red(tirado)}; D.log.push({t: 10.2 * H, tipo: "averia", txt: `Avería en la vitrina. ${tirado ? "Se tira género por " + Math.round(tirado) + " €" : "Se ve a tiempo y no se tira nada"}; el técnico cobra 260 €`, eur: -red(tirado + 260)}); e.averia = null;
    }
  }

  // ------------------------------------------------------------ el dinero que entra y sale, y los impuestos
  function cuentas(e, f, fr, r) {
    const cfg = e.cfg, N = P.normas, finMes = f.d === DIAS_MES[f.m - 1], fijos = suma(Object.values(T.FIJOS).map(x => x[1])), sale = (q, n) => { e.caja -= q; if (Math.abs(q) > .5) e.asientos.push([e.n, n, -red(q)]); };
    for (const p of e.pagar.filter(p => p.n <= e.n)) sale(p.imp, "Factura de " + min(PROVEEDORES[p.prov].n)); e.pagar = e.pagar.filter(p => p.n > e.n);
    e.luzMes += r.luz; sale(r.roturas, "Reparaciones y descuadres");
    const jornada = N.coste_jornada / 12, plantilla = cfg.empleados + cfg.media * .5, extra = r.horasDomingo * N.coste_jornada / HORAS_CONVENIO * .5; e.nominas += extra; r.personal = plantilla * N.coste_jornada / 365 + extra;
    const ing = r.tienda + r.barra + r.catas + r.cestas; r.ventas = ing;
    r.alquiler = cfg.alquiler * 12 / 365; r.fijos = fijos * 12 / 365 + ing * .006;
    r.antes = ing - r.coste - r.merma - r.robo - r.probar - r.comision - r.portes - r.luz - r.roturas - r.personal - r.alquiler - r.fijos;
    e.benefMes += r.antes;
    if (f.d === 1) { sale(cfg.alquiler * 1.02, "Alquiler"); e.sop += cfg.alquiler * .21; e.ret = (e.ret || 0) + cfg.alquiler * .19; if (e.deuda > 0 && e.n > e.abreN) { const i = e.deuda * cfg.interes / 12; e.deuda = Math.max(0, e.deuda - (e.letra - i)); e.intereses = (e.intereses || 0) + i; sale(e.letra, "Letra del préstamo"); } }
    if (f.d === 5) { sale(e.luzAnt ? e.luzAnt * 1.21 : 0, "Luz"); e.sop += (e.luzAnt || 0) * .21; }
    r.cuota = 0;
    if (finMes) {
      sale(fijos * 1.21, "Gastos fijos del mes"); e.sop += fijos * .21; e.luzAnt = e.luzMes; e.luzMes = 0;
      const nom = plantilla * jornada + e.nominas; e.nominas = 0; sale(nom * .66, "Nóminas"); if (e.ssAnt) sale(e.ssAnt, "Seguridad Social y retenciones"); e.ssAnt = nom * .34;
      const tramo = N.cuota_autonomo.find(([t]) => t === null || e.benefMes <= t), meses = Math.floor((e.n - e.abreN) / 30.4); r.cuota = cfg.rampa && meses < 12 ? N.tarifa_plana : tramo[1]; sale(r.cuota, "Cuota de autónomo");
      e.benef += e.benefMes - r.cuota; e.benefMes = 0; sale(cfg.sueldo, "Lo que sacas para vivir");
    }
    if ([1, 4, 7, 10].includes(f.m) && f.d === 20) {
      const iva = e.rep - e.sop; if (iva > 0) { sale(iva, "IVA del trimestre"); e.rep = e.sop = 0; } else { e.sop = -iva; e.rep = 0; }
      const amort = (cfg.obra + cfg.equipo + cfg.traspaso) / 10 / 4; e.benef -= amort + (e.intereses || 0); e.intereses = 0; const pago = Math.max(0, e.benef * .20); sale(pago, "IRPF a cuenta"); e.irpf += pago; e.benef = Math.min(0, e.benef); sale(e.ret || 0, "Retención del alquiler"); e.ret = 0;
    }
    r.queda = r.antes - r.cuota; r.caja = e.caja; r.stock = valor(e);
  }

  // ------------------------------------------------------------ un año (o los que sean) de una vez
  function acumula(t, r) { for (const k in r) if (typeof r[k] === "number" && k !== "caja" && k !== "stock" && k !== "nota") t[k] = (t[k] || 0) + r[k]; return t; }
  function* anoPoco(c, {dias = 365, desde = 0, cada = 20} = {}) {
    const e = abre(c, desde), total = NADA(), meses = [], serie = []; let minCaja = e.caja, stock = 0; const ini = e.caja;
    for (let i = 0; i < dias; i++) {
      const d = dia(e), r = d.r, k = Math.floor(e.n - 1 - desde); acumula(total, r); const f = d.fecha, im = f.ano * 12 + f.m - 1 - Math.floor(desde / 365) * 12;
      meses[im] = acumula(meses[im] || NADA(), r); meses[im].cajaFin = e.caja; serie.push([Math.round(r.ventas), Math.round(r.caja), r.entran, Math.round(r.stock)]); if (r.caja < minCaja) minCaja = r.caja; stock += r.stock;
      if (k % cada === cada - 1) yield (i + 1) / dias;
    }
    return {total, meses, serie, minCaja, ini, stock: stock / dias, fama: e.fama, inversion: e.inversion, vendido: e, fin: e.caja, deuda: e.deuda, cfg: e.cfg, letra: e.letra, dias};
  }
  function ano(c, o) { const g = anoPoco(c, o); for (;;) { const x = g.next(); if (x.done) return x.value; } }

  return {abre, dia, ano, anoPoco, config, fecha, indice, franjas, turnos, tiempo, demanda, valor, hayDe, enSala, enAlm, azar, RUTAS: (a, b) => RUTAS(a, b), libre: (x, z) => RUTAS.libre(x, z), ponReparto, repartoMal, leeReparto, escribeReparto, SUELTOS, PARED, FONDO, ORIGEN, propone, encarga, cuandoLlega, MESES, SEMANA, DIAS_MES, temporada, vende, LENTOS, acumula, NADA};
});
