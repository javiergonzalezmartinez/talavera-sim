/* La tienda y la plaza en 3D. Solo dibuja: lo que pasa lo dice motor.js.
 *
 *   const esc = ESCENA.crea(canvas, {alTocar});
 *   esc.ponDia(d);        // el día que devuelve TIENDA_MOTOR.dia(e, {detalle: true})
 *   esc.pinta(t, dt);     // la tienda a las ``t`` segundos desde medianoche
 *
 * Todo se dibuja con código. Cada botella, lata o tarro de las tres baldas de abajo es una unidad del
 * género simulado; lo de las baldas altas es el resto del surtido y no se cuenta.
 */
(function (raiz) {
  "use strict";
  const T = raiz.TIENDA_DATOS, M = raiz.TIENDA_MOTOR, L = T.LOCAL, H = 3600, TAU = Math.PI * 2;
  const {ARTICULOS: A, POR_ID} = T, G = raiz.THREE;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), mezcla = (a, b, k) => a + (b - a) * k;

  // ------------------------------------------------------------ piezas con el color puesto en los vértices
  const _c = new G.Color();
  function pinta(g, color) {
    g = g.index ? g.toNonIndexed() : g; g.deleteAttribute("uv"); _c.set(color); const n = g.attributes.position.count, a = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { a[i * 3] = _c.r; a[i * 3 + 1] = _c.g; a[i * 3 + 2] = _c.b; }
    g.setAttribute("color", new G.BufferAttribute(a, 3)); return g;
  }
  const caja = (w, h, d, color, x = 0, y = 0, z = 0, ry = 0, rx = 0, rz = 0) => { const g = pinta(new G.BoxGeometry(w, h, d), color); if (rx) g.rotateX(rx); if (rz) g.rotateZ(rz); if (ry) g.rotateY(ry); return g.translate(x, y, z); };
  const cil = (r1, r2, h, color, x = 0, y = 0, z = 0, n = 12, rx = 0, rz = 0) => { const g = pinta(new G.CylinderGeometry(r1, r2, h, n), color); if (rx) g.rotateX(rx); if (rz) g.rotateZ(rz); return g.translate(x, y, z); };
  const bola = (r, color, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, n = 12) => pinta(new G.SphereGeometry(r, n, Math.ceil(n * .7)), color).scale(sx, sy, sz).translate(x, y, z);
  const torno = (p, color, n = 10) => pinta(new G.LatheGeometry(p.map(q => new G.Vector2(q[0], q[1])), n), color);
  const une = gs => G.mergeGeometries(gs, false);
  const oscuro = (c, k) => "#" + new G.Color(c).multiplyScalar(k).getHexString(), claro = (c, k) => "#" + new G.Color(c).lerp(new G.Color("#fff"), k).getHexString();

  /* Un artículo por unidades: [geometría, ancho, fondo] */
  function forma(f, c) {
    const crema = "#f2ead8";
    switch (f) {
      case "botella": return [une([torno([[0, 0], [.037, 0], [.037, .19], [.014, .235], [.013, .3], [0, .3]], c), cil(.015, .015, .055, oscuro(c, .5), 0, .285, 0, 8), cil(.0385, .0385, .085, crema, 0, .1, 0, 10)]), .1, .1];
      case "frasca": return [une([torno([[0, 0], [.036, 0], [.036, .13], [.013, .16], [.013, .2], [0, .2]], c), cil(.016, .016, .03, "#2b2b28", 0, .205, 0, 8), cil(.0375, .0375, .06, "#f4e9c4", 0, .07, 0, 10)]), .1, .1];
      case "botellin": return [une([torno([[0, 0], [.03, 0], [.03, .13], [.012, .175], [.012, .22], [0, .22]], c), cil(.014, .014, .012, "#d8b03a", 0, .222, 0, 8), cil(.031, .031, .06, crema, 0, .075, 0, 10)]), .08, .08];
      case "lata": return [une([caja(.15, .24, .1, c, 0, .12, 0), caja(.152, .09, .102, "#f4e9c4", 0, .12, 0), cil(.02, .02, .03, "#c9a227", .04, .255, 0, 8)]), .19, .14];
      case "latita": return [une([caja(.12, .035, .08, c, 0, .018, 0), caja(.09, .002, .05, crema, 0, .037, 0)]), .14, .1];
      case "tarro": return [une([cil(.04, .04, .1, c, 0, .05, 0, 10), cil(.042, .042, .02, "#c9a227", 0, .11, 0, 10), cil(.041, .041, .05, crema, 0, .05, 0, 10)]), .1, .1];
      case "tarrito": return [une([cil(.035, .032, .06, c, 0, .03, 0, 10), cil(.037, .037, .016, "#e7e2d4", 0, .068, 0, 10)]), .09, .09];
      case "caja": return [une([caja(.2, .05, .13, c, 0, .025, 0), caja(.202, .02, .03, "#1f3f8f", 0, .035, 0), caja(.07, .002, .05, crema, 0, .051, 0)]), .23, .15];
      case "tableta": return [une([caja(.08, .16, .014, c, 0, .08, 0, 0, -.2), caja(.081, .05, .015, "#d9a441", 0, .085, 0, 0, -.2)]), .1, .05];
      case "saco": return [une([bola(.075, c, 0, .08, 0, 1, 1.15, .75, 9), cil(.03, .045, .05, claro(c, .3), 0, .17, 0, 8)]), .17, .13];
      case "cajita": return [une([caja(.06, .08, .05, c, 0, .04, 0), caja(.061, .025, .051, "#f0d27a", 0, .045, 0)]), .08, .08];
      case "bolsa": return [une([caja(.11, .17, .05, c, 0, .085, 0), caja(.112, .03, .03, oscuro(c, .6), 0, .175, 0), caja(.075, .07, .052, crema, 0, .08, 0)]), .13, .08];
      case "hogaza": return [une([bola(.12, c, 0, .06, 0, 1, .55, 1, 10), caja(.16, .01, .018, "#ecd3a4", 0, .118, 0, .6)]), .25, .22];
      case "barra": return [bola(.05, c, 0, .035, 0, 1, .75, 3.8, 9), .11, .4];
      case "rueda": return [une([cil(.07, .07, .05, c, 0, .025, 0, 14), cil(.055, .055, .002, crema, 0, .051, 0, 14)]), .16, .16];
      case "plato": return [une([cil(.12, .07, .02, "#f6f3ea", 0, 0, 0, 20), cil(.1, .1, .004, c, 0, .011, 0, 20), cil(.075, .075, .005, "#f6f3ea", 0, .012, 0, 20), cil(.035, .035, .006, "#e3a21a", 0, .013, 0, 12)]).rotateX(1.25).translate(0, .11, 0), .27, .14];
      case "jarra": return [une([torno([[0, 0], [.045, 0], [.06, .06], [.03, .14], [.04, .19], [0, .19]], "#f6f3ea", 12), cil(.061, .061, .02, c, 0, .065, 0, 12), cil(.036, .036, .012, c, 0, .14, 0, 12)]), .17, .15];
      case "azulejo": return [une([caja(.13, .13, .012, "#f6f3ea", 0, .066, 0, 0, -.22), caja(.1, .1, .013, c, 0, .066, .001, 0, -.22), caja(.05, .05, .015, "#1f4fa8", 0, .066, .001, 0, -.22, .78)]), .16, .06];
    }
    return [caja(.1, .1, .1, c, 0, .05, 0), .12, .12];
  }

  // ------------------------------------------------------------ dibujos planos
  function lienzo(w, h, f) { const c = document.createElement("canvas"); c.width = w; c.height = h; f(c.getContext("2d"), w, h); const t = new G.CanvasTexture(c); t.colorSpace = G.SRGBColorSpace; t.anisotropy = 8; return t; }
  const AZUL = "#1f3f8f", OCRE = "#e3a21a", BLANCO = "#f8f5ec";
  const suelo = () => { const t = lienzo(256, 256, (g, w) => { g.fillStyle = "#efe7d6"; g.fillRect(0, 0, w, w); for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { const x = i * 128, y = j * 128; g.fillStyle = (i + j) % 2 ? "#e6dac0" : "#efe7d6"; g.fillRect(x, y, 128, 128);
      g.strokeStyle = "rgba(90,70,40,.18)"; g.lineWidth = 2; g.strokeRect(x, y, 128, 128); g.save(); g.translate(x + 64, y + 64); g.rotate(Math.PI / 4); g.fillStyle = (i + j) % 2 ? "#8fa3c9" : "#d9b566"; g.fillRect(-15, -15, 30, 30); g.fillStyle = "#f3ecda"; g.fillRect(-7, -7, 14, 14); g.restore(); } }); t.wrapS = t.wrapT = G.RepeatWrapping; t.repeat.set(8 / .9, 15 / .9); return t; };
  const losas = () => { const t = lienzo(512, 512, (g, w) => { const r = M.azar(5); for (let i = 0; i < 8; i++) for (let j = 0; j < 16; j++) { const v = 176 + r() * 26; g.fillStyle = `rgb(${v},${v - 5},${v - 14})`; g.fillRect(i * 64 + (j % 2 ? 32 : 0), j * 32, 64, 32); g.fillRect(-32, j * 32, 64, 32); } g.strokeStyle = "rgba(70,60,50,.28)"; g.lineWidth = 1.5; for (let j = 0; j < 16; j++) for (let i = -1; i < 9; i++) g.strokeRect(i * 64 + (j % 2 ? 32 : 0), j * 32, 64, 32); }); t.wrapS = t.wrapT = G.RepeatWrapping; t.repeat.set(12, 12); return t; };
  const cenefa = () => { const t = lienzo(256, 128, (g, w, h) => { g.fillStyle = BLANCO; g.fillRect(0, 0, w, h); for (let i = 0; i < 2; i++) { const x = i * 128 + 64; g.strokeStyle = AZUL; g.lineWidth = 6; g.strokeRect(i * 128 + 3, 3, 122, 122); g.fillStyle = OCRE; g.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4; g.ellipse(x + Math.cos(a) * 26, 64 + Math.sin(a) * 26, 14, 7, a, 0, TAU); g.closePath(); } g.fill(); g.fillStyle = AZUL; g.beginPath(); g.arc(x, 64, 12, 0, TAU); g.fill(); g.fillStyle = "#3f7d4f"; for (const [a, b] of [[-46, -46], [46, -46], [-46, 46], [46, 46]]) { g.beginPath(); g.arc(x + a, 64 + b, 9, 0, TAU); g.fill(); } } }); t.wrapS = t.wrapT = G.RepeatWrapping; return t; };
  const rotulo = (txt, w, h, {fondo = AZUL, tinta = BLANCO, px = 78, marco = OCRE, letra = "'Young Serif', Georgia, serif"} = {}) => lienzo(w, h, (g) => { g.fillStyle = fondo; g.fillRect(0, 0, w, h); if (marco) { g.strokeStyle = marco; g.lineWidth = h * .05; g.strokeRect(h * .07, h * .07, w - h * .14, h * .86); } g.fillStyle = tinta; g.textAlign = "center"; g.textBaseline = "middle"; const ls = txt.split("\n"); g.font = `${px}px ${letra}`; ls.forEach((l, i) => g.fillText(l, w / 2, h / 2 + (i - (ls.length - 1) / 2) * px * 1.15 + px * .04, w * .9)); });
  const pizarra = () => lienzo(512, 640, (g, w, h) => { g.fillStyle = "#23302b"; g.fillRect(0, 0, w, h); g.strokeStyle = "#8a6238"; g.lineWidth = 26; g.strokeRect(0, 0, w, h); g.fillStyle = "#f4efe0"; g.textAlign = "center"; g.font = "46px 'Young Serif', Georgia, serif"; g.fillText("En la barra", w / 2, 82); g.font = "27px 'Instrument Sans', sans-serif"; T.CARTA.filter(c => c.pvp > 3).slice(0, 9).forEach((c, i) => { g.textAlign = "left"; g.fillStyle = "#f4efe0"; g.fillText(c.n, 44, 150 + i * 50, 340); g.textAlign = "right"; g.fillStyle = "#f0c455"; g.fillText(c.pvp.toFixed(2).replace(".", ","), w - 44, 150 + i * 50); }); });

  // ------------------------------------------------------------ personas
  const PIEL = ["#f0c9a4", "#e2b088", "#c98f66", "#f3d3b5", "#a86f4b"], PELO = ["#2a1d16", "#4c3324", "#7a5230", "#b98b4e", "#8d8d8d", "#d9d5cc", "#161616"],
    ROPA = ["#35507a", "#7a2f38", "#4d6b4a", "#c98a3d", "#6a5a86", "#2f6f74", "#a14e3c", "#8b8378", "#d6c9ad", "#26303b", "#b25d74", "#5b7fb0"], PANTALON = ["#2b3442", "#4a4238", "#5c6670", "#1f2226", "#7b6a52", "#38465e"];
  const geoP = {};
  function geosPersona() {
    if (geoP.listo) return geoP;
    geoP.pierna = new G.CapsuleGeometry(.068, .62, 3, 8).translate(0, -.38, 0); geoP.zapato = new G.BoxGeometry(.1, .07, .23).translate(0, -.8, .045); geoP.brazo = new G.CapsuleGeometry(.048, .46, 3, 7).translate(0, -.25, 0);
    geoP.mano = new G.SphereGeometry(.05, 8, 6).translate(0, -.54, 0); geoP.torso = new G.CapsuleGeometry(.165, .36, 4, 12).scale(1.12, 1, .74); geoP.falda = new G.CylinderGeometry(.17, .25, .46, 12);
    geoP.cabeza = new G.SphereGeometry(.118, 14, 11).scale(.93, 1.1, 1); geoP.nariz = new G.SphereGeometry(.018, 6, 5).translate(0, 0, .12); geoP.ojos = une([bola(.014, "#1d1613", -.042, .02, .108, 1, 1.25, .6, 7), bola(.014, "#1d1613", .042, .02, .108, 1, 1.25, .6, 7), caja(.05, .008, .01, "#8f4a3c", 0, -.052, .108)]); geoP.corto = new G.SphereGeometry(.127, 14, 9, 0, TAU, 0, 1.55).scale(.98, 1.08, 1.05).rotateX(-.32);
    geoP.largo = une([pinta(new G.SphereGeometry(.13, 14, 9, 0, TAU, 0, 1.6), "#fff").scale(.98, 1.08, 1.05).rotateX(-.3), pinta(new G.CapsuleGeometry(.09, .16, 3, 8), "#fff").scale(1.1, 1, .6).translate(0, -.12, -.075)]); geoP.mono = une([pinta(new G.SphereGeometry(.127, 14, 9, 0, TAU, 0, 1.55), "#fff").scale(.98, 1.08, 1.05).rotateX(-.32), bola(.05, "#fff", 0, .06, -.14)]);
    geoP.delantal = new G.CylinderGeometry(.196, .215, .62, 12, 1, true, -1.25, 2.5).scale(1.02, 1, .82); geoP.bolsa = une([caja(.24, .28, .11, "#e8dcc0", 0, -.72, 0), caja(.245, .07, .112, AZUL, 0, -.7, 0)]); geoP.toque = new G.CylinderGeometry(.35, .35, 1.85, 6); geoP.listo = 1; return geoP;
  }
  const mats = new Map(), mat = c => { if (!mats.has(c)) mats.set(c, new G.MeshLambertMaterial({color: c})); return mats.get(c); };
  let matV, matInv;
  function persona(q, uniforme) {
    const g = geosPersona(), p = new G.Group(), piel = PIEL[Math.floor(q() * PIEL.length)], ropa = uniforme || ROPA[Math.floor(q() * ROPA.length)], pant = uniforme ? "#23272e" : PANTALON[Math.floor(q() * PANTALON.length)], pelo = PELO[Math.floor(q() * PELO.length)];
    const alto = .92 + q() * .14, m = (geo, ma, x, y, z, a = p) => { const o = new G.Mesh(geo, ma); o.position.set(x, y, z); o.castShadow = true; a.add(o); return o; }, piv = (x, y) => { const o = new G.Group(); o.position.set(x, y, 0); p.add(o); return o; };
    const falda = !uniforme && q() < .24, pi = piv(-.09, .86), pd = piv(.09, .86); for (const x of [pi, pd]) { m(g.pierna, falda ? mat(piel) : mat(pant), 0, 0, 0, x); m(g.zapato, mat("#2a2320"), 0, 0, 0, x); }
    if (falda) m(g.falda, mat(ropa), 0, .78, 0);
    m(g.torso, mat(ropa), 0, 1.14, 0); const bi = piv(-.225, 1.36), bd = piv(.225, 1.36); for (const x of [bi, bd]) { m(g.brazo, mat(ropa), 0, 0, 0, x); m(g.mano, mat(piel), 0, 0, 0, x); }
    const cab = piv(0, 1.61); m(g.cabeza, mat(piel), 0, 0, 0, cab); m(g.nariz, mat(piel), 0, 0, 0, cab); m(g.ojos, matV, 0, 0, 0, cab).castShadow = false; m([g.corto, g.largo, g.mono, g.corto][Math.floor(q() * 4)], mat(pelo), 0, .015, -.008, cab);
    if (uniforme) { const d = m(g.delantal, mat("#e9e1cf"), 0, .93, .012); d.material.side = G.DoubleSide; }
    const bolsa = new G.Mesh(g.bolsa, matV); bolsa.visible = false; bd.add(bolsa); const toque = new G.Mesh(g.toque, matInv); toque.position.y = .92; p.add(toque); p.scale.setScalar(alto);
    p.userData = {pi, pd, bi, bd, cab, bolsa, toque, fase: q() * 9, ang: 0}; return p;
  }
  function postura(p, ac, t, dt, sentado) {
    const u = p.userData, k = Math.min(1, dt * 9), f = t * 7.2 + u.fase, r = t * 1.3 + u.fase; let a = 0, b = 0, c = 0, d = 0, h = 0, y = 0;
    if (ac === "anda") { a = Math.sin(f) * .55; b = -a; c = -a * .7; d = a * .7; y = Math.abs(Math.cos(f)) * .025; }
    else if (sentado) { a = b = -1.35; y = -.13; c = -.5; d = -.55 - Math.max(0, Math.sin(r * .8)) * 1.15; }
    else if (ac === "corta") { c = -1.05; d = -1.1 + Math.sin(t * 9) * .22; h = .35; } else if (ac === "cobra") { c = -.9 + Math.sin(t * 6) * .12; d = -1.05 - Math.sin(t * 6) * .12; h = .25; }
    else if (ac === "sirve") { c = -1; d = -1.35 + Math.sin(t * 3) * .25; h = .15; } else if (ac === "trabaja" || ac === "repone" || ac === "recibe" || ac === "entrega") { c = -.9 + Math.sin(t * 3.4) * .35; d = -.9 - Math.sin(t * 3.4) * .35; h = .2; }
    else if (ac === "coge") { d = -1.7; } else if (ac === "paga") { d = -1.2; } else if (ac === "come") { d = -.6 - Math.max(0, Math.sin(r)) * 1.2; c = -.3; } else if (ac === "pide") { d = -.7 + Math.sin(t * 2.2) * .3; } else if (ac === "habla") { c = -.8 + Math.sin(t * 2) * .4; d = -.8 + Math.sin(t * 2.6 + 1) * .4; }
    else { c = Math.sin(r) * .05; d = -c; h = ac === "mira" ? Math.sin(r * .7) * .18 : 0; }
    u.pi.rotation.x = mezcla(u.pi.rotation.x, a, k); u.pd.rotation.x = mezcla(u.pd.rotation.x, b, k); u.bi.rotation.x = mezcla(u.bi.rotation.x, c, k); u.bd.rotation.x = mezcla(u.bd.rotation.x, d, k); u.cab.rotation.x = mezcla(u.cab.rotation.x, h, k); u.cab.rotation.y = ac === "mira" ? Math.sin(r * .9) * .5 : 0;
    p.position.y = y;
  }
  /* Dónde está y qué hace alguien a las t. Null si no está. */
  function donde(pista, t) {
    if (!pista || t < pista[0][0] || t > pista[pista.length - 1][0] + 1) return null;
    let a = 0, b = pista.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (pista[m][0] <= t) a = m; else b = m - 1; }
    const p = pista[a], n = pista[a + 1]; if (p[3] === "fin" || p[3] === "fuera" && !(n && n[0] - p[0] < 1)) return null;
    if (p[3] === "anda" && n) { const k = clamp((t - p[0]) / Math.max(.001, n[0] - p[0]), 0, 1); return {x: mezcla(p[1], n[1], k), z: mezcla(p[2], n[2], k), ac: "anda", ang: Math.atan2(n[1] - p[1], n[2] - p[2])}; }
    return {x: p[1], z: p[2], ac: p[3], ang: null};
  }
  function mira(x, z, ac, personal) {          // hacia dónde se mira parado
    if (z < 0) return ac === "mira" ? 0 : Math.PI; if (personal && x > 6.5) return ac === "corta" && z < 5 ? Math.PI / 2 : -Math.PI / 2; if (x > 4.2 && x < 5.6) return Math.PI / 2;
    if (x < 1.7 && z < 9.3) return -Math.PI / 2; if (z >= 9.3 && z < 10.4) return 0; if (x > 6.4 && z < 2.4) return Math.PI / 2; if (z > 10.4) return x < 2 ? Math.PI : -Math.PI / 2; return -Math.PI / 2;
  }

  // ============================================================ la escena
  function crea(canvas, {alTocar} = {}) {
    const movil = Math.min(innerWidth, innerHeight) < 600, quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const ren = new G.WebGLRenderer({canvas, antialias: true, powerPreference: "high-performance"}); ren.setPixelRatio(Math.min(devicePixelRatio || 1, movil ? 1.75 : 2)); ren.shadowMap.enabled = true; ren.shadowMap.type = G.PCFSoftShadowMap; ren.toneMapping = G.ACESFilmicToneMapping; ren.toneMappingExposure = 1.12;
    const sc = new G.Scene(), cam = new G.PerspectiveCamera(42, 1, .1, 160), ctl = new G.OrbitControls(cam, canvas);
    ctl.enableDamping = true; ctl.dampingFactor = .09; ctl.maxPolarAngle = 1.5; ctl.minDistance = 1.6; ctl.maxDistance = 34; ctl.zoomSpeed = .8;
    matV = new G.MeshLambertMaterial({vertexColors: true}); matInv = new G.MeshBasicMaterial({visible: false}); const brillo = new G.MeshStandardMaterial({vertexColors: true, roughness: .35, metalness: .05});
    const cristal = new G.MeshStandardMaterial({color: "#cfe6ec", transparent: true, opacity: .2, roughness: .05, metalness: .1, depthWrite: false, side: G.DoubleSide});
    const cielo = new G.Color(), hemi = new G.HemisphereLight("#ffffff", "#8a7a66", 1); sc.add(hemi); const sol = new G.DirectionalLight("#fff3dd", 2); sol.castShadow = true; sol.shadow.mapSize.set(movil ? 1024 : 2048, movil ? 1024 : 2048);
    Object.assign(sol.shadow.camera, {left: -14, right: 14, top: 16, bottom: -16, near: 1, far: 70}); sol.shadow.bias = -.0004; sol.shadow.normalBias = .03; sol.target.position.set(4, 0, 4); sc.add(sol, sol.target); sc.background = cielo; sc.fog = new G.Fog(cielo, 45, 110);
    const focos = [[2, 3.1, 4], [6.2, 3.1, 5], [4.5, 3.1, 8.8], [3, 3.1, 12.8]].map(([x, y, z]) => { const l = new G.PointLight("#ffd9a0", 0, 11, 1.6); l.position.set(x, y, z); sc.add(l); return l; });
    const pon = (geo, ma = matV, {sombra = true, recibe = true, a = sc} = {}) => { const m = new G.Mesh(geo, ma); m.castShadow = sombra; m.receiveShadow = recibe; a.add(m); return m; };

    // ---------------- la plaza
    const plaza = new G.Group(), fachadas = new G.Group(), arriba = new G.Group(); sc.add(plaza, fachadas, arriba);
    const matSuelo = new G.MeshStandardMaterial({map: losas(), roughness: .92}), sp = new G.Mesh(new G.CircleGeometry(46, 48).rotateX(-Math.PI / 2).translate(4, -.02, -10), matSuelo); sp.receiveShadow = true; plaza.add(sp);
    const farolas = [], ventanas = [];
    function edificio(x, z, w, d, plantas, color, ry, sem, grupo = plaza) {
      const g = new G.Group(), q = M.azar(sem, 77), alto = 3.6 + plantas * 3.1, gs = [caja(w, alto, d, color, 0, alto / 2, 0), caja(w + .3, .28, d + .3, claro(color, .5), 0, alto + .1, 0), caja(w + .16, .16, d + .16, claro(color, .5), 0, 3.6, 0), caja(w + .6, .12, d + .8, "#a9573b", 0, alto + .34, 0)], n = Math.max(2, Math.floor(w / 2.1)), luz = [];
      for (let p = 0; p < plantas; p++) for (let i = 0; i < n; i++) { const vx = (i + .5) / n * w - w / 2, vy = 4.1 + p * 3.1 + 1; gs.push(caja(1.12, 2.1, .1, claro(color, .6), vx, vy, d / 2)); (q() < .55 ? luz : gs).push(caja(.84, 1.85, .14, "#39434d", vx, vy, d / 2 + .01)); if (p < 2) { gs.push(caja(1.4, .08, .42, "#d8d0c0", vx, vy - 1.05, d / 2 + .2)); for (let k = 0; k < 7; k++) gs.push(caja(.025, .8, .025, "#22262b", vx - .63 + k * .21, vy - .62, d / 2 + .38)); gs.push(caja(1.32, .04, .04, "#22262b", vx, vy - .22, d / 2 + .38)); } }
      for (let i = 0; i < Math.max(1, Math.floor(w / 4)); i++) { const m = Math.max(1, Math.floor(w / 4)), vx = (i + .5) / m * w - w / 2, col = ["#6f2f36", "#2f5d50", "#3b4b63", "#8a6a3a"][Math.floor(q() * 4)]; gs.push(caja(w / m - .7, 2.5, .12, "#2b3138", vx, 1.3, d / 2), caja(w / m - .5, .5, .2, col, vx, 2.85, d / 2 + .04)); if (q() < .6) gs.push(caja(w / m - .6, .05, 1.1, claro(col, .25), vx, 2.62, d / 2 + .55, 0, .3)); }
      const m = pon(une(gs), matV, {a: g}); if (luz.length) { const mv = new G.MeshLambertMaterial({vertexColors: true, emissive: "#ffbf6b", emissiveIntensity: 0}); ventanas.push(mv); pon(une(luz), mv, {a: g, sombra: false}); }
      g.position.set(x, 0, z); g.rotation.y = ry; grupo.add(g); return g;
    }
    // Al otro lado, el edificio del reloj. Es un decorado: el de verdad no es una copia de este.
    const er = edificio(4.5, -27, 11, 7, 3, "#e9dcc0", 0, 3); const torre = new G.Group(); pon(une([caja(3.6, 3.6, 3.2, "#efe4cc", 0, 14.7, 1.7), caja(4, .3, 3.6, "#d8c9a8", 0, 16.6, 1.7), cil(.3, 1.9, 1.7, "#7f4a35", 0, 17.6, 1.7, 4), bola(.18, OCRE, 0, 18.6, 1.7)]), matV, {a: torre});
    const esfera = new G.Mesh(new G.CircleGeometry(1.28, 40), new G.MeshBasicMaterial({map: lienzo(512, 512, (g, w) => { g.fillStyle = "#fbf8ee"; g.beginPath(); g.arc(256, 256, 256, 0, TAU); g.fill(); g.strokeStyle = AZUL; g.lineWidth = 22; g.beginPath(); g.arc(256, 256, 238, 0, TAU); g.stroke(); g.fillStyle = "#222"; g.font = "bold 58px Georgia, serif"; g.textAlign = "center"; g.textBaseline = "middle"; "XII,I,II,III,IIII,V,VI,VII,VIII,IX,X,XI".split(",").forEach((n, i) => { const a = i * Math.PI / 6; g.fillText(n, 256 + Math.sin(a) * 188, 256 - Math.cos(a) * 188); }); })})); esfera.position.set(0, 14.8, 3.32); torre.add(esfera);
    const agujaH = new G.Mesh(new G.BoxGeometry(.13, .72, .03).translate(0, .3, 0), new G.MeshBasicMaterial({color: "#1b1b1b"})), agujaM = new G.Mesh(new G.BoxGeometry(.08, 1.05, .03).translate(0, .45, 0), new G.MeshBasicMaterial({color: "#1b1b1b"})); agujaH.position.set(0, 14.8, 3.35); agujaM.position.set(0, 14.8, 3.38); torre.add(agujaH, agujaM); er.add(torre);
    edificio(-8.5, -25, 11, 7, 3, "#d9a97c", .3, 9); edificio(17.5, -25, 11, 7, 3, "#c8ccd0", -.34, 14); edificio(-17, -13, 12, 7, 2, "#e6d6b4", 1.25, 21); edificio(26.5, -13, 12, 7, 3, "#d3b190", -1.25, 27);
    edificio(-7, 4, 13, 8, 3, "#ead9b6", Math.PI, 33, fachadas); edificio(15.2, 4, 13, 8, 2, "#cfa67f", Math.PI, 39, fachadas);
    // con la tienda abierta por arriba, las casas de al lado se quedan en su planta
    const planta = new G.Group(); sc.add(planta); pon(une([caja(12.6, .5, 15.2, "#b3a084", -6.55, .25, 7.5), caja(12.6, .5, 15.2, "#ab967a", 14.55, .25, 7.5), caja(33.4, .5, 5, "#ab9a80", 4, .25, 17.8), caja(12.9, .06, 15.4, "#c6b598", -6.6, .5, 7.5), caja(12.9, .06, 15.4, "#bfac90", 14.6, .5, 7.5), caja(33.6, .06, 5.1, "#c0b096", 4, .5, 17.9)]), matV, {a: planta});
    for (const [x, z] of [[-4.5, -7], [12.5, -7], [-2, -17], [11, -17.5]]) { pon(une([cil(.05, .09, 3.6, "#22282c", x, 1.8, z, 8), cil(.2, .12, .4, "#f6e6bd", x, 3.75, z, 6), cil(.05, .24, .2, "#22282c", x, 4.05, z, 6), cil(.16, .2, .3, "#22282c", x, .15, z, 8)]), matV, {a: plaza}); const l = new G.PointLight("#ffcf8a", 0, 13, 1.7); l.position.set(x, 3.8, z); plaza.add(l); farolas.push(l); }
    for (const [x, z] of [[-7.5, -11], [15.5, -11.5], [4.5, -19.5]]) { const q = M.azar(x * 10, 3), gs = [cil(.1, .15, 2.3, "#6b4b33", x, 1.15, z, 8), cil(.75, .7, .3, "#b9b0a0", x, .15, z, 12)]; for (let i = 0; i < 6; i++) gs.push(bola(.75 + q() * .4, ["#5f7f3d", "#6f8f48", "#557438"][i % 3], x + (q() - .5) * 1.5, 2.8 + q() * 1.2, z + (q() - .5) * 1.5, 1, .85, 1, 9)); pon(une(gs), matV, {a: plaza}); }
    for (const [x, z, r] of [[-3, -10.5, 0], [11.5, -10.5, 0], [1, -15, .2]]) pon(une([caja(1.7, .07, .45, "#8a6238", 0, .46, 0), caja(1.7, .35, .06, "#8a6238", 0, .75, -.2, 0, -.2), caja(.08, .46, .42, "#2a2e33", -.7, .23, 0), caja(.08, .46, .42, "#2a2e33", .7, .23, 0)]).rotateY(r).translate(x, 0, z), matV, {a: plaza});
    // luces de Navidad
    const nav = new G.Group(); { const p = [], c = []; for (let k = 0; k < 5; k++) for (let i = 0; i <= 46; i++) { const a = i / 46, x = -9 + a * 27; p.push(x, 6.8 - Math.sin(a * Math.PI) * 1.5, -5 - k * 3.4); _c.set([OCRE, "#ffffff", "#7fb0ff"][(i + k) % 3]); c.push(_c.r, _c.g, _c.b); } const g = new G.BufferGeometry(); g.setAttribute("position", new G.Float32BufferAttribute(p, 3)); g.setAttribute("color", new G.Float32BufferAttribute(c, 3)); nav.add(new G.Points(g, new G.PointsMaterial({size: .2, vertexColors: true}))); } plaza.add(nav);

    // ---------------- el local
    const sl = new G.Mesh(new G.PlaneGeometry(8, 15).rotateX(-Math.PI / 2).translate(4, .005, 7.5), new G.MeshStandardMaterial({map: suelo(), roughness: .55})); sl.receiveShadow = true; sc.add(sl);
    const pared = "#f4ecdc", muros = {izq: new G.Group(), der: new G.Group(), fondo: new G.Group(), frente: new G.Group(), tabique: new G.Group()}; for (const k in muros) sc.add(muros[k]);
    const cen = cenefa(), banda = (w, h, x, y, z, ry, a, rep = w / .3) => { const t = cen.clone(); t.needsUpdate = true; t.repeat.set(rep / 2, 1); const m = new G.Mesh(new G.PlaneGeometry(w, h), new G.MeshStandardMaterial({map: t, roughness: .3})); m.position.set(x, y, z); m.rotation.y = ry; m.receiveShadow = true; a.add(m); };
    pon(caja(.12, 3.4, 15, pared, -.06, 1.7, 7.5), matV, {a: muros.izq}); banda(15, .15, .005, 2.6, 7.5, Math.PI / 2, muros.izq); pon(caja(.12, 3.4, 15, pared, 8.06, 1.7, 7.5), matV, {a: muros.der}); banda(6.3, .6, 7.99, 1.4, 7.1, -Math.PI / 2, muros.der, 6.3 / .3); pon(caja(8.24, 3.4, .12, pared, 4, 1.7, 15.06), matV, {a: muros.fondo});
    pon(une([caja(3.85, 3.4, .1, pared, 1.925, 1.7, 10.45), caja(1.6, 3.4, .1, pared, 5.75, 1.7, 10.45), caja(.5, 3.4, .1, pared, 7.75, 1.7, 10.45), caja(4.2, 1.1, .1, pared, 5.9, 2.85, 10.45)]), matV, {a: muros.tabique});
    const piz = new G.Mesh(new G.PlaneGeometry(.95, 1.2), new G.MeshLambertMaterial({map: pizarra()})); piz.position.set(5.75, 1.75, 10.39); piz.rotation.y = Math.PI; muros.tabique.add(piz);
    // fachada
    const madera = "#7b4f2c"; pon(une([caja(.34, 3.4, .3, "#cbbd9f", .1, 1.7, 0), caja(.34, 3.4, .3, "#cbbd9f", 7.9, 1.7, 0), caja(8.24, .5, .3, "#cbbd9f", 4, 3.35, 0), caja(.1, 2.5, .16, madera, 3.3, 1.25, 0), caja(.1, 2.5, .16, madera, 4.7, 1.25, 0), caja(1.5, .1, .16, madera, 4, 2.5, 0), caja(3.0, .5, .18, madera, 1.78, .25, 0), caja(3.0, .5, .18, madera, 6.22, .25, 0), caja(3.0, .08, .16, madera, 1.78, 2.5, 0), caja(3.0, .08, .16, madera, 6.22, 2.5, 0)]), matV, {a: muros.frente}); banda(2.6, .3, 1.78, .25, -.095, Math.PI, muros.frente); banda(2.6, .3, 6.22, .25, -.095, Math.PI, muros.frente);
    const cr = (w, h, x, y, z, ry = 0, a = sc) => { const m = new G.Mesh(new G.PlaneGeometry(w, h), cristal); m.position.set(x, y, z); m.rotation.y = ry; a.add(m); return m; }; cr(2.95, 1.98, 1.78, 1.48, 0, 0, muros.frente); cr(2.95, 1.98, 6.22, 1.48, 0, 0, muros.frente);
    const hojas = [cr(.68, 2.4, 3.66, 1.22, 0, 0, muros.frente), cr(.68, 2.4, 4.34, 1.22, 0, 0, muros.frente)];
    const rot = new G.Mesh(new G.PlaneGeometry(5.4, .62), new G.MeshBasicMaterial({map: rotulo("La Despensa del Reloj", 1390, 160, {px: 92})})); rot.position.set(4, 2.9, -.17); rot.rotation.y = Math.PI; muros.frente.add(rot);
    { const gs = []; for (let i = 0; i < 24; i++) gs.push(caja(8 / 24, .03, 1.15, i % 2 ? BLANCO : AZUL, 8 * (i + .5) / 24, 3.38, -.68, 0, -.38)); pon(une(gs), matV, {a: muros.frente}); }
    edificioArriba(); function edificioArriba() { const gs = [caja(8.24, 9.6, .4, "#f0e2c4", 4, 8.2, .1), caja(8.5, .3, .7, "#d9c9a4", 4, 13.1, 0), caja(8.4, .18, .55, "#d9c9a4", 4, 3.72, -.05)], luz = []; for (let p = 0; p < 3; p++) for (let i = 0; i < 3; i++) { const x = 1.5 + i * 2.5, y = 5.4 + p * 3; gs.push(caja(1.24, 2.2, .1, "#fbf4e2", x, y, -.12), caja(1.5, .09, .5, "#d8d0c0", x, y - 1.12, -.35)); luz.push(caja(.92, 1.9, .14, "#39434d", x, y, -.14)); for (let k = 0; k < 8; k++) gs.push(caja(.025, .85, .025, "#22262b", x - .68 + k * .194, y - .66, -.55)); gs.push(caja(1.42, .04, .04, "#22262b", x, y - .24, -.55)); } pon(une(gs), matV, {a: arriba}); const mv = new G.MeshLambertMaterial({vertexColors: true, emissive: "#ffbf6b", emissiveIntensity: 0}); ventanas.push(mv); pon(une(luz), mv, {a: arriba}); }

    // ---------------- muebles
    const roble = "#a8743f", nogal = "#6f4526", TOCA = [];
    const marca = (m, info) => { m.userData.info = info; TOCA.push(m); return m; };
    const MU = L.muebles, huecos = {};
    for (const id in MU) {
      const m = MU[id]; if (id === "vitrina") continue; const gs = [], lado = m.mira === "x" ? "x" : m.mira === "-x" ? "-x" : m.mira === "-z" ? "-z" : "isla", cx = m.x + m.w / 2, cz = m.z + m.d / 2, largo = lado === "-z" ? m.w : m.d, hondo = lado === "-z" ? m.d : m.w, bs = [];
      if (m.isla) { gs.push(caja(m.w, .06, m.d, roble, cx, m.h, cz), caja(m.w - .1, .05, m.d - .1, roble, cx, .3, cz), caja(m.w * .55, .05, m.d * .6, nogal, cx, m.h + .24, cz)); for (const a of [-1, 1]) for (const b of [-1, 1]) gs.push(caja(.08, m.h, .08, nogal, cx + a * (m.w / 2 - .08), m.h / 2, cz + b * (m.d / 2 - .08))); bs.push({y: m.h + .03, x0: m.x + .05, x1: m.x + m.w - .05}, {y: m.h + .265, alta: 1}); }
      else {
        const frio = id === "nevera", col = frio ? "#30363c" : nogal, T1 = lado === "-z", W = (a, b, c, k, u, y, v) => T1 ? caja(a, b, c, k, cx + u, y, cz + v) : caja(c, b, a, k, cx + v, y, cz + u), atras = lado === "x" ? -1 : 1;
        gs.push(W(largo, m.h, .03, frio ? "#dfe6e8" : oscuro(roble, .72), 0, m.h / 2, atras * (hondo / 2 - .015)), W(.05, m.h, hondo, col, -largo / 2 + .025, m.h / 2, 0), W(.05, m.h, hondo, col, largo / 2 - .025, m.h / 2, 0), W(largo, .06, hondo, col, 0, m.h, 0), W(largo, .12, hondo, col, 0, .06, 0)); if (largo > 2.2) gs.push(W(.04, m.h, hondo, col, 0, m.h / 2, 0));
        for (let b = 0; b < m.baldas; b++) { const y = .14 + b * (m.h - .2) / m.baldas; if (b) gs.push(W(largo - .06, .03, hondo - .03, frio ? "#aeb9bd" : roble, 0, y - .015, 0)); if (!frio && b) gs.push(W(largo - .1, .035, .008, "#fbf6e8", 0, y - .02, -atras * (hondo / 2 - .01))); bs.push({y, alto: (m.h - .2) / m.baldas}); }
        if (frio) { const c = cr(m.d, m.h - .15, m.x, m.h / 2 + .03, cz, Math.PI / 2); c.renderOrder = 2; }
      }
      marca(pon(une(gs)), {mueble: id}); huecos[id] = {m, lado, largo, hondo, bs, cx, cz};
    }
    // las unidades: una malla por artículo con tantas copias como quepan
    const mallas = [], decor = [], O = new G.Object3D(); const FILAS = {botella: 1, frasca: 1, botellin: 2, tarro: 1, tarrito: 2, latita: 1, lata: 1, caja: 1, tableta: 4, saco: 2, cajita: 4, bolsa: 3, hogaza: 1, barra: 1, rueda: 1, plato: 1, jarra: 1, azulejo: 2}, PILA = {latita: 3, caja: 3, barra: 2, hogaza: 1, tarrito: 1, cajita: 1};
    for (const id in huecos) {
      const h = huecos[id], arts = A.filter(a => a.mueble === id && !a.corte), util = h.m.isla ? 1 : id === "vinos" || id === "conservas" || id === "aceites" || id === "ceramica" ? h.bs.length - 2 : h.bs.length; let filas;
      const datos = arts.map(a => { const [g, w, d] = forma(a.forma, a.color), prof = h.m.isla ? Math.max(1, Math.min(3, Math.floor(.5 / d))) : Math.max(1, Math.min(FILAS[a.forma] || 2, Math.floor((h.hondo - .06) / d))), pila = PILA[a.forma] || 1, anchoN = Math.ceil(a.cara / prof / pila); return {a, g, w, d, prof, pila, n: anchoN, ancho: anchoN * w}; });
      const sitio = (d, bal, u0, k, ancho) => { const pf = k % d.prof, pi = Math.floor(k / d.prof) % d.pila, col = Math.floor(k / d.prof / d.pila), u = u0 + (col + .5) * ancho; return [u, bal.y + pi * (d.a.forma === "latita" ? .039 : d.a.forma === "caja" ? .052 : .07), pf]; };
      const coloca = (d, bal, u0, ancho, k, izq) => { // de atrás hacia delante: lo último que se pone es lo primero que se coge
        const [u, y, pf] = sitio(d, bal, u0, k, ancho); O.rotation.set(0, 0, 0); let x, z;
        if (h.m.isla) { const s = izq ? -1 : 1; x = h.cx + s * (.12 + (pf + .5) * d.d); z = h.m.z + u; O.rotation.y = s * Math.PI / 2; } else { const vv = Math.max(.05, h.hondo - .035 - d.d / 2 - (d.prof - 1 - pf) * d.d); if (h.lado === "x") { x = h.m.x + vv; z = h.m.z + u; O.rotation.y = Math.PI / 2; } else if (h.lado === "-x") { x = h.m.x + h.m.w - vv; z = h.m.z + u; O.rotation.y = -Math.PI / 2; } else { x = h.m.x + u; z = h.m.z + h.m.d - vv; O.rotation.y = Math.PI; } }
        O.position.set(x, y, z); O.updateMatrix(); return O.matrix;
      };
      filas = Array.from({length: h.m.isla ? 2 : util}, () => []); const cap = h.largo - .1; const total = datos.reduce((s, d) => s + d.ancho, 0); let i = 0, usado = 0;
      for (const d of datos) { const media = total / filas.length; if (usado > 0 && (usado + d.ancho > cap || usado + d.ancho / 2 > media * 1.02) && i < filas.length - 1) { i++; usado = 0; } filas[i].push(d); usado += d.ancho; }
      filas.forEach((f, b) => { const an = f.reduce((s, d) => s + d.ancho, 0), aire = Math.max(0, (cap - an) / (f.length || 1)), enc = Math.min(1, cap / Math.max(an, .01)); let u = .05; for (const d of f) { const bal = h.m.isla ? h.bs[0] : h.bs[b + (h.bs.length - util >= 2 ? 0 : 0)], tope = d.a.cara + 4, im = new G.InstancedMesh(d.g, brillo, tope); im.castShadow = !movil; im.receiveShadow = true; const estira = Math.min(1.35, 1 + aire / Math.max(.01, d.ancho) * .6), w = d.w * enc * estira; for (let k = 0; k < tope; k++) im.setMatrixAt(k, coloca(d, bal, u + (d.ancho * enc + aire - d.n * w) / 2, w, k, b === 1)); im.count = 0; sc.add(im); im.frustumCulled = false; marca(im, {articulo: d.a.id}); mallas[d.a.i] = im; u += d.ancho * enc + aire; } });
      // el resto del surtido, en las baldas altas y encima de las mesas: decorado
      const altas = h.m.isla ? [h.bs[1]] : h.bs.slice(util); altas.forEach((bal, b) => { const q = M.azar(id.length * 31, b, 9), gs = []; let u = .1; while (u < h.largo - .15) { const base = arts.length ? arts[Math.floor(q() * arts.length)] : A[0], col = "#" + new G.Color(base.color).offsetHSL((q() - .5) * .08, -.12, (q() - .4) * .16).getHexString(), [g, w, d] = forma(base.forma, col), n = 1 + Math.floor(q() * 4); for (let k = 0; k < n && u < h.largo - .12; k++, u += w) for (let f = 0; f < (h.m.isla ? 1 : 2); f++) { const c = g.clone(); if (h.m.isla) c.rotateY(q() < .5 ? 1.57 : -1.57).translate(h.cx + (q() - .5) * .3, bal.y, h.m.z + h.m.d * .24 + u * .52); else if (h.lado === "x") c.rotateY(1.57).translate(h.m.x + .1 + f * d, bal.y, h.m.z + u); else if (h.lado === "-x") c.rotateY(-1.57).translate(h.m.x + h.m.w - .1 - f * d, bal.y, h.m.z + u); else c.rotateY(3.14).translate(h.m.x + u, bal.y, h.m.z + h.m.d - .1 - f * d); gs.push(c); } u += .05; } if (gs.length) decor.push(pon(une(gs), brillo, {sombra: false})); });
    }
    // el mostrador: caja, vitrina y barra
    const V = MU.vitrina, C = L.caja, B = L.barra, TR = L.trasera; marca(pon(une([caja(C.w, .05, C.d, roble, C.x + C.w / 2, C.h, C.z + C.d / 2), caja(C.w - .08, C.h, C.d, nogal, C.x + C.w / 2, C.h / 2, C.z + C.d / 2), caja(.3, .24, .03, "#20252b", C.x + .58, C.h + .24, C.z + .5, -1.57, 0), caja(.12, .13, .1, "#20252b", C.x + .62, C.h + .08, C.z + .5), caja(.4, .1, .36, "#3a4047", C.x + .6, C.h + .07, C.z + .85), caja(.09, .03, .16, "#14181c", C.x + .14, C.h + .05, C.z + .5)])), {mueble: "caja"});
    marca(pon(une([caja(V.w, .5, V.d, nogal, V.x + V.w / 2, .25, V.z + V.d / 2), caja(V.w - .06, .06, V.d - .04, "#e8edef", V.x + V.w / 2, .55, V.z + V.d / 2), caja(.4, .05, V.d, roble, V.x + V.w - .2, V.h, V.z + V.d / 2), caja(V.w, .05, .05, "#c7ced1", V.x + V.w / 2, V.h - .02, V.z + .025), caja(V.w, .05, .05, "#c7ced1", V.x + V.w / 2, V.h - .02, V.z + V.d - .025), caja(.03, .03, V.d, "#fff4d6", V.x + .3, V.h - .05, V.z + V.d / 2)])), {mueble: "vitrina"}); banda(V.d, .3, V.x - .006, .27, V.z + V.d / 2, -Math.PI / 2, sc, V.d / .3);
    const vid = pon(une([caja(.012, .68, V.d, "#fff", V.x + .02, .9, V.z + V.d / 2), caja(.56, .012, V.d, "#fff", V.x + .3, V.h, V.z + V.d / 2)]), cristal, {sombra: false, recibe: false}); vid.renderOrder = 3;
    marca(pon(une([caja(B.w - .05, B.h, B.d, nogal, B.x + B.w / 2 + .02, B.h / 2, B.z + B.d / 2), caja(B.w + .16, .06, B.d + .04, roble, B.x + B.w / 2 - .06, B.h, B.z + B.d / 2), cil(.03, .03, .32, "#c9a227", B.x + .55, B.h + .18, B.z + .35, 10), caja(.22, .05, .06, "#c9a227", B.x + .47, B.h + .34, B.z + .35), caja(.42, .4, .5, "#b8bec2", 7.72, TR.h + .22, 9.25), caja(.44, .08, .52, "#23282d", 7.72, TR.h + .45, 9.25), caja(.1, .12, .3, "#23282d", 7.47, TR.h + .2, 9.25), cil(.13, .13, .02, BLANCO, B.x + .45, B.h + .04, B.z + 1.5, 16), bola(.1, "#d9a35a", B.x + .45, B.h + .07, B.z + 1.5, 1, .6, 1), caja(.12, .1, .08, BLANCO, B.x + .3, B.h + .08, B.z + .95), forma("botella", "#4a1525")[0].translate(B.x + .72, B.h + .03, B.z + 1.05), forma("botella", "#a7a64a")[0].translate(B.x + .74, B.h + .03, B.z + 1.2), forma("botella", "#6b2b16")[0].translate(B.x + .72, B.h + .03, B.z + 1.35)])), {mueble: "barra"}); banda(B.d, .3, B.x - .01, .5, B.z + B.d / 2, -Math.PI / 2, sc, B.d / .3);
    pon(une([caja(TR.w, .05, TR.d, "#d9dde0", TR.x + TR.w / 2, TR.h, TR.z + TR.d / 2), caja(TR.w - .04, TR.h, TR.d, "#8d6a45", TR.x + TR.w / 2, TR.h / 2, TR.z + TR.d / 2), caja(.24, .04, 3.4, roble, 7.86, 1.95, 7.6), caja(.24, .04, 3.4, roble, 7.86, 2.35, 7.6)])); { const gs = []; for (let i = 0; i < 24; i++) gs.push(torno([[0, 0], [.03, 0], [.004, .01], [.004, .08], [.035, .11], [.03, .18]], "#dfeaee", 8).translate(7.8 + (i % 2) * .09, 1.98, 6.05 + i * .13)); for (let i = 0; i < 12; i++) gs.push(cil(.05, .05, .012, BLANCO, 7.86, 2.38 + (i % 4) * .014, 6.2 + Math.floor(i / 4) * .3)); pon(une(gs), brillo, {sombra: false}); }
    marca(pon(une([caja(.42, .07, .5, "#cfd5d8", 7.68, TR.h + .05, 4.75), cil(.15, .15, .02, "#eef2f4", 7.58, TR.h + .26, 4.75, 24, 0, 1.45), caja(.2, .22, .16, "#cfd5d8", 7.74, TR.h + .18, 4.95), caja(.3, .06, .3, "#e9edef", 7.68, TR.h + .06, 5.5), caja(.03, .22, .24, "#20252b", 7.86, TR.h + .2, 5.5)]), brillo), {mueble: "cortadora"});
    for (const p of L.taburetes) pon(une([cil(.17, .17, .05, "#8a3f2c", p[0], .76, p[1], 14), cil(.022, .022, .74, "#2a2e33", p[0], .38, p[1], 8), cil(.17, .2, .03, "#2a2e33", p[0], .02, p[1], 14)])); for (const m of L.mesas) { pon(une([cil(.34, .34, .04, roble, m.x, 1.06, m.z, 20), cil(.03, .03, 1.04, "#2a2e33", m.x, .52, m.z, 8), cil(.22, .25, .03, "#2a2e33", m.x, .02, m.z, 16), ...m.p.map(p => cil(.16, .16, .05, "#8a3f2c", p[0], .76, p[1], 14)), ...m.p.map(p => cil(.02, .02, .74, "#2a2e33", p[0], .38, p[1], 8))])); }
    // lo que va al corte: cada pieza mengua según lo que queda
    const cortes = [], QUESO = [], pasta = 12; const quesos = A.filter(a => a.forma === "queso"), emb = A.filter(a => a.forma === "embutido"), patas = A.filter(a => a.pata);
    quesos.forEach((a, i) => { const gs = []; for (let k = 0; k <= pasta; k++) { const th = Math.max(.02, k / pasta) * TAU, r = a.pieza > 2 ? .135 : .105, h = a.pieza > 2 ? .1 : .085, cu = new G.CylinderGeometry(r, r, h, Math.max(3, Math.round(24 * k / pasta)), 1, false, 0, th), p = [pinta(cu, a.color)]; if (k < pasta) for (const an of [0, th]) p.push(pinta(new G.PlaneGeometry(r, h), "#f6e7b8").translate(r / 2, 0, 0).rotateY(an - Math.PI / 2).rotateY(0)); gs.push(une(p)); } QUESO[a.i] = gs; const m = new G.Mesh(gs[pasta], new G.MeshStandardMaterial({vertexColors: true, roughness: .6, side: G.DoubleSide})); m.position.set(V.x + .34, .65, V.z + .3 + i * .36); m.castShadow = true; sc.add(m); marca(m, {articulo: a.id}); cortes[a.i] = {tipo: "queso", m}; });
    emb.forEach((a, i) => { const m = new G.Mesh(pinta(new G.CapsuleGeometry(.045, .42, 4, 12).rotateX(Math.PI / 2), a.color), brillo); m.position.set(V.x + .22 + (i % 2) * .22, .635, V.z + 2.62 + Math.floor(i / 2) * .62); m.castShadow = true; sc.add(m); marca(m, {articulo: a.id}); cortes[a.i] = {tipo: "emb", m}; });
    { const gs = [], q = M.azar(41); for (let i = 0; i < 9; i++) gs.push(caja(.17, .025, .13, "#fbf8ef", V.x + .26 + (i % 2) * .22, .595, V.z + 3.32 + Math.floor(i / 2) * .16), caja(.14, .02, .1, ["#b2433a", "#8b2f2a", "#e8c169", "#c9625a"][Math.floor(q() * 4)], V.x + .26 + (i % 2) * .22, .615, V.z + 3.32 + Math.floor(i / 2) * .16)); for (let i = 0; i < 14; i++) gs.push(caja(.004, .045, .07, "#fdfaf0", V.x + .1, .62, V.z + .25 + i * .27)); decor.push(pon(une(gs), matV, {sombra: false})); }
    const geoPata = c => une([bola(.13, c, 0, 0, 0, .82, .62, 1.45, 12), cil(.03, .062, .36, c, 0, .03, .3, 8, 1.45), cil(.026, .034, .07, "#1d1a18", 0, .06, .5, 8, 1.45), bola(.1, "#e9c7a4", 0, .04, -.05, .75, .5, 1.25, 10)]);
    patas.forEach((a, i) => { const m = new G.Mesh(geoPata(a.color), brillo), z = 4.05 + (i ? 1.98 : 0), y = TR.h + .27; m.position.set(7.68, y, z + .05); m.castShadow = true; sc.add(m); marca(m, {articulo: a.id}); cortes[a.i] = {tipo: "pata", m}; pon(une([caja(.24, .03, .62, nogal, 7.68, TR.h + .04, z + .12), caja(.03, .32, .03, "#2a2e33", 7.68, TR.h + .18, z + .5), caja(.03, .16, .03, "#2a2e33", 7.68, TR.h + .1, z - .1)])); });
    const riel = pon(caja(.03, .03, 3.2, "#2a2e33", 7.35, 3.0, 5.5)), colgadas = new G.InstancedMesh(geoPata("#7a2c27").rotateX(-Math.PI / 2).translate(0, -.5, 0), brillo, 12); void riel; for (let i = 0; i < 12; i++) { O.position.set(7.35, 2.98, 4.1 + i * .27); O.rotation.set(0, i * .5, 0); O.updateMatrix(); colgadas.setMatrixAt(i, O.matrix); } colgadas.count = 0; colgadas.castShadow = true; sc.add(colgadas); marca(colgadas, {articulo: "cebo"});
    // escaparate
    pon(une([caja(2.9, .08, .6, roble, 1.75, .5, .42), caja(2.9, .08, .6, roble, 6.25, .5, .42)])); { const gs = [], pn = (id, x, z, n, s = 1.5) => { const a = POR_ID[id], [g, w] = forma(a.forma, a.color); for (let i = 0; i < n; i++) gs.push(g.clone().scale(s, s, s).rotateY(Math.PI).translate(x + i * w * s, .54, z)); }; pn("men_vieja", .55, .5, 4); pn("aove_temp", 1.25, .35, 4); pn("miel", 2.0, .5, 3, 1.6); pn("plato", 2.65, .5, 1, 1.9); pn("aceitera", 5.1, .45, 2, 1.8); pn("mazapan", 5.85, .4, 2, 1.4); pn("plato", 6.75, .5, 2, 1.9); gs.push(geoPata("#8b2f2a").translate(0, .72, 0).rotateY(1.57).translate(1.6, .0, .3)); decor.push(pon(une(gs), brillo)); }
    // trastienda
    const AL = L.almacen, CA = L.camara; pon(une([caja(L.despacho.w, .05, L.despacho.d, roble, L.despacho.x + .8, .75, L.despacho.z + .35), caja(.05, .75, .6, nogal, .15, .37, 10.95), caja(.05, .75, .6, nogal, 1.65, .37, 10.95), caja(.34, .02, .24, "#aeb4b8", .95, .79, 10.95), caja(.34, .22, .015, "#20252b", .95, .9, 10.83, 0, -.2), caja(.24, .05, .3, "#f3efe2", 1.4, .8, 10.95), caja(L.fregadero.w, .9, L.fregadero.d, "#c9d0d3", 7.75, .45, 11.55), caja(.36, .06, .5, "#8d979c", 7.72, .9, 11.3), caja(L.aseo.w, 2.5, .08, pared, L.aseo.x + 1.3, 1.25, L.aseo.z), caja(.08, 2.5, L.aseo.d, pared, L.aseo.x, 1.25, L.aseo.z + 1.15), caja(.05, 2.05, .85, "#6f8fae", L.aseo.x - .05, 1.03, L.aseo.z + .75)]));
    marca(pon(une([caja(CA.w, 2.3, .07, "#e4eaec", CA.x + CA.w / 2, 1.15, CA.z + CA.d), caja(.07, 2.3, CA.d, "#e4eaec", CA.x, 1.15, CA.z + CA.d / 2), caja(CA.w, .07, CA.d, "#d6dee1", CA.x + CA.w / 2, .035, CA.z + CA.d / 2), caja(CA.w, 2.3, .07, "#e4eaec", CA.x + CA.w / 2, 1.15, CA.z), caja(CA.w - .2, .03, .45, "#b9c2c6", CA.x + CA.w / 2, .8, CA.z + CA.d - .3), caja(CA.w - .2, .03, .45, "#b9c2c6", CA.x + CA.w / 2, 1.5, CA.z + CA.d - .3)])), {mueble: "camara"}); const cv = cr(CA.d, 2.2, CA.x + CA.w, 1.15, CA.z + CA.d / 2, Math.PI / 2); cv.renderOrder = 2;
    const estantes = pon(une([.35, 1.0, 1.65].flatMap(y => [caja(.5, .03, 2.0, "#b9c2c6", 2.9 + .55, y, 13.9), caja(2.8, .03, .64, "#b9c2c6", 3.7, y, 14.6)]).filter((g, i) => i % 2)));  void estantes;
    const cajas = new G.InstancedMesh(une([caja(.36, .24, .3, "#ffffff", 0, .12, 0), caja(.37, .02, .06, "#d8c39a", 0, .235, 0)]), new G.MeshLambertMaterial({vertexColors: true}), 56); for (let i = 0; i < 56; i++) { const f = Math.floor(i / 7) % 4, dd = Math.floor(i / 28); O.rotation.set(0, 0, 0); O.position.set(2.5 + (i % 7) * .39, [.38, 1.03, 1.68, .02][f], dd ? 14.41 : 14.72); O.updateMatrix(); cajas.setMatrixAt(i, O.matrix); cajas.setColorAt(i, _c.set("#b98a55")); } cajas.count = 0; cajas.castShadow = true; sc.add(cajas); cajas.frustumCulled = false; const cajaDe = []; marca(cajas, {cajas: cajaDe});
    const ruedas = new G.InstancedMesh(cil(.13, .13, .1, "#dcae55", 0, .05, 0, 18), brillo, 24); for (let i = 0; i < 24; i++) { O.position.set(CA.x + .25 + (i % 6) * .29, (i < 12 ? .82 : 1.52) + (Math.floor(i / 6) % 2) * .105, CA.z + CA.d - .3); O.updateMatrix(); ruedas.setMatrixAt(i, O.matrix); } ruedas.count = 0; sc.add(ruedas); marca(ruedas, {mueble: "camara"});
    // lámparas
    { const gs = []; for (const [x, z] of [[2.9, 3.2], [2.9, 5.8], [6.05, 5], [6.05, 7], [5.9, 9], [2.9, 8.3]]) gs.push(cil(.008, .008, .9, "#22262b", x, 2.95, z, 5), cil(.05, .2, .2, AZUL, x, 2.42, z, 16)); pon(une(gs), matV, {sombra: false}); } const bombillas = new G.InstancedMesh(new G.SphereGeometry(.06, 8, 6), new G.MeshBasicMaterial({color: "#ffe2ad"}), 6);[[2.9, 3.2], [2.9, 5.8], [6.05, 5], [6.05, 7], [5.9, 9], [2.9, 8.3]].forEach(([x, z], i) => { O.position.set(x, 2.33, z); O.rotation.set(0, 0, 0); O.updateMatrix(); bombillas.setMatrixAt(i, O.matrix); }); sc.add(bombillas);
    // furgoneta
    const furgo = pon(une([caja(1.9, 1.7, 3.2, "#f4f2ea", 0, 1.2, 0), caja(1.8, 1.1, 1.1, "#f4f2ea", 0, .9, 2.1), caja(1.7, .55, .08, "#2b3a46", 0, 1.35, 2.5, 0, -.35), caja(1.92, .35, 3.22, AZUL, 0, .95, 0), ...[-.9, .9].flatMap(x => [-1, 1.7].map(z => cil(.33, .33, .2, "#1b1d20", x, .33, z, 14, 0, Math.PI / 2)))]).rotateY(Math.PI / 2), matV); furgo.visible = false; furgo.position.set(5.5, 0, -10.8);
    // la lluvia
    const nGotas = 900, posG = new Float32Array(nGotas * 6); { const q = M.azar(8); for (let i = 0; i < nGotas; i++) { const x = -12 + q() * 32, y = q() * 13, z = -24 + q() * 23.5; posG.set([x, y, z, x + .02, y - .32, z], i * 6); } } const gLl = new G.BufferGeometry(); gLl.setAttribute("position", new G.BufferAttribute(posG, 3)); const lluvia = new G.LineSegments(gLl, new G.LineBasicMaterial({color: "#a9c0d0", transparent: true, opacity: .5})); lluvia.visible = false; lluvia.frustumCulled = false; sc.add(lluvia);
    // anillo de quien se sigue
    const anillo = new G.Mesh(new G.TorusGeometry(.36, .03, 6, 36).rotateX(Math.PI / 2), new G.MeshBasicMaterial({color: OCRE})); anillo.visible = false; sc.add(anillo);

    // ---------------- el día
    let D = null, puntero = 0, tAnt = -1; const sala = [], alm = [], frac = [], gente = new Map(), libres = [], paseo = []; let sigue = null;
    function ponDia(d) { D = d; puntero = 0; tAnt = -1; for (const p of gente.values()) sc.remove(p); gente.clear(); reinicia(); prepara(); }
    function reinicia() { puntero = 0; if (!D || !D.stock0) return; D.stock0.forEach(([a, b], i) => { if (A[i].corte) frac[i] = a; else sala[i] = a; alm[i] = b; }); }
    function prepara() { // la gente que cruza la plaza, repartida por horas
      paseo.length = 0; if (!D) return; const q = M.azar(D.fecha.n, 71); for (let h = 6; h < 24; h++) { const n = Math.min(movil ? 900 : 1500, D.pasan[h]); for (let i = 0; i < n; i++) paseo.push({t: (h + (i + q()) / n) * H, k: paseo.length, v: 1 + q() * .5, a: Math.floor(q() * 6), l: q(), s: q() < .5}); }
    }
    const VIAS = [[[-16, -6], [24, -6.5]], [[-15, -17], [22, -4.2]], [[-14, -4], [11, -23]], [[21, -9], [-1.5, -23]], [[-16, -12], [24, -13]], [[11, -23.5], [-13, -7]]], poolP = [], MAXP = movil ? 12 : 26;
    function paseantes(t, dt) {
      if (!D) return; let n = 0, a = 0, b = paseo.length; while (a < b) { const m = (a + b) >> 1; if (paseo[m].t < t - 45) a = m + 1; else b = m; }
      for (let i = a; i < paseo.length && paseo[i].t <= t && n < MAXP; i++) { const p = paseo[i], v = VIAS[p.a], o = p.s ? v[0] : v[1], f = p.s ? v[1] : v[0], l = Math.hypot(f[0] - o[0], f[1] - o[1]), k = (t - p.t) * p.v / l; if (k > 1) continue; let g = poolP[n]; if (!g) { g = poolP[n] = persona(M.azar(n, 991)); g.userData.toque.visible = false; g.traverse(x => { x.castShadow = !movil; }); sc.add(g); } n++; g.visible = true; g.position.set(o[0] + (f[0] - o[0]) * k + p.l * 1.6, 0, o[1] + (f[1] - o[1]) * k + p.l * 2.2); g.rotation.y = Math.atan2(f[0] - o[0], f[1] - o[1]); postura(g, "anda", quieto ? 0 : t * p.v + p.k, dt); }
      for (let i = n; i < poolP.length; i++) poolP[i].visible = false;
    }
    function uno(clave, q, uniforme) { let p = gente.get(clave); if (!p) { p = libres.find(x => x.userData.uni === uniforme && uniforme === undefined); if (p && libres.length > 14) libres.splice(libres.indexOf(p), 1); else { p = persona(q(), uniforme); p.userData.uni = uniforme; } gente.set(clave, p); sc.add(p); p.userData.nuevo = true; } p.userData.visto = tAnt; return p; }
    const angulo = (p, a, dt) => { const u = p.userData; if (u.nuevo) { u.ang = a; u.nuevo = false; } let d = ((a - u.ang + Math.PI) % TAU + TAU) % TAU - Math.PI; u.ang += d * Math.min(1, dt * 8); p.rotation.y = u.ang; };
    const dentroAhora = [];
    function personas(t, dt) {
      dentroAhora.length = 0; const visto = new Set();
      const dibuja = (clave, d, quien, personal, extra) => { const p = uno(clave, () => M.azar(D.fecha.n, String(clave).split("").reduce((a, c) => a * 31 + c.charCodeAt(0) | 0, 7)), personal ? ["#1f3f8f", "#2d5a4a", "#7a2f38"][Math.min(2, quien.id ? (quien.id < 10 ? 1 : 2) : 0)] : quien.tipo === "proveedor" ? "#8a5a2b" : undefined); visto.add(clave); const sen = quien.asiento && t > quien.sentado[0] && t < quien.sentado[1] && d.ac !== "anda"; p.position.x = d.x; p.position.z = d.z; let a = d.ang ?? (sen && quien.asiento.length === 2 && quien.asiento[0][0] !== quien.asiento[1][0] ? (d.x < 2.9 ? Math.PI / 2 : -Math.PI / 2) : sen ? Math.PI / 2 : mira(d.x, d.z, d.ac, personal)); angulo(p, a, dt); postura(p, d.ac, quieto ? 0 : t, dt, sen); p.userData.bolsa.visible = !personal && !extra && quien.tipo !== "proveedor" && d.ac === "anda" && (quien.gasto || 0) > 0 && t > ultimaPaga(quien); p.userData.quien = quien; p.userData.personal = personal; return p; };
      for (const w of D.personal) { const d = donde(w.pista, t); if (d) { dibuja("w" + w.id, d, w, true); } }
      for (const c of D.clientes) { if (t < c.pista[0][0] || t > c.pista[c.pista.length - 1][0]) continue; const d = donde(c.pista, t); if (!d) continue; dibuja("c" + c.id, d, c, false); if (d.z > 0 && d.x > 0 && d.x < 8) dentroAhora.push([c, d]); for (let k = 1; k < c.n; k++) { let e = d; if (c.asiento && t > c.sentado[0] && t < c.sentado[1] && d.ac !== "anda" && c.asiento[k]) e = {...d, x: c.asiento[k][0], z: c.asiento[k][1]}; else e = {...d, x: d.x + (k % 2 ? .42 : -.42), z: d.z + .3 * k * (d.z < 0 ? -1 : 1)}; dibuja("c" + c.id + "_" + k, e, c, false, true); } }
      if (D.cata && t > D.cata.t0 && t < D.cata.t1) for (let i = 0; i < D.cata.n; i++) dibuja("k" + i, {x: 1.5 + (i % 4) * 1.0, z: 2.0 + Math.floor(i / 4) * 1.95 + (i % 2) * .2, ac: "come", ang: Math.atan2(3.9 - 1.5 - (i % 4), 7 - 2 - Math.floor(i / 4) * 1.95)}, {id: "cata" + i, nombre: "Gente de la cata", tipo: "cata", n: 1}, false, true);
      for (const [k, p] of gente) if (!visto.has(k)) { sc.remove(p); gente.delete(k); if (p.userData.uni === undefined) libres.push(p); }
    }
    const pagas = new Map(); function ultimaPaga(c) { if (!pagas.has(c)) { const x = D.tickets.find(k => k.c === c.id); pagas.set(c, x ? x.t : 1e9); } return pagas.get(c); }
    function genero(t) {
      if (t < tAnt) reinicia(); const m = D.mov; while (puntero < m.length && m[puntero][0] <= t) { const [, i, ds, da, f] = m[puntero++]; if (A[i].corte) frac[i] = f; else sala[i] = Math.max(0, (sala[i] || 0) + ds); alm[i] = Math.max(0, (alm[i] || 0) + da); }
      const montada = D.franjas.length && t > (D.franjas[0][0] - .75) * H && t < (D.franjas[D.franjas.length - 1][1] + .2) * H;
      for (const a of A) { if (a.corte) { const c = cortes[a.i]; if (!c) continue; const f = clamp(frac[a.i] || 0, 0, 1); c.m.visible = f > .02 && (c.tipo === "pata" || montada); if (c.tipo === "queso") c.m.geometry = QUESO[a.i][clamp(Math.ceil(f * pasta), 1, pasta)]; else if (c.tipo === "emb") c.m.scale.z = .15 + f * .85; else c.m.scale.set(.35 + f * .65, .4 + f * .6, 1); } else if (mallas[a.i]) mallas[a.i].count = Math.min(mallas[a.i].instanceMatrix.count, Math.round(sala[a.i] || 0)); }
      colgadas.count = Math.min(12, Math.round((alm[POR_ID.bellota.i] || 0) + (alm[POR_ID.cebo.i] || 0))); ruedas.count = Math.min(24, Math.round(A.filter(a => a.forma === "queso").reduce((s, a) => s + (alm[a.i] || 0), 0)));
      let n = 0; cajaDe.length = 0; for (const a of A) if (!a.corte && alm[a.i] > 0) for (let k = 0; k < Math.ceil(alm[a.i] / Math.max(6, a.caja)) && n < 56; k++) { cajas.setColorAt(n, _c.set(a.color).lerp(new G.Color("#c79a62"), .62)); cajaDe[n++] = a.id; } cajas.count = n; if (cajas.instanceColor) cajas.instanceColor.needsUpdate = true;
    }
    function luz(t) {
      const h = t / H, m = D ? D.fecha.m : 6, dura = 12 + 2.9 * Math.sin((m - 3.7) / 12 * TAU), cent = m > 3 && m < 11 ? 14.3 : 13.3, a = cent - dura / 2, b = cent + dura / 2, alt = Math.sin(clamp((h - a) / (b - a), 0, 1) * Math.PI), dia = clamp(alt * 3.2, 0, 1), llueve = D && D.tiempo.lluvia[Math.floor(clamp(h, 0, 23))], nubes = D ? D.tiempo.nubes : 0, bajo = clamp(1 - alt * 2.4, 0, 1);
      sol.position.set(4 + Math.cos((h - a) / (b - a) * Math.PI) * -20, 6 + alt * 22, -16 + alt * 8); sol.intensity = dia * (llueve ? .5 : 2.6 - nubes * 1.2); sol.color.set("#fff4e0").lerp(new G.Color("#ff9d5c"), bajo * .8); hemi.intensity = .32 + dia * (llueve ? .85 : 1.0); hemi.color.set("#8fa5d8").lerp(new G.Color("#ffffff"), dia);
      cielo.set("#141d33").lerp(new G.Color(llueve ? "#93a0a8" : "#a9cdea"), dia); if (!llueve) cielo.lerp(new G.Color("#f0a873"), dia > .02 ? bajo * .45 * (1 - Math.abs(dia - .5)) : 0);
      const dentro = D && D.franjas.length && h > D.franjas[0][0] - 1.1 && h < D.franjas[D.franjas.length - 1][1] + .5; for (const f of focos) f.intensity = dentro ? 9 + (1 - dia) * 13 : 1.2; bombillas.visible = !!dentro; for (const f of farolas) f.intensity = (1 - dia) * 26; for (const v of ventanas) v.emissiveIntensity = (1 - dia) * (h > 23.5 || h < 6.5 ? .1 : .9);
      lluvia.visible = !!llueve; matSuelo.roughness = llueve ? .35 : .92; matSuelo.color.set(llueve ? "#9aa0a4" : "#ffffff"); nav.visible = D && (D.fecha.m === 12 || D.fecha.clave < "01-07"); esfera.material.color.setScalar(.45 + dia * .55 + (1 - dia) * .4); agujaH.rotation.z = -(h % 12) / 12 * TAU; agujaM.rotation.z = -(h % 1) * TAU;
    }
    const VISTAS = {tienda: [[9.6, 9.6, -6.6], [3.9, .3, 5.7]], mostrador: [[2.2, 2.9, 4.4], [6.4, 1.0, 6.2]], barra: [[2.0, 2.6, 6.6], [6.0, 1.0, 9.2]], vinos: [[4.6, 2.3, 2.0], [.2, 1.1, 4.4]], trastienda: [[8.4, 6.4, 9.6], [3.2, .4, 13.0]], plaza: [[-3.5, 4.2, -15.5], [4.6, 2.9, 0]], reloj: [[2.5, 2.0, -5], [4.6, 9.5, -24]], planta: [[4, 21, 7.4], [4, 0, 7.5]]};
    let vuelo = null; function vista(id, ya) { const [p, q] = VISTAS[id] || VISTAS.tienda, k = cam.aspect < 1 && !["plaza", "reloj"].includes(id) ? (id === "planta" ? 1.25 : 1.22) : 1, a = new G.Vector3(...p), b = new G.Vector3(...q); a.sub(b).multiplyScalar(k).add(b); sigueA(null); if (ya || quieto) { cam.position.copy(a); ctl.target.copy(b); } else vuelo = {a: cam.position.clone(), b: a, c: ctl.target.clone(), d: b, k: 0}; }
    function sigueA(q) { sigue = q; }
    function mide() { const r = canvas.getBoundingClientRect(), w = Math.max(1, r.width), h = Math.max(1, r.height); ren.setSize(w, h, false); cam.aspect = w / h; cam.fov = w / h < 1 ? 50 : 42; cam.updateProjectionMatrix(); }
    ctl.addEventListener("start", () => { vuelo = null; });
    const v3 = new G.Vector3();
    function pintar(t, dt) {
      if (!D) return; const salto = Math.abs(t - tAnt) > 400; genero(t); personas(t, salto ? 1 : dt); paseantes(t, dt); luz(t); tAnt = t;
      const cerca = D.clientes.concat(D.personal).some(c => { const d = donde(c.pista, t); return d && Math.abs(d.z) < 1.3 && d.x > 3 && d.x < 5; }); hojas[0].position.x = mezcla(hojas[0].position.x, cerca ? 3.12 : 3.66, Math.min(1, dt * 5)); hojas[1].position.x = mezcla(hojas[1].position.x, cerca ? 4.88 : 4.34, Math.min(1, dt * 5));
      furgo.visible = D.clientes.some(c => c.tipo === "proveedor" && t > c.pista[0][0] - 60 && t < c.pista[c.pista.length - 1][0] + 45);
      if (lluvia.visible && !quieto) { for (let i = 0; i < nGotas; i++) { let y = posG[i * 6 + 1] - dt * 11; if (y < .2) y += 13; posG[i * 6 + 1] = y; posG[i * 6 + 4] = y - .32; } gLl.attributes.position.needsUpdate = true; }
      if (vuelo) { vuelo.k = Math.min(1, vuelo.k + dt / 1.1); const k = 1 - Math.pow(1 - vuelo.k, 3); cam.position.lerpVectors(vuelo.a, vuelo.b, k); ctl.target.lerpVectors(vuelo.c, vuelo.d, k); if (vuelo.k >= 1) vuelo = null; }
      anillo.visible = false; if (sigue) { const p = gente.get(sigue); if (p) { v3.set(p.position.x, 1, p.position.z).sub(ctl.target).multiplyScalar(Math.min(1, dt * 4)); ctl.target.add(v3); cam.position.add(v3); anillo.visible = true; anillo.position.set(p.position.x, .03, p.position.z); } }
      ctl.update(); const c = cam.position; if (c.y < .35) c.y = .35;
      muros.izq.visible = c.x > -.1; muros.der.visible = c.x < 8.1; muros.fondo.visible = c.z < 15; const fuera = c.z < -.3; arriba.visible = fuera && c.y < 6.5; fachadas.visible = arriba.visible; planta.visible = !arriba.visible; muros.frente.visible = !(fuera && c.y > 6.5); muros.tabique.visible = c.z < 10.4 || c.y < 3; plaza.visible = !(c.y > 17 && c.z > -1);
      ren.render(sc, cam);
    }
    // ---------------- tocar
    const ray = new G.Raycaster(), pt = new G.Vector2(); let baja = null;
    canvas.addEventListener("pointerdown", e => { baja = [e.clientX, e.clientY, performance.now()]; });
    canvas.addEventListener("pointerup", e => { if (!baja || Math.hypot(e.clientX - baja[0], e.clientY - baja[1]) > 8 || performance.now() - baja[2] > 500) return; const r = canvas.getBoundingClientRect(); pt.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1); ray.setFromCamera(pt, cam);
      const ps = [...gente.entries()].filter(([, p]) => p.visible), hits = ray.intersectObjects(ps.map(([, p]) => p.userData.toque).concat(TOCA.filter(m => m.visible)), false), x = hits[0]; if (!x) return alTocar && alTocar(null);
      const par = ps.find(([, p]) => p.userData.toque === x.object); if (par) { sigueA(par[0]); return alTocar && alTocar({persona: par[1].userData.quien, personal: par[1].userData.personal, clave: par[0]}); } const i = x.object.userData.info; sigueA(null); alTocar && alTocar(i.cajas ? {articulo: i.cajas[x.instanceId]} : i); });
    function enPantalla(x, y, z) { v3.set(x, y, z).project(cam); const r = canvas.getBoundingClientRect(); return v3.z > 1 ? null : [(v3.x + 1) / 2 * r.width, (1 - v3.y) / 2 * r.height]; }
    mide(); vista("tienda", true);
    return {ponDia, pinta: pintar, vista, sigueA, mide, enPantalla, dentro: () => dentroAhora, stock: a => a.corte ? {frac: frac[a.i], alm: alm[a.i]} : {sala: sala[a.i], alm: alm[a.i]}, siguiendo: () => sigue, info: () => ren.info.render, donde};
  }
  raiz.TIENDA_ESCENA = {crea, donde};
})(typeof self !== "undefined" ? self : this);
