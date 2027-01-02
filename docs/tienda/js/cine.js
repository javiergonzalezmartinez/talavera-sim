// El aspecto de cine: lo que se hace con la imagen después de dibujarla (sombra de contacto, brillos, neblina y color), el reflejo del río y el viento.
// Todo va por dentro, sin librerías añadidas. Cada efecto se enciende y se apaga por separado.
(function (raiz) {
  "use strict";
  const sube = (v, a, b) => Math.min(b, Math.max(a, v));
  /* Qué sobra primero cuando el aparato no llega: de 3 (todo) a 0 (solo el color). */
  const NIVELES = [{ao: 0, brillo: 0, espejo: 0}, {ao: 0, brillo: 1, espejo: 0}, {ao: 1, brillo: 1, espejo: 0}, {ao: 1, brillo: 1, espejo: 1}];
  const efectos = (nivel, pide = {}) => { const n = NIVELES[sube(Math.round(nivel), 0, 3)], r = {bruma: 1, color: 1, ...n}; for (const k in pide) if (k in r) r[k] = pide[k] === undefined ? r[k] : +pide[k]; return r; };

  /* La curva de película de three (ACES) y su contraria: con ella el cielo y el agua se pintan en luz y salen del color que se eligió. */
  const CURVA = `
vec3 aces_(vec3 c,float e){ c*=e/.6; c=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777)*c; c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.432951)+.238081); return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*c,0.,1.); }
vec3 deAces(vec3 c,float e){ vec3 m=min(c,vec3(.94)),s=max(c-.94,vec3(0.)); m=clamp(mat3(.64304,.05927,.00596,.31119,.93144,.06393,.04578,.00929,.93012)*m,0.,.96);
  vec3 a=1.-.983729*m,b=.0245786-.432951*m; m=(-b+sqrt(max(b*b+4.*a*(.000090537+.238081*m),0.)))/(2.*a); return max(mat3(1.76474,-.14703,-.03634,-.67578,1.16025,-.16244,-.08896,-.01322,1.19877)*m,0.)*.6/e+s*2.5; }
`;
  const uE = {value: 1}, uV = {value: 0}, uF = {value: 1};

  /* El viento. Las copas se mecen juntas, a rachas que cruzan la calle, y cada hoja tiembla a su ritmo; la sombra va con ellas. */
  const MECE = `{ vec4 w_=vec4(transformed,1.);
  #ifdef USE_INSTANCING
    w_=instanceMatrix*w_;
  #endif
    vec3 p_=(modelMatrix*w_).xyz; float y_=uPie;
  #ifdef USE_INSTANCING
    if(uPie<-99.) y_=(modelMatrix*vec4(instanceMatrix[3].xyz,1.)).y;
  #endif
    float h_=clamp((p_.y-y_)*.28,.12,1.4), ra_=.55+.45*sin(uV*.31+p_.x*.021+p_.z*.017);
    vec3 o_=vec3(sin(uV*1.13+p_.x*.33+p_.z*.21)+.5*sin(uV*2.7+p_.z*.9),0.,cos(uV*.97+p_.z*.29-p_.x*.18))*.045*h_*ra_;
    o_+=vec3(sin(uV*5.3+dot(p_,vec3(3.7,2.9,4.3))),.7*sin(uV*6.1+dot(p_,vec3(4.1,3.1,2.3))),cos(uV*4.7+dot(p_,vec3(2.7,3.9,3.3))))*.022*ra_*(.4+.6*h_);
    mvPosition.xyz+=mat3(viewMatrix)*(o_*uF); gl_Position=projectionMatrix*mvPosition; }`;
  function viento(mat, malla, pie = -100) {
    const G = raiz.THREE, u = {value: pie}, mete = s => { Object.assign(s.uniforms, {uV, uF, uPie: u}); s.vertexShader = "uniform float uV,uF,uPie;\n" + s.vertexShader.replace("#include <project_vertex>", "#include <project_vertex>\n" + MECE); };
    if (!mat.userData.viento) { const ya = mat.onBeforeCompile; mat.onBeforeCompile = function (s, r) { ya.call(this, s, r); mete(s); }; const k = String(ya); mat.customProgramCacheKey = () => "viento" + k; const d = new G.MeshDepthMaterial({depthPacking: G.RGBADepthPacking}); d.onBeforeCompile = mete; d.customProgramCacheKey = () => "viento-sombra"; mat.userData.viento = d; }
    malla.customDepthMaterial = mat.userData.viento; return malla;
  }
  const sopla = (dt, fuerza, quieto) => { if (quieto) { uF.value = 0; return; } uV.value = (uV.value + dt) % 2000; uF.value += (fuerza - uF.value) * Math.min(1, dt * .5); };

  const PANT = "varying vec2 u; void main(){ u=uv; gl_Position=vec4(position.xy,0.,1.); }";
  const HONDO = "uniform sampler2D tZ; uniform mat4 uPI; vec3 ojo(vec2 q,float z){ vec4 p=uPI*vec4(q*2.-1.,z*2.-1.,1.); return p.xyz/p.w; } vec3 ojo(vec2 q){ return ojo(q,texture2D(tZ,q).r); }\n";

  /* ¿Puede este aparato guardar la imagen en luz (coma flotante)? Si no, se dibuja como siempre, directo a la pantalla. */
  function sirve(ligero) { if (ligero) return false; try { const g = document.createElement("canvas").getContext("webgl2"); if (!g) return false; const v = !!(g.getExtension("EXT_color_buffer_float") || g.getExtension("EXT_color_buffer_half_float")), x = g.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); return v; } catch { return false; } }

  function crea({ren, movil}) {
    const G = raiz.THREE;
    const tam = new G.Vector2(), ori = new G.OrthographicCamera(-1, 1, 1, -1, 0, 1), lienzo = new G.Scene(), tri = new G.BufferGeometry(); tri.setAttribute("position", new G.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)); tri.setAttribute("uv", new G.Float32BufferAttribute([0, 0, 2, 0, 0, 2], 2));
    const hoja = new G.Mesh(tri); hoja.frustumCulled = false; lienzo.add(hoja);
    const mat = (f, uniforms, o = {}) => new G.ShaderMaterial({vertexShader: PANT, fragmentShader: "varying vec2 u;\n" + f, uniforms, depthTest: false, depthWrite: false, blending: G.NoBlending, toneMapped: false, ...o});
    const rt = (o = {}) => new G.WebGLRenderTarget(4, 4, {type: G.HalfFloatType, minFilter: G.LinearFilter, magFilter: G.LinearFilter, depthBuffer: false, ...o});
    const zeta = new G.DepthTexture(4, 4, G.UnsignedIntType); zeta.minFilter = zeta.magFilter = G.NearestFilter; const foto = rt({depthBuffer: true, samples: 4, depthTexture: zeta}), som = rt(), som2 = rt(), N = 5, pir = Array.from({length: N}, () => rt());
    const uPI = {value: new G.Matrix4()}, tZ = {value: zeta}, uT = {value: new G.Vector2()}, tC = {value: foto.texture};

    /* Sombra de contacto, a media resolución: ocho miradas alrededor de cada punto. */
    const mAO = mat(HONDO + `uniform vec2 uT; uniform float uK; void main(){ float z=texture2D(tZ,u).r; if(z>=.9999999){ gl_FragColor=vec4(1.,6e4,0.,1.); return; } vec3 p=ojo(u,z); float d=-p.z; if(d>150.){ gl_FragColor=vec4(1.,d,0.,1.); return; }
      vec3 a=ojo(u+vec2(uT.x,0.))-p,b=p-ojo(u-vec2(uT.x,0.)),c=ojo(u+vec2(0.,uT.y))-p,e=p-ojo(u-vec2(0.,uT.y)); vec3 n=normalize(cross(abs(a.z)<abs(b.z)?a:b,abs(c.z)<abs(e.z)?c:e));
      float R=.38+min(d*.035,1.5), r=min(R*uK/d,.16), g=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))*6.2832, s=0.; vec2 as=vec2(uT.y>0.?uT.x/uT.y:1.,1.);
      for(int i=0;i<9;i++){ float k=(float(i)+.6)/9., t=g+float(i)*2.39996; vec3 v=ojo(u+vec2(cos(t),sin(t))*as*r*k)-p; float l=dot(v,v); s+=max(dot(v,n)-.012-d*.0016,0.)/(l+.015+d*.0004)*sqrt(l+1e-5)*max(1.-l/(R*R*1.7),0.); }
      float ao=clamp(1.-s*.3,0.,1.); gl_FragColor=vec4(mix(ao,1.,smoothstep(60.,150.,d)),d,0.,1.); }`, {tZ, uPI, uT, uK: {value: 1}});
    const mSuav = mat(`uniform sampler2D tA; uniform vec2 uT; void main(){ vec2 c=texture2D(tA,u).rg; float s=c.r,w=1.; for(int i=-1;i<=2;i++) for(int j=-1;j<=2;j++){ vec2 q=texture2D(tA,u+(vec2(i,j)-.5)*uT).rg; float k=max(0.,1.-abs(q.g-c.g)/(.06+c.g*.04)); s+=q.r*k; w+=k; } gl_FragColor=vec4(s/w,c.g,0.,1.); }`, {tA: {value: som.texture}, uT});

    /* El brillo: lo que pasa de blanco se reparte en copias cada vez más pequeñas y vuelve suave. */
    const uPaso = {value: new G.Vector2()}, tP = {value: null};
    const mBaja = mat(`uniform sampler2D tP; uniform vec2 uPaso; uniform float uE,uUm; vec3 q(vec2 o){ vec3 c=texture2D(tP,u+o*uPaso).rgb; if(uUm>0.){ c=min(c,vec3(60.))*uE; float m=max(c.r,max(c.g,c.b)); c*=max(m-uUm,0.)/(m+.001); c/=1.+.12*max(c.r,max(c.g,c.b)); } return c; }
      void main(){ vec3 c=q(vec2(0.))*.25+(q(vec2(1.,1.))+q(vec2(-1.,1.))+q(vec2(1.,-1.))+q(vec2(-1.,-1.)))*.125+(q(vec2(2.,0.))+q(vec2(-2.,0.))+q(vec2(0.,2.))+q(vec2(0.,-2.)))*.0625; gl_FragColor=vec4(c,1.); }`, {tP, uPaso, uE, uUm: {value: 0}});
    const mAlza = mat(`uniform sampler2D tP; uniform vec2 uPaso; uniform float uG; void main(){ vec3 c=texture2D(tP,u).rgb*.25; c+=(texture2D(tP,u+uPaso*vec2(1.,0.)).rgb+texture2D(tP,u-uPaso*vec2(1.,0.)).rgb+texture2D(tP,u+uPaso*vec2(0.,1.)).rgb+texture2D(tP,u-uPaso*vec2(0.,1.)).rgb)*.125; c+=(texture2D(tP,u+uPaso).rgb+texture2D(tP,u-uPaso).rgb+texture2D(tP,u+uPaso*vec2(1.,-1.)).rgb+texture2D(tP,u-uPaso*vec2(1.,-1.)).rgb)*.0625; gl_FragColor=vec4(c*uG,1.); }`, {tP, uPaso, uG: {value: 1}}, {blending: G.AdditiveBlending, transparent: true});

    /* La última mano: junta todo, pasa la luz a color de pantalla y lo ajusta un poco. */
    const fin = {tC, tZ, uPI, uT, uE, tA: {value: som2.texture}, tB: {value: pir[0].texture}, uVI: {value: new G.Matrix4()}, uK: {value: new G.Vector4(1, 1, 1, 1)}, uSol: {value: new G.Vector3(0, 1, 0)}, uSolC: {value: new G.Color()}, uBru: {value: new G.Color()}, uB: {value: new G.Vector2(0, 0)}};
    const mFin = mat(HONDO + CURVA + `uniform sampler2D tC,tA,tB; uniform vec2 uT,uB; uniform float uE; uniform mat4 uVI; uniform vec4 uK; uniform vec3 uSol,uSolC,uBru;
      void main(){ vec3 c=texture2D(tC,u).rgb; float z=texture2D(tZ,u).r; bool cielo=z>=.9999999; vec3 p=ojo(u,z); float d=length(p);
        if(uK.x>0.&&!cielo&&-p.z<150.){ vec2 q=u/uT-.5,f=fract(q); q=(floor(q)+.5)*uT; float s=0.,w=.0001; for(int i=0;i<4;i++){ vec2 o=vec2(float(i&1),float(i>>1)); vec2 a=texture2D(tA,q+o*uT).rg; float k=(o.x>.5?f.x:1.-f.x)*(o.y>.5?f.y:1.-f.y)*max(.001,1.-abs(a.g+p.z)/(.08-p.z*.05)); s+=a.r*k; w+=k; } float ao=mix(1.,s/w,uK.x), l=dot(c,vec3(.3,.6,.1))*uE; ao=mix(ao,1.,smoothstep(.5,2.5,l)*.5); c*=mix(vec3(ao),vec3(1.),vec3(.16,.08,.0)*(1.-ao)); }
        if(uK.z>0.&&!cielo){ vec3 v=normalize(mat3(uVI)*p); float y0=uVI[3].y, h=max(y0+v.y*d*.5,0.), f=(1.-exp(-max(d-uB.y,0.)*uB.x*exp(-h*.006)))*uK.z, s=max(dot(v,uSol),0.); c=mix(c,uBru+uSolC*(pow(s,5.)*.22+pow(s,40.)*.5),f); }
        if(uK.y>0.) c+=texture2D(tB,u).rgb/uE*.34*uK.y;
        c=aces_(c,uE);
        if(uK.w>0.){ float l=dot(c,vec3(.2126,.7152,.0722)); vec3 g=mix(vec3(l),c,1.09); g=mix(g,g*g*(3.-2.*g),.08); g*=mix(vec3(.985,1.,1.03),vec3(1.025,1.,.975),smoothstep(.1,.8,l)); vec2 e=u-.5; g*=1.-dot(e,e)*.28; c=mix(c,clamp(g,0.,1.),uK.w); }
        c=mix(c*12.92,1.055*pow(max(c,vec3(.0031308)),vec3(.41667))-.055,step(.0031308,c)); c+=(fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5)/255.; gl_FragColor=vec4(c,1.); }`, fin);

    // ---------------- el espejo del agua: la escena vista desde debajo, en pequeño
    const esp = rt({depthBuffer: true}), camE = new G.PerspectiveCamera(), espejo = {tMir: {value: esp.texture}, uMM: {value: new G.Matrix4()}, uMk: {value: new G.Vector2(0, -2.6)}}, v1 = new G.Vector3(), v2 = new G.Vector3(), pl = new G.Plane(), q4 = new G.Vector4(), c4 = new G.Vector4(), col = new G.Color(); esp.setSize(...(movil ? [320, 320] : [768, 512])); let turno = 0;
    function refleja(sc, cam, y, oculta) {
      if (movil && (turno = 1 - turno)) return; cam.updateMatrixWorld(); v1.setFromMatrixPosition(cam.matrixWorld); if (v1.y < y + .1) return; camE.position.set(v1.x, 2 * y - v1.y, v1.z); v2.set(0, 0, -1).transformDirection(cam.matrixWorld); v2.y *= -1; v2.add(camE.position); camE.up.set(0, 1, 0).transformDirection(cam.matrixWorld); camE.up.y *= -1; camE.lookAt(v2); camE.layers.mask = cam.layers.mask; camE.near = cam.near; camE.far = cam.far; camE.updateMatrixWorld(); camE.projectionMatrix.copy(cam.projectionMatrix);
      espejo.uMM.value.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(camE.projectionMatrix).multiply(camE.matrixWorldInverse);
      pl.setFromNormalAndCoplanarPoint(v1.set(0, 1, 0), v2.set(0, y + .02, 0)).applyMatrix4(camE.matrixWorldInverse); c4.set(pl.normal.x, pl.normal.y, pl.normal.z, pl.constant); const P = camE.projectionMatrix, e = P.elements; q4.set((Math.sign(c4.x) + e[8]) / e[0], (Math.sign(c4.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]); c4.multiplyScalar(2 / c4.dot(q4)); e[2] = c4.x; e[6] = c4.y; e[10] = c4.z + 1; e[14] = c4.w; camE.projectionMatrixInverse.copy(P).invert();
      const ve = oculta.map(o => o.visible), s = ren.shadowMap, au = s.autoUpdate, nu = s.needsUpdate, a = ren.getClearAlpha(), bg = sc.background; ren.getClearColor(col); for (const o of oculta) o.visible = false; s.autoUpdate = s.needsUpdate = false; sc.background = null; ren.setClearColor(0, 0); ren.setRenderTarget(esp); ren.clear(); ren.render(sc, camE); ren.setRenderTarget(null); ren.setClearColor(col, a); sc.background = bg; s.autoUpdate = au; s.needsUpdate = nu; oculta.forEach((o, i) => { o.visible = ve[i]; });
    }

    let an = 0, al = 0; const pasa = (m, a) => { hoja.material = m; ren.setRenderTarget(a); ren.render(lienzo, ori); };
    function mide() { ren.getDrawingBufferSize(tam); if (tam.x === an && tam.y === al) return; an = tam.x; al = tam.y; foto.samples = an * al > 3e6 ? 2 : 4; foto.setSize(an, al); const w = Math.ceil(an / 2), h = Math.ceil(al / 2); som.setSize(w, h); som2.setSize(w, h); uT.value.set(1 / w, 1 / h); pir.forEach((p, i) => p.setSize(Math.max(2, an >> i + 1), Math.max(2, al >> i + 1))); }
    const o = {nivel: 3, pide: {}, fijo: false}, ahora = () => efectos(o.nivel, o.pide);
    function pinta(sc, cam, {sol, solCol, bruma, densidad = 0, desde = 0} = {}) {
      mide(); const k = ahora(), au = ren.autoClear; uE.value = ren.toneMappingExposure; ren.setRenderTarget(foto); ren.render(sc, cam);
      uPI.value.copy(cam.projectionMatrixInverse); fin.uVI.value.copy(cam.matrixWorld); fin.uK.value.set(k.ao, k.brillo, bruma ? k.bruma : 0, k.color); if (bruma) { fin.uBru.value.copy(bruma); fin.uSol.value.copy(sol); fin.uSolC.value.copy(solCol); fin.uB.value.set(densidad, desde); }
      if (k.ao) { mAO.uniforms.uK.value = cam.projectionMatrix.elements[5] * .5; pasa(mAO, som); pasa(mSuav, som2); }
      if (k.brillo) { mBaja.uniforms.uUm.value = 1.15; for (let i = 0; i < N; i++) { const a = i ? pir[i - 1] : foto; tP.value = a.texture; uPaso.value.set(1 / a.width, 1 / a.height); pasa(mBaja, pir[i]); mBaja.uniforms.uUm.value = 0; } ren.autoClear = false; for (let i = N - 1; i > 0; i--) { tP.value = pir[i].texture; uPaso.value.set(1 / pir[i].width, 1 / pir[i].height); mAlza.uniforms.uG.value = .85; pasa(mAlza, pir[i - 1]); } ren.autoClear = au; }
      pasa(mFin, null);
    }
    /* Lo que se prepara por adelantado se prepara para este destino: si no, la pantalla se pararía al verlo por primera vez. */
    const sobre = f => { const a = ren.getRenderTarget(); ren.setRenderTarget(foto); try { return f(); } finally { ren.setRenderTarget(a); } };
    return {pinta, sobre, refleja, espejo, ahora, estado: o, pon(p) { Object.assign(o.pide, p); return ahora(); }};
  }
  const API = {activo: false, sirve, crea, viento, sopla, efectos, CURVA, uE, uV, uF}; if (typeof module === "object" && module.exports) module.exports = API; else raiz.TIENDA_CINE = API;
})(typeof self !== "undefined" ? self : this);
