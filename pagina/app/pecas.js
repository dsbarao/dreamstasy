"use strict";
/* Arte original dos temas: cenario do topo, desenho dos dois cartoes e as pecas que acendem com o progresso das legendas. */
const quieto = matchMedia("(prefers-reduced-motion:reduce)"), aceso = new Float32Array(9);
let alvo = 0;      // quanto do trabalho esta pronto, de 0 a 1 (inicio.js atualiza): acende as pecas do topo

/* ---------- ajudantes de desenho ---------- */
const TAU = Math.PI * 2, X0 = 314, Y0 = 100;      // centro do desenho nos cartoes, atras do icone
const cena = s => `<div class="astro"></div><svg viewBox="0 0 1200 230" preserveAspectRatio="xMidYMax slice">${s}</svg>`;
const arte = s => `<svg viewBox="0 0 430 250" preserveAspectRatio="xMaxYMid slice">${s}</svg>`;
const volta = (n, f) => Array.from({length: n}, (_, i) => f(i, i / n * TAU)).join("");
const chao = c => `<path fill="${c}" d="M0 206c220-22 380 14 620-2s380-16 580 4v190H0z"/>`;
const em = (x, y, s, g, d) => `<g transform="translate(${x} ${y}) rotate(${g}) scale(${s})">${d}</g>`;

const cacto = (x, h) => `<path d="M${x} 222v-${h}M${x - h * .32} ${222 - h * .72}v${h * .22}q0 ${h * .12} ${h * .32} ${h * .12}M${x + h * .3} ${222 - h * .86}v${h * .2}q0 ${h * .12}-${h * .3} ${h * .12}"/>`;
const casa = (x, w, h) => `<path d="M${x} 230v-${h}h${w}v${h}z"/><path d="M${x - 10} ${230 - h}l${w / 2 + 10}-${w * .55} ${w / 2 + 10} ${w * .55}z"/>`;
const pipa = (a, b, rabo) => `<path d="M0-34 24-4 0 36-24-4z" fill="${a}"/><path d="M0-34V36L-24-4z" fill="${b}"/><path d="M0-34V36M-24-4H24" stroke="#0d1210" stroke-width="2"/><path d="M0 36q14 14 0 28t0 28" fill="none" stroke="${rabo}" stroke-width="4" stroke-linecap="round"/>`;
const moinho = (x, y, s, g) => em(x, y, s, 0, `<path fill="#f5e4bd" d="M-9 8 9 8 17 110H-17z"/><path fill="#b8481c" d="M-14 8 0-16 14 8z"/><g fill="#fff6dc" stroke="#7a4a1c" stroke-width="2" transform="rotate(${g})">${volta(4, i => `<path transform="rotate(${i * 90})" d="M-3 0V-62H13V-14z"/>`)}</g><circle r="5" fill="#7a4a1c"/>`);
const bambu = (x, h, w, g) => em(x, 232, 1, g, volta(Math.ceil(h / 34), i => `<path d="M0-${i * 34 + 3}v-27" stroke-width="${w}"/>`) + `<path stroke-width="${w * .45}" d="M0-${h * .55}q26-22 58-16M0-${h * .8}q-24-24-56-14M0-${h * .92}q20-28 46-34"/>`);
const petala = "M0 0C-26-18-24-54 0-66 24-54 26-18 0 0z";
const flor = (x, y, s, g, cor, miolo) => em(x, y, s, g, `<g fill="${cor}">${volta(5, i => `<path transform="rotate(${i * 72})" d="${petala}"/>`)}</g><circle r="11" fill="${miolo}"/>`);
const lanterna = (x, y, s) => em(x, y, s, 0, `<path fill="#1b0f33" d="M-34 0Q0-34 34 0zM-18 34H18L24 44H-24zM-8 44H8V96H-8zM-26 96H26V108H-26z"/><path fill="#ffd98a" d="M-18 0H18V34H-18z"/><path stroke="#1b0f33" stroke-width="4" d="M-18 0V34M0 0V34M18 0V34"/>`);
const palma = (x, y, s, cor) => em(x, y, s, 0, `<path fill="none" stroke="${cor}" stroke-width="12" d="M0 0q-12-60 6-120"/><g fill="${cor}">${[-150, -115, -70, -30, 5, 40].map(g => `<path transform="translate(6 -120) rotate(${g})" d="M0 0Q44-30 92 6 44-6 0 0z"/>`).join("")}</g>`);
const folhona = (g, c) => `<g transform="translate(${X0} ${Y0}) rotate(${g})"><path fill="${c}" d="M74 0Q110-58 190-42 246-22 262 0 246 22 190 42 110 58 74 0z"/><path stroke="#052a1c" stroke-width="3" opacity=".6" d="M80 0H250M118 0l26-34M118 0l26 34M156 0l28-36M156 0l28 36M194 0l24-28M194 0l24 28"/></g>`;

/* ---------- um conjunto por tema ----------
   n: quantas pecas | forma: em FORMAS (ou "lua", desenhada a parte) | cor: acesa | pedra: apagada | grao: o que flutua no ar */
const DESENHO = {
deserto: {n: 8, forma: "sol", gira: 1, cor: () => [255, 176, 46], pedra: [120, 98, 104], grao: "brilho", corGrao: "#ffd98a",
  cena: cena(
    `<path fill="#a2473c" d="M0 168q120-70 250-30t230-10 240 6 250-30 230 40v96H0z"/><path fill="#6d2a40" fill-rule="evenodd" d="M130 230V120q0-54 74-54t92 54v110h-46v-92q-2-28-40-28t-38 28v92zM900 230V150q10-40 66-40t84-26q56 0 66 60v86z"/><path fill="#4b1c3f" d="M0 196q200-46 420-8t420-6 360-4v52H0z"/><g fill="none" stroke="#15204f" stroke-width="13" stroke-linecap="round">${cacto(70, 84)}${cacto(424, 58)}${cacto(800, 72)}${cacto(1150, 92)}</g>${chao("#0a1236")}`),
  ver: `<g id="varre" fill="#fff3b8" opacity=".55">${volta(12, i => `<path transform="rotate(${i * 30} ${X0} ${Y0})" d="M${X0 - 9} ${Y0 - 72}h18l-9-${i % 2 ? 44 : 78}z"/>`)}</g><path fill="#e2862b" d="M0 214q110-40 220-14t210-22v72H0z"/><path fill="#a2473c" d="M0 236q130-30 250-8t180-14v36H0z"/>`,
  pedir: `<g fill="none" stroke="#9dffc4" stroke-width="3" opacity=".55"><ellipse cx="314" cy="196" rx="60" ry="10"/><ellipse cx="314" cy="196" rx="104" ry="19"/><ellipse cx="314" cy="196" rx="152" ry="30"/></g>${palma(214, 214, 1.1, "#04240f")}${palma(408, 216, 1.25, "#04240f")}<g id="feixe" fill="#fff3b8">${[[180, 40], [262, 18], [370, 26], [240, 74], [404, 78]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.500"/>`).join("")}</g>`},
vento: {n: 6, forma: "pipa", cor: i => i % 2 ? [255, 206, 84] : [255, 122, 48], pedra: [96, 108, 116], grao: "folha", corGrao: "#a8e063",
  cena: cena(
    `<path fill="#4f8f5a" d="M0 150q170-90 340-30t330-10 280-6 250-10v136H0z"/>${moinho(196, 84, 1, 18)}${moinho(1010, 72, 1.1, 50)}${moinho(716, 112, .7, 32)}<path fill="#2c6348" d="M0 190q200-54 400-14t420-14 380-4v72H0z"/><g fill="#173b30">${casa(330, 54, 44)}${casa(396, 40, 32)}${casa(846, 56, 42)}${casa(80, 46, 36)}${casa(1110, 48, 40)}</g><path fill="#ffd27a" d="M350 200h14v14h-14zM866 202h14v14h-14zM98 206h12v12H98zM1126 204h12v12h-12z"/>${chao("#0f211c")}`),
  ver: `<g fill="none" stroke="#f2fdff" stroke-linecap="round"><g id="feixe"><path stroke-width="7" opacity=".85" d="M120 66H284q40 0 40-32t-32-26M150 176H372q36 0 36-30t-28-26"/><path stroke-width="4" opacity=".6" d="M176 40h70M96 96h110M206 206h120M330 60h84M116 146h84"/></g></g>${em(196, 122, .62, 24, pipa("#ffc04d", "#f56a0c", "#ffe08a"))}`,
  pedir: `<path fill="#7a2506" opacity=".6" d="M0 210q120-50 230-16t200-24v80H0z"/>${em(214, 70, .9, -20, pipa("#fff0c9", "#ffd27a", "#fff0c9"))}${em(400, 62, .7, 26, pipa("#8fe8ff", "#1f78d6", "#d8f6ff"))}<path d="M208 104Q190 190 96 250M404 100Q420 190 330 250" fill="none" stroke="#fff0c9" stroke-width="2" opacity=".7"/>`},
nanquim: {n: 5, forma: "lua", cor: () => [178, 238, 255], pedra: [70, 74, 84], grao: "cinza", corGrao: "#0b0b0e",
  cena: cena(
    `<path fill="#8b93a0" opacity=".8" d="M0 190Q90 170 150 96q26-34 50 2 40 60 96 74 60-70 104-128 22-28 46 4 60 88 150 128 70-40 120-108 24-30 48 2 46 66 116 86 60-40 108-104 24-28 46 2 60 84 166 120v60H0z"/><path fill="#4a505c" d="M0 214q120-8 210-62 30-16 56 4 70 46 170 50 110-12 190-62 28-14 54 4 80 50 190 54 90-6 170-50 80 40 160 48v30H0z"/><g fill="none" stroke="#0f1014" stroke-linecap="round">${bambu(74, 200, 11, 2)}${bambu(120, 150, 8, -4)}${bambu(1100, 210, 12, -3)}${bambu(1052, 140, 8, 5)}</g>${chao("#0b0b0e")}`),
  ver: `<g fill="none" stroke-linecap="round"><path stroke="#4fd0ff" stroke-width="15" d="M388 52A88 88 0 1 0 402 98"/><path stroke="#fff" stroke-width="7" d="M380 44A88 88 0 1 0 406 88"/><path stroke="#fff" stroke-width="2" opacity=".7" d="M394 40A100 100 0 1 0 416 110"/></g><g id="feixe" fill="#fff" opacity=".85"><circle cx="410" cy="66" r="5"/><circle cx="422" cy="50" r="3"/><circle cx="200" cy="204" r="4"/></g>`,
  pedir: `<g fill="none" stroke="#fff" stroke-linecap="round" opacity=".5">${em(196, 26, 1, 0, bambu(0, 220, 10, 5))}${em(420, 26, 1, 0, bambu(0, 200, 8, -8))}</g><g id="feixe" fill="none" stroke="#ffd0a8" stroke-width="3" opacity=".8"><circle cx="314" cy="100" r="72"/><circle cx="314" cy="100" r="94" stroke-dasharray="3 14" stroke-linecap="round"/></g>`},
crepusculo: {n: 6, forma: "flor", cor: () => [255, 140, 214], pedra: [104, 92, 122], grao: "petala", corGrao: "#ffc4e6",
  cena: cena(
    `<path fill="#6d2f7c" d="M0 160q150-100 300-40t300-20 300 10 300-20v140H0z"/><path fill="#341a4e" d="M0 200q200-36 420-10t420-10 360 0v50H0z"/>${lanterna(236, 104, 1.05)}${lanterna(1096, 126, .85)}<path fill="none" stroke="#1b0f33" stroke-width="16" stroke-linecap="round" d="M930 226q-14-70 14-104t58-58M944 122q-30-30-62-34"/><g fill="#8d3f86"><circle cx="882" cy="80" r="42"/><circle cx="944" cy="50" r="52"/><circle cx="1008" cy="70" r="46"/></g>${[[868, 70], [910, 96], [940, 36], [978, 76], [1022, 58], [958, 8]].map(([x, y], i) => flor(x, y, .22, i * 23, "#ffc4e6", "#ffe08a")).join("")}<path fill="none" stroke="#b3101f" stroke-width="9" d="M430 214q90-62 180 0M430 196q90-62 180 0M456 200v-20M520 184v-20M584 200v-20"/>${chao("#170f2c")}`),
  ver: `<g transform="translate(314 214)"><g id="leque">${volta(9, i => `<path transform="rotate(${-72 + i * 18})" fill="${i % 2 ? "#ffcf5e" : "#fff0c4"}" stroke="#5a0a18" stroke-width="3" d="M-7-46-29-196Q0-208 29-196L7-46z"/>`)}${volta(9, i => `<path transform="rotate(${-72 + i * 18})" stroke="#5a0a18" stroke-width="5" d="M0 0V-60"/>`)}</g><circle r="9" fill="#ffcf5e" stroke="#5a0a18" stroke-width="3"/></g>`,
  pedir: `<g id="varre">${flor(X0, Y0, 1.75, 0, "#ffd0f0", "#fff")}</g>${flor(176, 44, .5, 20, "#fff0fb", "#ffcf5e")}${flor(150, 128, .32, 50, "#e8b8ff", "#ffcf5e")}`},
selva: {n: 6, forma: "gema", gira: .4, cor: i => i % 2 ? [255, 206, 74] : [88, 222, 122], pedra: [86, 104, 100], grao: "brilho", corGrao: "#f4ffb0",
  cena: cena(
    `<path fill="#3d9a8c" d="M0 150q140-70 290-30t310-20 300 10 300-30v150H0z"/><path fill="#2c7f66" d="M760 230V196h40V166h38V136h38V108h72v28h38v30h38v30h40v34z"/><path fill="#14564a" d="M898 230v-94h28v94zM878 108h68V92H878z"/><path fill="#dffcf4" opacity=".9" d="M330 128q10-10 20 0l8 90h-36z"/><path fill="#1f6e58" d="M0 192q180-40 330 14 130-50 330-14t540-8v46H0z"/>${palma(90, 226, 1.25, "#0e4438")}${palma(212, 228, .85, "#14564a")}${palma(1112, 228, 1.3, "#0e4438")}${palma(640, 226, .8, "#14564a")}${chao("#0b2b26")}`),
  ver: `${[-160, -118, -78, -36, 6, 48, 92, 136].map((g, i) => folhona(g, i % 2 ? "#0f6b3c" : "#1f8a4c")).join("")}<g id="feixe" fill="#fbffe0" opacity=".9"><circle cx="246" cy="44" r="4"/><circle cx="388" cy="56" r="5"/><circle cx="254" cy="162" r="5"/><circle cx="380" cy="150" r="3"/></g>`,
  pedir: `<g fill="none" stroke="#5a2a06" stroke-width="3" opacity=".55"><path d="M150 30q60 40 130 10t150 20M130 90q70 40 120 10M390 110q30-10 50 6M120 210q90-50 170-10t150-20M150 160q50-20 90 4"/></g><path d="M176 78q-6 50 40 56t62 40" fill="none" stroke="#3a1a04" stroke-width="7" stroke-dasharray="2 16" stroke-linecap="round"/><path fill="#ec5446" stroke="#3a1a04" stroke-width="4" d="M176 70q-24-28-24-44a24 24 0 0 1 48 0q0 16-24 44z"/><circle cx="176" cy="26" r="8" fill="#fff3c4"/><circle cx="314" cy="100" r="86" fill="none" stroke="#fff3c4" stroke-width="4" opacity=".7"/>`},
};

/* ---------- malhas simples, com frente, verso e lados ---------- */
function extrude(P, e) {
  const F = [P.map(([x, y]) => [x, y, e]), P.map(([x, y]) => [x, y, -e]).reverse()];
  P.forEach(([x, y], i) => { const [a, b] = P[(i + 1) % P.length]; F.push([[x, y, e], [x, y, -e], [a, b, -e], [a, b, e]]) });
  return F;
}
const roda = (n, raio) => Array.from({length: n}, (_, i) => { const a = i / n * TAU, r = raio(a, i); return [Math.sin(a) * r, -Math.cos(a) * r] });
const FORMAS = {
  sol: extrude(roda(20, (a, i) => i % 2 ? .74 : 1.12), .16),
  pipa: extrude([[0, -1.2], [.86, -.18], [0, 1.2], [-.86, -.18]], .07),
  flor: extrude(roda(40, a => .52 + .6 * Math.abs(Math.cos(a * 2.5))), .14),
  gema: (() => {
    const n = 8, aro = (r, y) => Array.from({length: n}, (_, i) => [Math.cos(i / n * TAU) * r, y, Math.sin(i / n * TAU) * r]);
    const A = aro(.52, -.62), B = aro(.96, -.2), F = [A];
    for (let i = 0; i < n; i++) { const j = (i + 1) % n; F.push([A[i], A[j], B[j], B[i]], [B[i], B[j], [0, 1, 0]]) }
    return F;
  })(),
};

/* raios do Sol do Deserto: pintados uma vez; o CSS so gira a imagem pronta, o que pesa pouco */
(() => {
  const g = $("#raios").getContext("2d"), G = g.createRadialGradient(350, 350, 0, 350, 350, 340);
  G.addColorStop(0, "#ffe48a"); G.addColorStop(1, "#ffe48a00"); g.fillStyle = G; g.beginPath();
  for (let i = 0; i < 24; i++) { const a = i / 24 * TAU; g.moveTo(350, 350); g.arc(350, 350, 345, a, a + TAU / 72) }
  g.fill();
})();

/* ---------- animacao ---------- */
(() => {
  const c = $("#pecas"), g = c.getContext("2d"), L = [-.42, -.72, .55];
  const graos = Array.from({length: 22}, () => ({x: Math.random(), y: Math.random(), v: .02 + Math.random() * .04, r: Math.random() * 6, s: .6 + Math.random()}));
  const mistura = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
  let vista = true, antes = 0, t = 3;
  new IntersectionObserver(e => vista = e[0].isIntersecting).observe(c);

  function flutua(d, w, h, dt) {
    g.fillStyle = d.corGrao;
    for (const p of graos) {
      if (!quieto.matches) { p.y = (p.y + p.v * dt * (d.grao === "cinza" || d.grao === "brilho" ? -1 : 1) + 1) % 1; p.x += Math.sin(t + p.r) * .0004 }
      const s = p.s;
      g.save(); g.translate(p.x * w, p.y * h); g.rotate(p.r + t * .6); g.globalAlpha = .75 * Math.sin(p.y * Math.PI); g.beginPath();
      if (d.grao === "brilho") g.arc(0, 0, 2.2 * s, 0, 7);
      else if (d.grao === "cinza") g.rect(-2 * s, -s, 4 * s, 2 * s);
      else g.ellipse(0, 0, 7 * s, 3 * s * (.4 + .6 * Math.abs(Math.cos(t * 1.5 + p.r))), 0, 0, 7);
      g.fill(); g.restore();
    }
  }
  /* cada lua mostra uma fase; quando acende, fica cheia */
  function lua(X, Y, k, l, cor, i) {
    const fase = Math.max(l, .12 + i * .1), r = k * .95;
    g.save(); g.translate(X, Y); g.rotate(-.35);
    g.beginPath(); g.arc(0, 0, r, 0, 7); g.fillStyle = "#16181d"; g.fill();
    g.beginPath(); g.arc(0, 0, r, -Math.PI / 2, Math.PI / 2);
    const m = 1 - 2 * fase; g.ellipse(0, 0, Math.abs(m) * r, r, 0, Math.PI / 2, -Math.PI / 2, m > 0); g.closePath();
    g.fillStyle = `rgb(${cor.map(x => x | 0)})`; g.fill();
    g.save(); g.clip(); g.fillStyle = "#00203022"; for (const [x, y, s] of [[.3, -.3, .24], [.5, .3, .16], [-.2, .35, .2], [-.45, -.2, .14]]) { g.beginPath(); g.arc(x * r, y * r, s * r, 0, 7); g.fill() } g.restore();
    g.beginPath(); g.arc(0, 0, r, 0, 7); g.strokeStyle = "#0a0c12"; g.lineWidth = 2.4; g.stroke(); g.restore();
  }
  function malha(d, X, Y, k, l, cor, i) {
    const gema = d.forma === "gema", gira = gema ? t * .7 + i : Math.sin(t * .6 + i) * .7;
    const rola = d.forma === "sol" ? t * (.2 + l * .5) + i : d.forma === "pipa" ? .3 * Math.sin(t * .9 + i * 2) : .25 * Math.sin(t * .7 + i * 2);
    const C = Math.cos(gira), S = Math.sin(gira), c2 = Math.cos(rola), s2 = Math.sin(rola), ci = Math.cos(.3), si = Math.sin(.3) * (gema ? -1 : 1);
    const R = ([x, y, z]) => { let a = x * c2 - y * s2, b = x * s2 + y * c2; [a, z] = [a * C + z * S, z * C - a * S]; return [a, b * ci - z * si, b * si + z * ci] };
    if (d.forma === "pipa") {               // rabiola
      const p = R([0, 1.2, 0]); g.beginPath(); g.moveTo(X + p[0] * k, Y + p[1] * k);
      for (let q = 1; q <= 10; q++) g.lineTo(X + p[0] * k + Math.sin(t * 2.4 + i + q * .8) * q * k * .035, Y + (p[1] + q * .12) * k);
      g.strokeStyle = `rgb(${cor.map(x => x | 0)})`; g.lineWidth = 3; g.lineCap = "round"; g.stroke();
    }
    const faces = FORMAS[d.forma].map((f, fi) => {
      const P = f.map(R), u = P[1].map((x, j) => x - P[0][j]), v = P[2].map((x, j) => x - P[0][j]), frente = !gema && fi < 2;
      let N = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      if (frente) N = R([0, 0, fi ? -1 : 1]);
      else { const m = P.reduce((s, p) => s.map((x, j) => x + p[j] / P.length), [0, 0, 0]); if (gema && N[0] * m[0] + N[1] * m[1] + N[2] * m[2] < 0) N = N.map(x => -x) }
      const T = Math.hypot(...N) || 1;
      return {P, N: N.map(x => x / T), z: P.reduce((s, p) => s + p[2], 0) / P.length, frente};
    }).filter(f => f.N[2] > 0 || (!gema && !f.frente)).sort((x, y) => (x.frente - y.frente) || x.z - y.z);
    g.lineJoin = "round";
    for (const f of faces) {
      const luz = Math.max(0, f.N[0] * L[0] + f.N[1] * L[1] + f.N[2] * L[2]), m = f.frente || gema ? .5 + .7 * luz : .4, br = Math.pow(luz, 6) * 90 * (.35 + .65 * l);
      g.beginPath(); f.P.forEach((p, j) => g[j ? "lineTo" : "moveTo"](X + p[0] * k, Y + p[1] * k)); g.closePath();
      g.fillStyle = `rgb(${cor.map(x => Math.min(255, x * m + br) | 0)})`; g.fill();
      g.strokeStyle = gema ? `rgba(255,255,255,${.15 + .5 * l})` : f.frente ? "#0a0c12" : g.fillStyle; g.lineWidth = gema ? 1.2 : 2.4; g.stroke();
    }
    if (d.forma === "sol" || d.forma === "flor") {   // miolo, na face virada para quem olha
      const e = R([0, 0, C > 0 ? .17 : -.17]), r = d.forma === "sol" ? .5 : .24;
      g.beginPath(); g.ellipse(X + e[0] * k, Y + e[1] * k, k * r * Math.max(.12, Math.abs(C)), k * r, 0, 0, 7);
      g.fillStyle = `rgb(${mistura(d.pedra.map(x => x * .7), d.forma === "sol" ? [255, 240, 170] : [255, 224, 120], l).map(x => x | 0)})`; g.fill();
    }
    if (d.forma === "pipa") {               // varetas
      g.strokeStyle = "#0a0c12"; g.lineWidth = 1.6; g.beginPath();
      for (const [a, b] of [[[0, -1.2, .08], [0, 1.2, .08]], [[-.86, -.18, .08], [.86, -.18, .08]]]) { const p = R(a), q = R(b); g.moveTo(X + p[0] * k, Y + p[1] * k); g.lineTo(X + q[0] * k, Y + q[1] * k) }
      g.stroke();
    }
  }
  function quadro(agora) {
    requestAnimationFrame(quadro);
    const d = DESENHO[tema];
    if (!d || !vista || document.hidden || agora - antes < 30) return;     // 30 quadros por segundo poupam bateria
    const dt = Math.min(.05, (agora - antes) / 1000); antes = agora; if (!quieto.matches) t += dt;
    const q = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * q) || c.height !== Math.round(h * q)) { c.width = Math.round(w * q); c.height = Math.round(h * q) }
    g.setTransform(q, 0, 0, q, 0, 0); g.clearRect(0, 0, w, h);
    flutua(d, w, h, dt);
    const estreito = w < 620, rx = Math.min(w * .40, 430), ry = h * (estreito ? .27 : .265), b = estreito ? 30 : 46, es = [];
    for (let i = 0; i < d.n; i++) {
      aceso[i] += (Math.min(1, Math.max(0, alvo * d.n - i)) - aceso[i]) * (quieto.matches ? 1 : .08);
      const a = i / d.n * TAU + t * .16; es.push([Math.sin(a), a, i]);
    }
    es.sort((x, y) => x[0] - y[0]);
    for (const [z, a, i] of es) {
      const k = b * (1 + z * .24), X = w / 2 + Math.cos(a) * rx, Y = h * .515 + z * ry + Math.sin(t * 1.3 + i * 1.7) * 6, l = aceso[i], cor = mistura(d.pedra, d.cor(i), l);
      if (l > .02) {
        const r = k * 2.1, G = g.createRadialGradient(X, Y, k * .3, X, Y, r);
        G.addColorStop(0, `rgba(${d.cor(i)},${.7 * l})`); G.addColorStop(1, `rgba(${d.cor(i)},0)`); g.fillStyle = G; g.fillRect(X - r, Y - r, 2 * r, 2 * r);
      }
      d.forma === "lua" ? lua(X, Y, k, l, cor, i) : malha(d, X, Y, k, l, cor, i);
    }
  }
  requestAnimationFrame(quadro);
})();
