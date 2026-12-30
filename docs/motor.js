/* Motor de cuentas del simulador, sin nada de pantalla.
 *
 * Es la misma cuenta que talavera_sim/mercado.py y talavera_sim/negocio.py, y la usan todas las
 * pestañas: un negocio en una calle da las mismas cifras se mire donde se mire.
 * tests/motor.test.js lo comprueba contra el ranking que calcula Python.
 *
 * Todo va sin IVA, en euros de noviembre de 2026, antes de impuestos.
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica();
  else raiz.MOTOR = fabrica();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const Z10 = 1.28;                      // percentil 10 de una normal
  const FLUJO = {wd: 6, we: 7, su: 9};   // columna de cada día en los tramos del dataset

  function erfc(x) {           // error menor que 1,2e-7
    const z = Math.abs(x), t = 1 / (1 + 0.5 * z);
    const r = t * Math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 +
      t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 +
      t * (-0.82215223 + t * 0.17087277)))))))));
    return x >= 0 ? r : 2 - r;
  }

  // Probabilidad de acabar en pérdidas si el beneficio es normal: P10 = 0 da el 10%
  function probPerdida(p50, sigma) {
    if (sigma <= 0) return p50 > 0 ? 0 : 1;
    return 0.5 * erfc(p50 / (sigma * Math.SQRT2));
  }

  // Azar con semilla: la misma pregunta da siempre la misma respuesta
  function azar(semilla) {
    let a = semilla >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function crear(D, AV) {
    const M = D.mercado, COSTES = D.costes, SEG = D.seg, NAMES = D.names, BIZ = D.biz;
    const captacion = new Map(((AV && AV.captacion) || []).map(c => [c.calle, c]));
    const claseDeCalle = new Map(D.streets.map(s => [s.name, s.class]));
    let pasoPorCalle = null, aforo = new Map();
    // Lo que corrigen los conteos hechos en la calle: 1 si nadie ha contado en ella
    const correccion = calle => aforo.get(calle) || 1;
    const escala = (f, k) => ({wd: f.wd * k, we: f.we * k, su: f.su * k});

    // ------------------------------------------------------------ tipos y sitios
    const tipoDe = id => D.catalogo.find(c => c.id === id) || D.catalogo[0];

    function parametros(tipo, dentro) {
      return {ticket: tipo.ticket, tiron: 1, m2: tipo.m2, staff: tipo.personal,
              margin: D.margen[tipo.id], dentro: !!dentro, rentOverride: null};
    }

    function pasoMedio(calle, dia) {
      if (!pasoPorCalle) {
        pasoPorCalle = new Map();
        for (const s of SEG) {
          if (s[4] < 0) continue;
          const m = Math.hypot(s[2] - s[0], s[3] - s[1]);
          const a = pasoPorCalle.get(NAMES[s[4]]) || {m: 0, we: 0, su: 0};
          a.m += m; a.we += s[7] * m; a.su += s[9] * m;
          pasoPorCalle.set(NAMES[s[4]], a);
        }
      }
      const a = pasoPorCalle.get(calle);
      return a && a.m ? a[dia] / a.m : 0;
    }

    // La calle entera: su centro y su paso medio. Es lo que usa el ranking.
    function lugarDeCalle(calle) {
      const c = captacion.get(calle);
      if (!c) return null;
      return {x: c.x, y: c.y, street: calle, cls: c.tipo, seg: null,
              flow: escala({wd: c.peatones, we: pasoMedio(calle, "we"), su: pasoMedio(calle, "su")}, correccion(calle))};
    }

    // Un tramo concreto: el que se toca en el mapa.
    function lugarDeTramo(i) {
      const s = SEG[i], calle = s[4] >= 0 ? NAMES[s[4]] : "(sin nombre)";
      return {x: (s[0] + s[2]) / 2, y: (s[1] + s[3]) / 2, street: calle, seg: i,
              cls: claseDeCalle.get(calle) || "barrio",
              flow: escala({wd: s[FLUJO.wd], we: s[FLUJO.we], su: s[FLUJO.su]}, correccion(calle))};
    }

    // ------------------------------------------------------------ ventas
    const cercania = (dx, dy, beta) => Math.exp(-Math.sqrt(dx * dx + dy * dy + M.minima * M.minima) * M.rodeo / beta);
    const betaAPie = (tipo, i) => i < M.vecinos ? tipo.beta : M.beta_aparcado;

    // Lo cerca que queda cada barrio andando y en coche. Es lo caro: se calcula una vez por sitio.
    function campo(tipo, loc) {
      if (tipo.canal === "b2b") return null;
      return {pie: M.puntos.map((p, i) => cercania(p[0] - loc.x, p[1] - loc.y, betaAPie(tipo, i))),
              coche: M.puntos.map(p => cercania(p[0] - loc.x, p[1] - loc.y, M.beta_coche))};
    }

    function efectoPaso(tipo, peatones) {
      const f = Math.pow(Math.max(peatones, 1) / M.paso_normal, M.efecto_paso[tipo.canal]);
      return Math.min(M.tope_paso[1], Math.max(M.tope_paso[0], f));
    }

    // Lo que vende al año uno normal de ese tamaño, por el tirón y por el paso de la calle
    const tironEuros = (tipo, p, loc) =>
      tipo.real.ventas_jornada * p.staff * p.tiron * efectoPaso(tipo, loc.flow.wd);

    // Euros al año: qué parte de lo que gasta cada barrio se lleva este local
    function ventasAno(tipo, p, loc, cmp) {
      const m = M.tipos[tipo.id], c = cmp || campo(tipo, loc), a = tironEuros(tipo, p, loc);
      let pie = 0, coche = 0;
      for (let i = 0; i < m.masa.length; i++) {
        const u1 = a * c.pie[i], u2 = a * c.coche[i];
        pie += m.masa[i] * u1 / (m.pie[i] + u1);
        coche += m.masa[i] * u2 / (m.coche[i] + u2);
      }
      pie *= m.total * M.a_pie / 1e6;
      coche *= m.total * (1 - M.a_pie) / 1e6;
      return {total: pie + coche, pie, coche};
    }

    function ventasEmpresas(tipo, p) {
      if (tipo.b2b.puestos) return tipo.b2b.puestos * Math.min(1, tipo.b2b.ocupacion * p.tiron) * p.ticket / (1 + tipo.iva);
      return tipo.real.ventas_jornada * p.staff * p.tiron / 12;
    }

    const eventosMes = tipo => tipo.eventos
      ? tipo.eventos.por_mes * tipo.eventos.personas * tipo.eventos.ticket / (1 + tipo.iva) : 0;

    // Por día abierto; en gimnasios y academias, socios o alumnos que pagan la cuota
    const clientesDe = (tipo, p, ventasMes) =>
      ventasMes * (1 + tipo.iva) / p.ticket / (tipo.unidad ? 1 : tipo.dias);

    // ------------------------------------------------------------ cuenta
    function alquilerM2(m2, peatones) {
      const a = COSTES.alquiler;
      const e = a.base * Math.pow(m2 / 120, a.metros) * Math.pow(Math.max(peatones, 100) / 2000, a.paso);
      return Math.round(Math.min(a.max, Math.max(a.min, e)) * 100) / 100;
    }

    function cuotaAutonomo(neto) {
      for (const [tope, cuota] of COSTES.cuota_autonomo) if (tope === null || neto <= tope) return cuota;
      return 0;
    }

    // Lo más que atiende una persona al mes. Son clientes: si cobras más a cada uno, son más euros.
    const topePorPersona = (tipo, p) => tipo.real.ventas_jornada * COSTES.holgura / 12 * p.ticket / tipo.ticket;

    function resultado(tipo, p, loc, ingresos, personas) {
      const r = tipo.real, rentM2 = p.rentOverride || alquilerM2(p.m2, loc.flow.wd), alquiler = p.m2 * rentM2;
      const gente = personas || Math.max(p.staff, Math.ceil(ingresos / topePorPersona(tipo, p) * 2 - 1e-9) / 2);
      const nominas = p.dentro ? Math.max(0, gente - 1) : gente;
      const personal = nominas * r.coste_jornada / 12;
      const otrosFijos = r.otros_pct * COSTES.otros_fijos * r.ventas_jornada * p.staff / 12;
      const otros = otrosFijos + r.otros_pct * (1 - COSTES.otros_fijos) * ingresos;
      const bruto = ingresos * p.margin, compras = ingresos - bruto;
      const neto = bruto - alquiler - personal - otros, cuota = cuotaAutonomo(neto);
      const p50 = neto - cuota, sigma = Math.abs(bruto) * COSTES.sigma;
      const obra = p.m2 * tipo.obra_m2, genero = compras * tipo.stock_meses;
      const fianza = alquiler * (COSTES.meses_fianza + COSTES.meses_adelantados);
      return {ingresos, compras, bruto, rentM2, alquiler, gente, nominas, personal, otros, otrosFijos, cuota,
              costes: compras + alquiler + personal + otros + cuota, sigma,
              p50, p10: p50 - Z10 * sigma, p90: p50 + Z10 * sigma, prob: probPerdida(p50, sigma),
              abrir: {obra, equipo: tipo.equipo, genero, fianza}, inversion: obra + tipo.equipo + genero + fianza};
    }

    // Si vendrían más clientes de los que se pueden atender, se contrata o se dejan pasar: lo que
    // deje más dinero.
    function conPlantilla(tipo, p, loc, ingresos) {
      let mejor = resultado(tipo, p, loc, ingresos);
      for (let gente = mejor.gente - 0.5; gente >= p.staff; gente -= 0.5) {
        const otra = resultado(tipo, p, loc, topePorPersona(tipo, p) * gente, gente);
        if (Math.round(otra.p50) > Math.round(mejor.p50)) mejor = otra;
      }
      return mejor;
    }

    function cuenta(tipo, p, loc, cmp) {
      const b2b = tipo.canal === "b2b", eventos = eventosMes(tipo);
      const v = b2b ? null : ventasAno(tipo, p, loc, cmp);
      const demanda = b2b ? ventasEmpresas(tipo, p) : v.total / 12;
      const c = conPlantilla(tipo, p, loc, demanda + eventos), tienda = c.ingresos - eventos;
      const normales = tipo.real.ventas_jornada * p.staff / 12;
      return {...c, tienda, demanda, eventos, normales,
              sitio: b2b ? 1 : demanda / (normales * p.tiron), paso: b2b ? 1 : efectoPaso(tipo, loc.flow.wd),
              aPie: v ? v.pie / v.total : null, clientes: b2b && !tipo.b2b.puestos ? null : clientesDe(tipo, p, tienda)};
    }

    // Ventas al mes para que quede ``objetivo`` (0: ni ganas ni pierdes). Null si no se llega nunca:
    // con márgenes bajos, cada persona de más cuesta más de lo que deja.
    function equilibrio(tipo, p, loc, objetivo = 0) {
      const variable = p.margin - tipo.real.otros_pct * (1 - COSTES.otros_fijos);
      if (variable <= 0) return null;
      if (tipo.b2b && tipo.b2b.puestos) {   // con todos los puestos llenos no se puede vender más
        const lleno = resultado(tipo, p, loc, tipo.b2b.puestos * p.ticket / (1 + tipo.iva), p.staff);
        if (lleno.p50 < objetivo) return null;
      }
      const tramo = COSTES.cuota_autonomo.find(([tope, c]) => tope === null || objetivo + c <= tope);
      const base = resultado(tipo, p, loc, 0, p.staff);
      for (let gente = p.staff; gente <= p.staff + 40; gente += 0.5) {
        const nominas = p.dentro ? Math.max(0, gente - 1) : gente;
        const ingresos = (objetivo + tramo[1] + base.alquiler + base.otrosFijos +
                          nominas * tipo.real.coste_jornada / 12) / variable;
        if (ingresos <= Math.max(gente * topePorPersona(tipo, p), 0) + 1e-6)
          return {ingresos, gente, clientes: tipo.canal === "b2b" && !tipo.b2b.puestos ? null
            : clientesDe(tipo, p, Math.max(0, ingresos - eventosMes(tipo)))};
      }
      return null;
    }

    // Cuánto habría que vender frente a la media del sector (1 = igual) para que quede ``objetivo``.
    // Null si ni vendiendo el triple.
    function tironPara(tipo, p, loc, objetivo, cmp) {
      const c = cmp || campo(tipo, loc), queda = k => cuenta(tipo, {...p, tiron: k}, loc, c).p50;
      let a = 0.05, b = 3;
      if (queda(b) < objetivo) return null;
      if (queda(a) >= objetivo) return a;
      for (let i = 0; i < 24; i++) { const m = (a + b) / 2; if (queda(m) >= objetivo) b = m; else a = m; }
      return b;
    }

    // Cuánto habría que subir los precios, con los mismos clientes y las mismas compras, para que quede
    // ``objetivo``. Negativo: lo que se podrían bajar.
    function subidaPara(tipo, c, objetivo) {
      const tramo = COSTES.cuota_autonomo.find(([tope, q]) => tope === null || objetivo + q <= tope);
      const falta = objetivo + tramo[1] - (c.p50 + c.cuota);
      return falta / (c.ingresos * (1 - tipo.real.otros_pct * (1 - COSTES.otros_fijos)));
    }

    // Beneficio mes a mes: la estacionalidad mueve las ventas, no el alquiler ni las nóminas.
    function anual(tipo, p, c, indices = tipo.meses) {
      const variable = p.margin - tipo.real.otros_pct * (1 - COSTES.otros_fijos);
      const fijo = c.alquiler + c.personal + c.otrosFijos + c.cuota;
      return indices.map(k => c.ingresos * k * variable - fijo);
    }

    // El dinero en la cuenta mes a mes desde que se abre: se empieza vendiendo la mitad y se llega a lo
    // normal en ``rampa`` meses. ``retirada`` es lo que sacas para vivir. ``mes``: 0 es enero.
    // ``ayudas``: [{mes, euros}], lo que se cobra de una vez y no cuenta como venta.
    function caja(tipo, p, c, {rampa = 6, retirada = 0, mes = 0, meses = 36, ayudas = []} = {}) {
      const variable = p.margin - tipo.real.otros_pct * (1 - COSTES.otros_fijos);
      const fijo = c.alquiler + c.personal + c.otrosFijos;
      const serie = [];
      let saldo = -c.inversion;
      for (let i = 0; i < meses; i++) {
        const lleno = rampa > 0 ? Math.min(1, 0.5 + 0.5 * i / rampa) : 1;
        const cuota = i < COSTES.meses_tarifa_plana ? COSTES.tarifa_plana : c.cuota;
        const neto = c.ingresos * lleno * tipo.meses[(mes + i) % 12] * variable - fijo - cuota;
        const ayuda = ayudas.reduce((a, x) => a + (x.mes === i + 1 ? x.euros : 0), 0);
        saldo += neto - retirada + ayuda;
        serie.push({neto, saldo, ayuda});
      }
      const fondo = Math.min(-c.inversion, ...serie.map(s => s.saldo));
      const vuelta = serie.findIndex(s => s.saldo >= 0);
      const primero = serie.findIndex(s => s.neto >= retirada);
      return {serie, hace_falta: -fondo, bache: -fondo - c.inversion,
              mes_fondo: serie.findIndex(s => s.saldo === fondo), mes_vuelta: vuelta < 0 ? null : vuelta + 1,
              mes_cubre: primero < 0 ? null : primero + 1};
    }

    // De cada 100 como este, cuántos llegarían vivos a los cinco años. Parte de los cierres reales del
    // sector (INE) y los mueve según el riesgo calculado aquí frente al de un negocio normal.
    function vivosA5(tipo, p, c) {
      const s = tipo.real.supervivencia;
      if (!s) return null;
      const n = parametros(tipo, p.dentro), normal = resultado(tipo, n, {flow: {wd: M.paso_normal}},
        tipo.real.ventas_jornada * n.staff / 12 + eventosMes(tipo));
      const razon = Math.min(2, Math.max(0.5, Math.sqrt((c.prob + 0.02) / (normal.prob + 0.02))));
      return Math.pow(1 - Math.min(0.9, (1 - Math.pow(s[4], 0.2)) * razon), 5);
    }

    // ------------------------------------------------------------ horario
    // Paso de cada hora en una calle entera o en un tramo, y qué cae dentro del horario del negocio.
    function horario(tipo, loc, dia = "wd", desde = tipo.horario[0], hasta = tipo.horario[1]) {
      const vals = new Array(24).fill(0), col = FLUJO[dia], real = correccion(loc.street);
      const suma = (s, w) => {
        const perfil = D.profiles[s[8]];
        for (let h = 0; h < 24; h++) vals[h] += real * w * s[col] * (perfil ? perfil[h] : 1 / 24);
      };
      if (loc.seg != null) suma(SEG[loc.seg], 1);
      else {
        const i = NAMES.indexOf(loc.street);
        let metros = 0;
        for (const s of SEG) if (s[4] === i) metros += Math.hypot(s[2] - s[0], s[3] - s[1]);
        if (metros) for (const s of SEG) if (s[4] === i) suma(s, Math.hypot(s[2] - s[0], s[3] - s[1]) / metros);
      }
      const abierto = new Array(24).fill(false);
      for (let h = desde; h < hasta; h++) abierto[((h % 24) + 24) % 24] = true;
      const total = vals.reduce((a, b) => a + b, 0), dentro = vals.reduce((a, v, h) => a + (abierto[h] ? v : 0), 0);
      const mejor = vals.reduce((m, v, h) => abierto[h] && (m < 0 || v > vals[m]) ? h : m, -1);
      return {vals, abierto, total, dentro, mejor, punta: vals.indexOf(Math.max(...vals)), desde, hasta};
    }

    // ------------------------------------------------------------ conteos de peatones
    // Un conteo es {calle, cuando: "2027-01-08T11:30", min, n}. Cuántos esperaba el simulador en ese rato, y
    // cuántos serían en un día laborable entero si el rato fue como todos.
    function conteo(q) {
      const guarda = aforo;
      aforo = new Map();        // se compara con el modelo sin corregir
      const loc = lugarDeCalle(q.calle), [fecha, hora] = q.cuando.split("T"), [h, m] = hora.split(":").map(Number);
      const semana = new Date(fecha + "T12:00:00").getDay(), dia = semana === 0 ? "su" : semana === 6 ? "we" : "wd";
      const vals = loc && horario({horario: [0, 24]}, loc, dia).vals;
      aforo = guarda;
      if (!loc) return null;
      let espera = 0;
      for (let t = 0; t < q.min; t++) espera += vals[Math.floor(h + (m + t) / 60) % 24] / 60;
      return {dia, espera, laborable: espera ? loc.flow.wd * q.n / espera : null};
    }

    // Con tres calles o más se separan dos errores: si el simulador pone gente de más o de menos en toda la
    // ciudad (``nivel``, que no cambia qué calle es mejor) y si se equivoca en una calle (``factores``).
    // Un conteo corto o suelto corrige menos: pesa según las personas contadas y las veces.
    function calibra(conteos) {
      const calles = new Map();
      for (const q of conteos) {
        const r = conteo(q);
        if (!r || !(r.espera > 0) || !(q.min > 0)) continue;
        const c = calles.get(q.calle) || {calle: q.calle, n: 0, espera: 0, veces: 0};
        c.n += q.n; c.espera += r.espera; c.veces++;
        calles.set(q.calle, c);
      }
      const filas = [...calles.values()], ln = filas.map(c => Math.log(Math.max(c.n, 0.5) / c.espera)).sort((a, b) => a - b);
      const medio = ln.length ? (ln[(ln.length - 1) >> 1] + ln[ln.length >> 1]) / 2 : 0, factores = new Map();
      for (const c of filas) {
        const error = 1 / Math.max(c.n, 1) + 0.09 / c.veces, peso = 0.36 / (0.36 + error);
        c.laborable = lugarDeCalle(c.calle).flow.wd / correccion(c.calle) * c.n / c.espera;
        c.factor = Math.min(4, Math.max(0.25, Math.exp(peso * (Math.log(Math.max(c.n, 0.5) / c.espera) - medio))));
        factores.set(c.calle, c.factor);
      }
      return {calles: filas, nivel: Math.exp(medio), factores, vale: filas.length >= 3};
    }
    const ponAforo = factores => { aforo = factores || new Map(); };

    // Abrir una hora más: como mucho, ventas en proporción a la gente que pasa en ella; y lo que cuesta
    // tener a una persona esa hora todos los días que se abre.
    function horaExtra(tipo, p, c, h, hora) {
      const variable = p.margin - tipo.real.otros_pct * (1 - COSTES.otros_fijos);
      const ventas = h.dentro ? c.tienda * h.vals[((hora % 24) + 24) % 24] / h.dentro : 0;
      const sueldo = tipo.real.coste_jornada / COSTES.horas_jornada * tipo.dias;
      return {ventas, sueldo, queda: ventas * variable - sueldo};
    }

    // ------------------------------------------------------------ competencia
    function tironDe(tipo, b) {
      if (!b.k) return 0;
      const exacto = tipo.compite[b.k + ":" + b.t], peso = exacto !== undefined ? exacto : tipo.compite[b.k];
      if (!peso) return 0;
      return peso * D.sectores[b.k].ventas * b.e / D.sectores[b.k].ocupados;
    }

    // Euros al año que pierde cada local si abres aquí. Lo que gana el nuevo es exactamente lo que
    // pierden los demás, dibujados o no, así que nunca suma más de lo que vendes.
    function canibaliza(tipo, p, loc, locales, cmp) {
      const m = M.tipos[tipo.id], c = cmp || campo(tipo, loc), a = tironEuros(tipo, p, loc);
      return locales.map(b => {
        const suyo = tironDe(tipo, b);
        if (!suyo) return 0;
        let pierde = 0;
        for (let i = 0; i < m.masa.length; i++) {
          const dx = M.puntos[i][0] - b.x, dy = M.puntos[i][1] - b.y;
          const u1 = a * c.pie[i], u2 = a * c.coche[i];
          pierde += m.masa[i] * (
            M.a_pie * suyo * cercania(dx, dy, betaAPie(tipo, i)) / m.pie[i] * u1 / (m.pie[i] + u1) +
            (1 - M.a_pie) * suyo * cercania(dx, dy, M.beta_coche) / m.coche[i] * u2 / (m.coche[i] + u2));
        }
        return pierde * m.total / 1e6;
      });
    }

    // Todos los supuestos moviéndose a la vez, con semilla fija.
    function montecarlo(tipo, p, loc, n = 600) {
      const rnd = azar(20261230), cmp = campo(tipo, loc), rent = p.rentOverride || alquilerM2(p.m2, loc.flow.wd);
      const gauss = () => Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd());
      const res = [];
      for (let i = 0; i < n; i++) {
        res.push(cuenta(tipo, {...p,
          tiron: p.tiron * Math.exp(0.25 * gauss()),
          margin: Math.min(0.95, Math.max(0.05, p.margin * (1 + 0.08 * gauss()))),
          rentOverride: rent * Math.exp(0.20 * gauss()),
        }, loc, cmp).p50);
      }
      res.sort((a, b) => a - b);
      const q = f => res[Math.floor(f * (n - 1))];
      return {p10: q(0.10), p50: q(0.50), p90: q(0.90), perdida: res.filter(v => v <= 0).length / n};
    }

    // Un negocio en todas las calles del ranking, de mejor a peor en un año normal
    function ranking(tipo, p, cuantas = 140) {
      return [...captacion.keys()].slice(0, cuantas).map(calle => {
        const loc = lugarDeCalle(calle);
        return {calle, loc, ...cuenta(tipo, p, loc)};
      }).sort((a, b) => b.p50 - a.p50);
    }

    // Qué negocios caben en un local de alquiler, con sus metros y su precio, de mejor a peor
    function encajan(local, dentro = true) {
      const loc = lugarDeCalle(local.calle_modelo);
      if (!loc) return [];
      return D.catalogo.filter(t => t.canal !== "b2b" && !["custom", "farmacia"].includes(t.id) &&
          local.m2 >= t.m2 * 0.6 && local.m2 <= t.m2 * 1.8)
        .map(tipo => {
          const p = {...parametros(tipo, dentro), m2: local.m2, rentOverride: local.precio / local.m2};
          return {tipo, p, loc, c: cuenta(tipo, p, loc)};
        }).sort((a, b) => b.c.p50 - a.c.p50);
    }

    return {tipoDe, parametros, lugarDeCalle, lugarDeTramo, campo, ventasAno, cuenta, equilibrio, tironPara,
            conteo, calibra, ponAforo, subidaPara, anual, caja, vivosA5, horario, horaExtra, encajan, canibaliza, montecarlo, ranking, alquilerM2, cuotaAutonomo, efectoPaso, tironDe,
            topePorPersona, calles: [...captacion.keys()]};
  }

  return {crear, probPerdida, FLUJO};
});
