/* Un día de un negocio, cliente a cliente: llega, espera si no hay sitio o nadie libre, se le atiende o se va.
 * Los clientes y su hora salen del simulador de negocios; los sitios, lo que dura cada visita, a cuántos atiende
 * una persona y lo que se aguanta esperando son supuestos. */
(function (raiz) {
  "use strict";
  const H = 3600;
  /* A cuántos clientes lleva a la vez una persona. */
  const ATIENDE = {cafeteria: 12, restaurante: 14, panaderia: 2, super_proximidad: 6, consultoria: 1.5, peluqueria: 1.3, farmacia: 2, moda: 4, floristeria: 2.5, libreria: 4, gimnasio: 10, coworking: 40, ceramica: 4, heladeria: 5, ferreteria: 2.5, dental: 1.5, academia: 16, optica: 1.6, mascotas: 2.5, copas: 15, taller: 1, custom: 3, gourmet: 4};
  const azar = s => { let a = s | 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
  /* Quién hay a cada hora: las horas de trabajo de un año (1.780 por persona, como en el motor) se reparten en los días que se abre.
   * Siempre hay alguien, y lo que sobra de uno se pone en las horas de más gente. Devuelve las 24 horas. */
  function turnos(personas, horas, dias = 25) { const r = Array(24).fill(0), ab = horas.map((v, h) => [v, h]).filter(x => x[0] > 0); for (const [, h] of ab) r[h] = 1; let b = Math.round(personas * 1780 / (dias * 12)) - ab.length; while (b-- > 0 && ab.length) { const x = ab.reduce((m, q) => q[0] / r[q[1]] > m[0] / r[m[1]] ? q : m); r[x[1]]++; } return r; }
  /* o: clientes al día, horas[24] (reparto), sitios (cuántos caben), min (lo que dura la visita), turno, tipo, ticket, semilla */
  function dia(o) {
    const q = azar(o.semilla || 1), caben = Math.max(1, o.sitios), cada = ATIENDE[o.tipo] || 3, atienden = h => Math.max(1, Math.round((o.turno[Math.min(23, h)] || 1) * cada)), libre = Array(caben).fill(-1e9), ocupados = [], cola = [], r = [], llegan = [];
    for (let h = 0; h < 24; h++) { const c = o.clientes * (o.horas[h] || 0), n = Math.floor(c) + (q() < c % 1 ? 1 : 0); for (let i = 0; i < n; i++) llegan.push((h + q()) * H); } llegan.sort((a, b) => a - b);
    const aguante = Math.min(15, Math.max(3, o.min * .4)) * 60;
    for (const t of llegan) { const q = azar(Math.round(t * 7) + (o.semilla || 1)); // lo de cada cliente es suyo: no cambia si hay más o menos gente
      for (const l of [ocupados, cola]) for (let i = l.length - 1; i >= 0; i--) if (l[i] <= t) l.splice(i, 1);
      const est = o.min * 60 * (.6 + q() * .8), gasto = (o.ticket || 0) * (.35 + Math.pow(q(), 1.6) * 1.69), pa = aguante * (.6 + q() * .8), sale = ocupados.slice().sort((a, b) => a - b), ya = ocupados.length, pronto = Math.min(...libre);
      const manos = atienden(Math.floor(t / H)), tope = Math.min(caben, manos);
      // cuándo habrá a la vez un sitio y alguien libre
      const te = Math.max(t, pronto, ya >= tope ? sale[ya - tope] : t), espera = te - t;
      if (espera > pa || cola.length >= 6) { r.push({t, espera: Math.min(pa, 90 + q() * 60), est: 0, i: -1, gasto, va: false, motivo: manos < caben ? "personal" : "sitio", k: r.length, puesto: cola.length}); continue; }
      const lib = []; libre.forEach((v, i) => { if (v <= te) lib.push(i); }); const i = lib[Math.floor(q() * lib.length)], fin = te + est; libre[i] = fin + 12; ocupados.push(fin); if (espera > 0) cola.push(te);
      r.push({t, espera, est, i, gasto, va: true, k: r.length, puesto: espera > 0 ? cola.length - 1 : 0});
    }
    return r;
  }
  /* Cómo va el día a una hora: lo cobrado, quién está y quién se ha ido. */
  function resumen(v, t) {
    const s = {cobrado: 0, atendidos: 0, dentro: 0, esperan: 0, perdidos: 0, dejado: 0, media: 0, personal: 0, horas: Array(24).fill(0)}; let w = 0, n = 0;
    for (const x of v) { if (x.t > t) break; if (!x.va) { if (x.t + x.espera <= t) { s.perdidos++; s.dejado += x.gasto; if (x.motivo === "personal") s.personal++; } else s.esperan++; continue; }
      w += Math.min(x.espera, t - x.t); n++; const fin = x.t + x.espera + x.est; if (x.t + x.espera > t) s.esperan++; else if (fin > t) s.dentro++; else { s.atendidos++; s.cobrado += x.gasto; s.horas[Math.min(23, Math.floor(fin / H))] += x.gasto; } }
    s.media = n ? w / n : 0; return s;
  }
  /* La media de varios días iguales: lo que se pierde por no dar abasto, sin que mande la suerte de uno. */
  function media(o, n = 12) { const s = {perdidos: 0, dejado: 0, media: 0, atendidos: 0, cobrado: 0}; for (let i = 0; i < n; i++) { const r = resumen(dia({...o, semilla: 1000 + i * 17}), 1e9); for (const k in s) s[k] += r[k] / n; } return s; }
  const J = {dia, media, resumen, turnos, ATIENDE}; raiz.TIENDA_JORNADA = J; if (typeof module === "object" && module.exports) module.exports = J;
})(typeof self !== "undefined" ? self : this);
