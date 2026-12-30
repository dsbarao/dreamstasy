"use strict";
/* Escolher o tema e, dentro do app Android, cuidar do endereco, da rede e das versoes. */

/* ---------- tema ---------- */
function desenha(onde, s) { onde.replaceChildren(document.createRange().createContextualFragment(s)); }  // so arte fixa de pecas.js
function veste() {
  marca(); const d = DESENHO[tema];
  desenha($("#cena"), d ? d.cena : ""); desenha($("#arte-ver"), d ? arte(d.ver) : ""); desenha($("#arte-pedir"), d ? arte(d.pedir) : "");
  aceso.fill(0);
  for (const b of $("#lista").children) b.setAttribute("aria-pressed", b.value === tema);
  ponte?.barraClara(tema === "nanquim" || tema === "original" && matchMedia("(prefers-color-scheme:light)").matches);
}
for (const [id, [nome, amostra]] of Object.entries(TEMAS)) {
  const i = cria("i"), b = cria("button", "", "", i, cria("span", "", nome)); b.type = "button"; b.value = id; i.style.background = amostra;
  b.addEventListener("click", () => { tema = id; try { ponte ? ponte.guardaTema(id) : localStorage.setItem("tema", id); } catch {} veste(); });
  $("#lista").append(b);
}

/* ---------- janelas ---------- */
const temJanela = () => !$("#ajustes").hidden || !$("#atualiza").hidden || !$("#sem-servidor").hidden;
function prende() {
  const j = temJanela(), c = !$("#estante").hidden || !$("#ficha").hidden;
  $("main").inert = j || c; $("#estante").inert = j || !$("#ficha").hidden; $("#ficha").inert = j; document.body.classList.toggle("preso", j || c);
}
function abreAjustes() {
  if (ponte) {
    $("#casa-end").value = ponte.endereco("casa"); $("#fora-end").value = ponte.endereco("fora");
    texto($("#onde"), noAr ? `Conectado em ${location.host}` : "Sem conexão com o servidor"); mostraVersao();
  }
  avisa($("#erro-end")); $("#ajustes").hidden = false; prende(); $("#lista [aria-pressed=true]").focus({preventScroll: true});
}
function fechaAjustes() {
  if ($("#ajustes").hidden) return false;
  $("#ajustes").hidden = true; prende(); ($("#sem-servidor").hidden ? $("#abre") : $("#muda")).focus({preventScroll: true}); return true;
}
$("#abre").addEventListener("click", abreAjustes); $("#muda").addEventListener("click", abreAjustes); $("#fecha").addEventListener("click", fechaAjustes);
$("#ajustes").addEventListener("click", e => { if (e.target.id === "ajustes") fechaAjustes(); });
addEventListener("keydown", e => { if (e.key === "Escape") volta_(); });
const volta_ = () => deixa() || fechaAjustes() || $("#sem-servidor").hidden && voltaAcervo();

/* ---------- servidor (so no app) ---------- */
let noAr = null, procurando = false, outra = false, espera = 0;
function procura() {
  if (!ponte) return;
  if (procurando) { outra = true; return; }  // o endereco ou a rede mudou no meio da busca: procura de novo em seguida
  clearTimeout(espera); procurando = true; texto($("#tentando"), "Procurando o servidor…"); $("#de-novo").disabled = true; ponte.procura();
}
function resultado(r) {  // se o servidor respondeu em outro endereco, o proprio Android recarrega a pagina la
  procurando = false; $("#de-novo").disabled = false;
  if (outra) { outra = false; if (!r.achou || r.novo) return procura(); }
  if (r.achou && !r.novo) { texto($("#tentando"), ""); falhas = 0; noAr = true; $("#sem-servidor").hidden = true; prende(); acompanha(); return; }
  noAr = false; clearTimeout(relogio);
  const novo = !ponte.endereco("casa") && !ponte.endereco("fora");
  const [t, d] = r.novo ? ["Atualize o app", "Este servidor é mais novo do que o app. Toque em Ajustes e em Procurar atualização."]
    : r.rede === "nenhuma" ? ["O celular está sem rede", "Ligue o Wi-Fi ou os dados móveis. O app volta sozinho quando a rede voltar."]
    : novo ? ["Onde está o seu Dreamstasy?", "Toque em Ajustes e escreva o endereço que o instalador mostrou, como o nome ou o número do servidor na sua rede."]
    : r.vpn ? ["O servidor não respondeu", "A VPN do celular está ligada, mas o servidor não respondeu por ela nem pela rede de casa. Veja se ele está ligado e, fora de casa, se o Tailscale está conectado."]
    : r.rede === "wifi" ? ["O servidor não respondeu", "Em casa: veja se ele está ligado e se o celular está no Wi-Fi de casa. Em outro Wi-Fi: ligue o Tailscale."]
    : ["O servidor não respondeu", "Você está nos dados móveis. Fora de casa, o app só chega ao servidor por uma VPN, como o Tailscale."];
  texto($("#t-sem"), t); texto($("#d-sem"), d); $("#vpn").hidden = !r.tailscale || novo || r.novo || r.rede === "nenhuma";
  $("#sem-servidor").hidden = false; prende(); texto($("#tentando"), "Tento de novo sozinho a cada 15 segundos");
  espera = setTimeout(() => { if (!document.hidden) procura(); }, 15000);
}
$("#de-novo").addEventListener("click", procura);
$("#vpn").addEventListener("click", () => ponte?.abreTailscale());
$("#enderecos").addEventListener("submit", e => {
  e.preventDefault(); const erro = ponte?.guardaEnderecos($("#casa-end").value, $("#fora-end").value) || "";
  avisa($("#erro-end"), erro); if (!erro) { fechaAjustes(); procura(); }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden && noAr === false) procura(); });
addEventListener("scroll", () => document.documentElement.classList.toggle("rolou", scrollY > 24), {passive: true});

/* ---------- versao nova do app ---------- */
let nova = null, vista = 0, pediu = false, ocupado = false;
function mostraVersao(t) {
  texto($("#versao-app"), t || `Você está na versão ${ponte.versao()}` + (nova ? `. A ${nova.nome} está disponível` : ""));
  texto($("#ve-versao"), nova ? `Ver a versão ${nova.nome}` : "Procurar atualização");
}
function chegouVersao(r) {
  if (!r.erro) nova = r.nova;
  mostraVersao(r.erro ? "Não consegui procurar agora. Veja a internet e tente mais tarde" : pediu && !nova ? `A versão ${ponte.versao()} é a mais nova` : "");
  if (nova && !ocupado && (pediu || r.avisar)) abreNova();
  pediu = false;
}
function abreNova() {
  fechaAjustes(); texto($("#qual"), `Versão ${nova.nome}, ${tamanho(nova.tamanho)}`); $("#novidades").replaceChildren(...nova.novidades.map(n => cria("li", "", n)));
  texto($("#passo"), "O app fecha para atualizar. Depois é só abrir de novo; seus ajustes ficam.");
  $("#baixando-app").hidden = true; $("#aceita").disabled = $("#depois").disabled = false; $("#atualiza").hidden = false; prende(); $("#aceita").focus({preventScroll: true});
}
function deixa() {
  if ($("#atualiza").hidden) return false;
  if (!ocupado) { ponte?.depois(); $("#atualiza").hidden = true; prende(); }
  return true;
}
function baixando(pct) {
  $("#baixando-app").hidden = false; $("#baixando-app i").style.transform = `scaleX(${pct / 100})`;
  texto($("#passo"), pct < 100 ? `Baixando… ${pct}%` : "Instalando… Se o Android perguntar, confirme.");
}
function parou(motivo) { ocupado = false; $("#baixando-app").hidden = true; texto($("#passo"), motivo); $("#aceita").disabled = $("#depois").disabled = false; }
$("#aceita").addEventListener("click", () => { ocupado = true; $("#aceita").disabled = $("#depois").disabled = true; baixando(0); ponte?.atualiza(); });
$("#depois").addEventListener("click", deixa);
$("#ve-versao").addEventListener("click", () => { if (nova) return abreNova(); pediu = true; mostraVersao("Procurando…"); ponte?.procuraVersao(); });

/* chamadas pelo Android e pelo inicio.js */
window.App = {
  resultado, versao: chegouVersao, baixando, parou, voltar: volta_,
  caiu: procura,
  voltou() { noAr = true; if (ponte && Date.now() - vista > 21600000) { vista = Date.now(); ponte.procuraVersao(); } },
  rede() { if (noAr !== true) procura(); else acompanha(); },
  margens(alto, baixo) { const s = document.documentElement.style; s.setProperty("--alto", alto + "px"); s.setProperty("--baixo", baixo + "px"); },
};
$("#so-app").hidden = !ponte; $("#so-pagina").hidden = !!ponte;
if (ponte) App.margens(ponte.margemAlta(), ponte.margemBaixa());
veste(); procura();
