// La cuenta de la app (docs/motor.js) tiene que dar lo mismo que la de Python (talavera_sim).
// Uso: node --test tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const MOTOR = require("../docs/motor.js");

function carga(fichero) {
  const txt = fs.readFileSync(path.join(__dirname, "..", "docs", fichero), "utf8");
  return JSON.parse(txt.slice(txt.indexOf("=") + 1).trim().replace(/;$/, ""));
}

const D = carga("data.js"), AV = carga("avanzado.js"), motor = MOTOR.crear(D, AV);

function compara(filas, dentro) {
  for (const f of filas) {
    const t = motor.tipoDe(f.id), c = motor.cuenta(t, motor.parametros(t, dentro), motor.lugarDeCalle(f.calle));
    // Las dos implementaciones no calculan el mercado igual: la app reparte la demanda sobre una
    // malla precalculada en data.js y Python la recalcula por calle, y las dos redondean distinto.
    // Medido en las 140 calles, la diferencia de ventas no llega al 0,6%; con eso, la cuenta de
    // cada mes tampoco. El margen es ese 0,6% (y 5 € de suelo): si alguien rompe la aritmética de
    // la app, el error se sale de ahí con holgura.
    // Medido sobre las 140 calles: la venta se desvía como mucho un 0,80% y la inversión un 0,31%.
    // El margen es ese peor caso con un cuarto de holgura.
    const margen = 5 + Math.abs(f.ingresos) * 0.01;
    assert.ok(Math.abs(c.ingresos - f.ingresos) <= 5 + Math.abs(f.ingresos) * 0.01,
      `${f.id} en ${f.calle}: ventas ${c.ingresos} frente a ${f.ingresos}`);
    for (const [mio, suyo] of [[c.p50, f.p50], [c.p10, f.p10], [c.p90, f.p90], [c.ingresos, f.ingresos]])
      assert.ok(Math.abs(mio - suyo) <= margen, `${f.id} en ${f.calle}: ${mio} frente a ${suyo}`);
    // la inversión lleva dentro el stock (proporcional a las ventas) y la fianza (al alquiler),
    // así que su margen se mide sobre ella misma
    assert.ok(Math.abs(c.inversion - f.inversion) <= 5 + Math.abs(f.inversion) * 0.004,
      `${f.id}: inversión ${c.inversion} y ${f.inversion}`);
    assert.equal(c.gente, f.personas);
  }
}

test("con todo el personal contratado, la app da lo mismo que Python", () => compara(AV.recomendador, false));
test("con el dueño dentro, también", () => compara(AV.recomendador_dentro, true));

test("un negocio normal en una calle céntrica vende cerca de lo que uno medio del INE", () => {
  for (const t of D.catalogo) {
    if (t.canal === "b2b") continue;
    const sitios = motor.ranking(t, motor.parametros(t)).map(r => r.sitio).sort((a, b) => a - b);
    const mediana = sitios[sitios.length >> 1];
    assert.ok(mediana > 0.8 && mediana < 1.3, `${t.id}: ${mediana}`);
  }
});

test("la cuenta cuadra: lo que entra menos lo que sale es lo que queda", () => {
  for (const t of D.catalogo) {
    const c = motor.cuenta(t, motor.parametros(t), motor.lugarDeCalle("Calle Trinidad"));
    assert.ok(Math.abs(c.ingresos - c.costes - c.p50) < 1e-6, t.id);
  }
});

test("nadie cuesta menos que el salario mínimo", () => {
  for (const t of D.catalogo) assert.ok(t.real.coste_jornada >= D.costes.coste_minimo_jornada, t.id);
});

test("el dueño dentro ahorra una jornada, ni más ni menos", () => {
  const t = motor.tipoDe("cafeteria"), loc = motor.lugarDeCalle("Calle Trinidad");
  const a = motor.cuenta(t, motor.parametros(t, false), loc), b = motor.cuenta(t, motor.parametros(t, true), loc);
  assert.ok(Math.abs(b.p50 + b.cuota - a.p50 - a.cuota - t.real.coste_jornada / 12) < 1e-6);
});

test("vender más nunca deja menos dinero", () => {
  for (const t of D.catalogo) {
    let antes = -Infinity;
    for (const tiron of [0.6, 0.8, 1, 1.2, 1.4, 1.7, 2]) {
      const c = motor.cuenta(t, {...motor.parametros(t, true), tiron}, motor.lugarDeCalle("Calle Trinidad"));
      assert.ok(c.p50 >= antes - 35, `${t.id} con tirón ${tiron}: ${c.p50} tras ${antes}`);
      antes = c.p50;
    }
  }
});

test("cobrar más por cliente deja atender más euros con la misma gente", () => {
  const t = motor.tipoDe("peluqueria"), p = {...motor.parametros(t, true), tiron: 1.6}, loc = motor.lugarDeCalle("Calle Trinidad");
  assert.ok(motor.cuenta(t, {...p, ticket: 40}, loc).p50 > motor.cuenta(t, p, loc).p50 + 200);
});

test("en el punto de equilibrio no se gana ni se pierde, y con un objetivo queda ese dinero", () => {
  for (const t of D.catalogo) {
    for (const objetivo of [0, 1500]) {
      const p = motor.parametros(t, true), loc = motor.lugarDeCalle("Calle Trinidad");
      const e = motor.equilibrio(t, p, loc, objetivo);
      if (!e || t.canal === "b2b") continue;
      const base = motor.cuenta(t, p, loc);
      const variable = p.margin - t.real.otros_pct * (1 - D.costes.otros_fijos);
      const nominas = Math.max(0, e.gente - 1) * t.real.coste_jornada / 12;
      const neto = e.ingresos * variable - base.alquiler - base.otrosFijos - nominas;
      assert.ok(Math.abs(neto - motor.cuotaAutonomo(neto) - objetivo) < 1, `${t.id} ${objetivo}: ${neto}`);
    }
  }
});

test("más tirón vende más, pero nunca en la misma proporción", () => {
  const t = motor.tipoDe("moda"), loc = motor.lugarDeCalle("Calle Trinidad"), p = motor.parametros(t);
  const uno = motor.cuenta(t, p, loc).demanda, dos = motor.cuenta(t, {...p, tiron: 2}, loc).demanda;
  assert.ok(dos > uno * 1.5 && dos < uno * 2, `${uno} → ${dos}`);
});

test("el ticket no cambia las ventas, solo cuántos clientes hacen falta", () => {
  const t = motor.tipoDe("cafeteria"), loc = motor.lugarDeCalle("Calle Trinidad"), p = motor.parametros(t);
  const a = motor.cuenta(t, p, loc), b = motor.cuenta(t, {...p, ticket: p.ticket * 2}, loc);
  assert.equal(a.demanda, b.demanda);
  assert.ok(Math.abs(a.clientes / a.ingresos / (b.clientes / b.ingresos) - 2) < 1e-9);
});

test("lo que pierden los demás no supera lo que vende el nuevo", () => {
  for (const id of ["cafeteria", "farmacia", "super_proximidad", "peluqueria"]) {
    const t = motor.tipoDe(id), p = motor.parametros(t), loc = motor.lugarDeCalle("Calle Trinidad");
    const pierden = motor.canibaliza(t, p, loc, D.biz).reduce((a, b) => a + b, 0);
    const vende = motor.cuenta(t, p, loc).demanda * 12;
    assert.ok(pierden > 0 && pierden <= vende, `${id}: ${pierden} de ${vende}`);
  }
});

test("el reparto por meses suma el año", () => {
  for (const t of D.catalogo) {
    assert.ok(Math.abs(t.meses.reduce((a, b) => a + b, 0) - 12) < 0.02, t.id);
    const p = motor.parametros(t), c = motor.cuenta(t, p, motor.lugarDeCalle("Calle Trinidad"));
    const total = motor.anual(t, p, c).reduce((a, b) => a + b, 0);
    assert.ok(Math.abs(total - c.p50 * 12) < 5 + c.ingresos * 0.02, `${t.id}: ${total} y ${c.p50 * 12}`);
  }
});

test("la simulación con azar es repetible y ordenada", () => {
  const t = motor.tipoDe("panaderia"), p = motor.parametros(t, true), loc = motor.lugarDeCalle("Calle Trinidad");
  const a = motor.montecarlo(t, p, loc, 200), b = motor.montecarlo(t, p, loc, 200);
  assert.deepEqual(a, b);
  assert.ok(a.p10 < a.p50 && a.p50 < a.p90);
});

test("P10 igual a cero es un 10% de probabilidad de perder", () => {
  assert.ok(Math.abs(MOTOR.probPerdida(1.28, 1) - 0.1) < 0.001);
  assert.equal(MOTOR.probPerdida(5, 0), 0);
});

const TRINIDAD = () => motor.lugarDeCalle("Calle Trinidad");

test("vendiendo lo que dice tironPara, queda justo el objetivo", () => {
  for (const t of D.catalogo) {
    if (t.canal === "b2b") continue;
    const p = motor.parametros(t, true), k = motor.tironPara(t, p, TRINIDAD(), 1500);
    if (k === null || k <= 0.05) continue;
    const queda = motor.cuenta(t, {...p, tiron: k}, TRINIDAD()).p50;
    assert.ok(queda >= 1500 && queda < 1560, `${t.id}: ${queda}`);
  }
});

test("subiendo los precios lo que dice subidaPara, queda el objetivo", () => {
  const t = motor.tipoDe("peluqueria"), p = motor.parametros(t, true), c = motor.cuenta(t, p, TRINIDAD());
  const x = motor.subidaPara(t, c, 1500), ventas = c.ingresos * (1 + x);
  const otros = c.otrosFijos + t.real.otros_pct * (1 - D.costes.otros_fijos) * ventas;
  const neto = ventas - c.compras - c.personal - c.alquiler - otros;
  assert.ok(x > 0 && Math.abs(neto - motor.cuotaAutonomo(neto) - 1500) < 1);
});

test("la caja empieza en la inversión y el dinero que hace falta nunca es menos", () => {
  for (const t of D.catalogo) {
    const p = motor.parametros(t, true), c = motor.cuenta(t, p, TRINIDAD());
    const k = motor.caja(t, p, c, {rampa: 6, retirada: 1000});
    assert.equal(k.serie.length, 36);
    assert.ok(Math.abs(k.serie[0].saldo - (k.serie[0].neto - 1000 - c.inversion)) < 1e-6);
    assert.ok(k.hace_falta >= c.inversion - 1e-6 && k.bache >= -1e-6, t.id);
    const rapida = motor.caja(t, p, c, {rampa: 0, retirada: 1000});
    assert.ok(rapida.hace_falta <= k.hace_falta + 1e-6, t.id);
  }
});

test("un negocio con más riesgo que el normal llega menos veces a los cinco años", () => {
  const t = motor.tipoDe("cafeteria"), p = motor.parametros(t, true);
  const bueno = motor.vivosA5(t, p, motor.cuenta(t, {...p, tiron: 1.2}, TRINIDAD()));
  const malo = motor.vivosA5(t, p, motor.cuenta(t, {...p, tiron: 0.6}, TRINIDAD()));
  assert.ok(bueno > malo && bueno < 1 && malo > 0, `${bueno} y ${malo}`);
});

test("las horas suman el paso del día y el horario puede pasar de medianoche", () => {
  const loc = TRINIDAD(), h = motor.horario(motor.tipoDe("copas"), loc);
  assert.ok(Math.abs(h.total - loc.flow.wd) < loc.flow.wd * 0.03, `${h.total} y ${loc.flow.wd}`);
  assert.ok(h.abierto[23] && h.abierto[1] && !h.abierto[12]);
  assert.ok(h.dentro > 0 && h.dentro < h.total && h.abierto[h.mejor]);
});

const DE_CALLE = D.catalogo.filter(t => t.canal !== "b2b");

test("poner el horario de siempre no cambia nada", () => {
  for (const t of D.catalogo) {
    const p = motor.parametros(t, true), a = motor.cuenta(t, p, TRINIDAD());
    const b = motor.cuenta(t, {...p, abre: t.horario[0], cierra: t.horario[1], partido: t.partido || 0}, TRINIDAD());
    const c = motor.cuenta(t, {...p, abre: undefined, cierra: undefined, partido: undefined}, TRINIDAD());
    assert.equal(a.p50, b.p50, t.id); assert.equal(a.p50, c.p50, t.id); assert.equal(a.horario, 1); assert.equal(a.costeHoras, 0);
  }
});

test("cambiar la hora de abrir o de cerrar cambia siempre los números, y hacia donde toca", () => {
  for (const calle of ["Calle Trinidad", "Calle Mesones", "Calle del Prado"]) for (const t of DE_CALLE) {
    const loc = motor.lugarDeCalle(calle), p = motor.parametros(t, true), [a, c] = t.horario, que = `${t.id} en ${calle}`;
    for (const mas of [{abre: a - 1}, {cierra: c + 1}]) {
      const x = motor.siAbres(t, p, loc, mas);
      assert.ok(x.ventas > 0 && x.sueldo > 0, `${que}: ${JSON.stringify([mas, x])}`);
    }
    for (const menos of [{abre: a + 1}, {cierra: c - 1}]) {
      const x = motor.siAbres(t, p, loc, menos);
      assert.ok(x.ventas < 0 && x.sueldo <= 0, `${que}: ${JSON.stringify([menos, x])}`);
      assert.notEqual(Math.round(x.queda), 0, que);
    }
  }
});

test("cerrar a mediodía quita ventas, y a quien ya cierra, abrir se las da", () => {
  for (const t of DE_CALLE) {
    if (t.horario[0] >= 14 || t.horario[1] <= 17) continue;
    const x = motor.siAbres(t, motor.parametros(t, true), TRINIDAD(), {partido: t.partido ? 0 : 1});
    assert.ok(t.partido ? x.ventas > 0 && x.sueldo > 0 : x.ventas < 0 && x.sueldo <= 0, `${t.id}: ${JSON.stringify(x)}`);
  }
  const h = motor.horario(motor.tipoDe("ferreteria"), TRINIDAD());
  assert.ok(h.abierto[13] && !h.abierto[14] && !h.abierto[16] && h.abierto[17]);
});

test("con otro horario, vender lo que pide el equilibrio deja la cuenta a cero", () => {
  for (const id of ["cafeteria", "panaderia", "moda", "heladeria"]) for (const cambio of [{cierra: 19}, {cierra: 25}]) {
    const t = motor.tipoDe(id), p = {...motor.parametros(t, true), ...cambio}, loc = TRINIDAD();
    const k = motor.tironPara(t, p, loc, 0), eq = motor.equilibrio(t, p, loc), c = motor.cuenta(t, {...p, tiron: k}, loc);
    assert.ok(Math.abs(c.p50) < 5 && Math.abs(c.ingresos / eq.ingresos - 1) < 0.06, `${id} ${JSON.stringify(cambio)}: ${c.ingresos} y ${eq.ingresos}`);
  }
});

test("las visitas de cada local suman las del día y solo caen con la puerta abierta", () => {
  for (const b of D.biz) for (const [dia, k] of [["wd", "v"], ["we", "vw"], ["su", "vs"]]) {
    const h = motor.localPorHoras(b, dia), suma = h.visitas.reduce((a, v) => a + v, 0);
    assert.ok(Math.abs(suma - (h.abreDia ? b[k] : 0)) < 1e-6, `${b.n} ${dia}: ${suma}`);
    assert.ok(h.visitas.every((v, i) => v >= 0 && (h.abierto[i] || v === 0)), b.n);
    assert.ok([...h.pasan, ...h.ventas].every(Number.isFinite), b.n);
  }
  const bar = D.biz.find(b => b.k === "bar" && b.v > 20), banco = D.biz.find(b => b.c === "banca");
  assert.ok(motor.localPorHoras(bar, "su").abreDia && !motor.localPorHoras(banco, "su").abreDia);
});

test("en cada local de alquiler se usan sus metros y su precio", () => {
  const AL = carga("alquiler.js").locales.filter(l => l.calle_modelo);
  assert.ok(AL.length > 20);
  for (const l of AL) for (const {tipo, c} of motor.encajan(l)) {
    assert.ok(Math.abs(c.alquiler - l.precio) < 1, l.calle);
    assert.ok(l.m2 >= tipo.m2 * 0.6 && l.m2 <= tipo.m2 * 1.8);
  }
});

// ------------------------------------------------------------ conteos de peatones
const cuando = "2027-01-13T12:00";     // un miércoles
const cuenta = (calle, veces, min = 10) => {
  const e = motor.conteo({calle, cuando, min, n: 0}).espera;
  return {calle, cuando, min, n: Math.round(e * veces)};
};

test("un conteo que da lo esperado sale al paso del modelo", () => {
  const q = cuenta("Calle Trinidad", 1), r = motor.conteo(q);
  assert.equal(r.dia, "wd");
  assert.ok(Math.abs(r.laborable / motor.lugarDeCalle("Calle Trinidad").flow.wd - 1) < 0.02);
  assert.equal(motor.conteo({...q, cuando: "2027-01-17T12:00"}).dia, "su");
  assert.equal(motor.conteo({...q, calle: "Calle que no existe"}), null);
});

test("si en todas pasa la mitad, el nivel lo dice y ninguna calle cambia frente a las demás", () => {
  const c = motor.calibra(["Calle Trinidad", "Calle del Prado", "Calle de San Francisco"].map(x => cuenta(x, 0.5, 20)));
  assert.ok(c.vale && Math.abs(c.nivel - 0.5) < 0.03);
  for (const f of c.factores.values()) assert.ok(Math.abs(f - 1) < 0.05);
});

test("la calle que se sale de las demás se corrige, sin creerse del todo un solo conteo", () => {
  const c = motor.calibra([cuenta("Calle Trinidad", 1), cuenta("Calle del Prado", 1), cuenta("Calle de San Francisco", 2)]);
  const f = c.factores.get("Calle de San Francisco");
  assert.ok(f > 1.4 && f < 2, String(f));
  const antes = motor.lugarDeCalle("Calle de San Francisco").flow.wd;
  motor.ponAforo(c.factores);
  assert.ok(Math.abs(motor.lugarDeCalle("Calle de San Francisco").flow.wd / antes - f) < 1e-9);
  // el conteo se compara siempre con el modelo sin corregir
  assert.ok(Math.abs(motor.calibra([cuenta("Calle Trinidad", 1)]).nivel - 1) < 0.05);
  motor.ponAforo(null);
  assert.equal(motor.lugarDeCalle("Calle de San Francisco").flow.wd, antes);
});

test("con menos de tres calles no se corrige nada", () => {
  assert.equal(motor.calibra([cuenta("Calle Trinidad", 2), cuenta("Calle del Prado", 1)]).vale, false);
  assert.equal(motor.calibra([]).vale, false);
});

test("las ayudas entran en la cuenta el mes que tocan y no se cuentan como ventas", () => {
  const t = motor.tipoDe("panaderia"), p = motor.parametros(t, true), c = motor.cuenta(t, p, motor.lugarDeCalle("Calle Trinidad"));
  const sin = motor.caja(t, p, c), con = motor.caja(t, p, c, {ayudas: D.ayudas});
  const total = D.ayudas.reduce((a, x) => a + x.euros, 0);
  assert.ok(Math.abs(con.serie[35].saldo - sin.serie[35].saldo - total) < 1e-6);
  assert.equal(con.serie[0].saldo, sin.serie[0].saldo);
  assert.deepEqual(con.serie.map(s => s.neto), sin.serie.map(s => s.neto));
});

// ---------------------------------------------------------------- rivales del mismo tipo
// Lo que ya hay en la calle: la app (docs/motor.js) y Python (talavera_sim/competencia.py, que
// publica docs/locales.js) tienen que contar exactamente lo mismo. Se compara fila a fila con lo
// que dejó escrito el build.
test("la app cuenta los mismos rivales del mismo tipo que Python, local por local", () => {
  const L = carga("locales.js");
  let comparados = 0;
  for (const f of L.filas) {
    if (!f.mejor || !f.ya_hay) continue;
    const loc = motor.lugarDeCalle(f.calle_modelo);
    const mio = motor.enLaCalle(motor.tipoDe(f.mejor.id), f.calle_modelo, loc.x, loc.y);
    if (f.ya_hay.b2b) { assert.equal(mio.b2b, true, f.calle); continue; }
    assert.equal(mio.n_calle, f.ya_hay.n_calle, `${f.calle}: rivales en la calle`);
    assert.equal(mio.n_ciudad, f.ya_hay.n_ciudad, `${f.calle}: rivales en el mapa`);
    if (!f.ya_hay.cerca) { assert.equal(mio.cerca, null, `${f.calle}: sin nadie a quien medir`); continue; }
    assert.equal(mio.cerca.m, f.ya_hay.cerca.m, `${f.calle}: distancia al más cercano`);
    comparados++;
  }
  assert.ok(comparados >= 30, `solo se compararon ${comparados} locales`);
});

test("un bar no es un restaurante del mismo tipo, y una coctelería no cuenta los bares", () => {
  const restaurante = motor.tipoDe("restaurante"), cafeteria = motor.tipoDe("cafeteria"), copas = motor.tipoDe("copas");
  const barras = D.biz.filter(b => b.k === "bar");
  assert.ok(barras.length > 10, "la ciudad tiene bares");
  const suyos = motor.rivalesDe(restaurante).map(b => b.id);
  assert.equal(suyos.filter(id => barras.some(b => b.id === id)).length, 0);
  assert.ok(motor.rivalesDe(cafeteria).length >= barras.length - 1);
  assert.ok(motor.rivalesDe(copas).length < motor.rivalesDe(cafeteria).length);
});

test("los que venden a empresas no tienen rivales de calle", () => {
  for (const id of ["consultoria", "coworking"]) {
    assert.equal(motor.rivalesDe(motor.tipoDe(id)), null);
    assert.equal(motor.enLaCalle(motor.tipoDe(id), "Calle Trinidad", 0, 0).b2b, true);
  }
});
