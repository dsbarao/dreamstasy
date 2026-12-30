/* A tela do dia a dia: le /situacao e mostra. O que um servidor nao manda, nao aparece. */
"use strict";
const PROGRAMAS = [["Jellyfin", 8096, "assistir"], ["Seerr", 5055, "catálogo"], ["Radarr", 7878, "ajustes de filmes"], ["Sonarr", 8989, "ajustes de séries"],
  ["Bazarr", 6767, "legendas"], ["Prowlarr", 9696, "fontes de busca"], ["qBittorrent", 8080, "downloads"]];
const ICONES = {Jellyfin: "M3 5h18v13H3zM10 8.500v6l5-3zM8 21h8", Seerr: "M10.500 3.500a7 7 0 1 0 0 14 7 7 0 0 0 0-14M15.800 15.800l5.200 5.200M10.500 7.500v6M7.500 10.500h6",
  Radarr: "M3 10h18v9.500H3zM3 10l1-4.500 16.500-1.600L21 7.500zM8 5.200 9.500 9.800M13.500 4.600l1.500 4.600", Sonarr: "M3 9h18v11.500H3zM5.500 6h13M8 3h8", Bazarr: "M3 5h18v14H3zM6.500 12h4M13 12h4.500M6.500 15.500h7M16 15.500h1.500",
  Prowlarr: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M3 12h18M12 3c5.200 5.400 5.200 12.600 0 18M12 3c-5.200 5.400-5.200 12.600 0 18", qBittorrent: "M12 3.500v11.500M7 10.500l5 5 5-5M4 20.500h16"};
const PALAVRA = {movendo: "guardando", conferindo: "conferindo", preparando: "preparando", parado: "sem ninguém enviando", erro: "com erro", fila: "na fila", pausado: "pausado"};
let dentro = false, falhas = 0, relogio = 0, procurei = 0, mandando = false, ultimas = null, certeza = null, parados = [];

function cria(tag, classe, texto, ...filhos) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto) e.textContent = texto;
  e.append(...filhos); return e;
}
const era = new WeakMap();
function troca(alvo, filhos) {  // so mexe na tela quando algo mudou: preserva o foco e o clique
  const nova = cria("div", "", "", ...filhos);
  if (era.get(alvo) === nova.innerHTML) return;
  const id = alvo.contains(document.activeElement) && document.activeElement.dataset.chave;
  era.set(alvo, nova.innerHTML); alvo.replaceChildren(...nova.childNodes);
  if (id) [...alvo.querySelectorAll("button")].find(b => b.dataset.chave === id)?.focus();
}
const texto = (e, t) => { if (e.textContent !== t) e.textContent = t; };
const numero = (v, casas = 0) => v.toLocaleString("pt-BR", {maximumFractionDigits: casas});
function tamanho(b) { let i = 0; for (; b >= 1000 && i < 4; i++) b /= 1000; return numero(b, i > 2 ? 1 : 0) + " " + ["B", "kB", "MB", "GB", "TB"][i]; }
function tempo(s) { return s < 90 ? "menos de 2 min" : s < 5400 ? Math.round(s / 60) + " min" : s < 129600 ? numero(s / 3600) + " h" : numero(s / 86400) + " dias"; }
function avisa(onde, t) { onde.textContent = t || ""; onde.hidden = !t; }

async function chama(caminho, corpo) {
  const r = await fetch(caminho, corpo ? {method: "POST", headers: {"Content-Type": "application/json", "X-Dreamstasy": "1"}, body: JSON.stringify(corpo)} : {signal: AbortSignal.timeout(6000)});  // servidor desligado nao recusa: so nao responde
  return [r.status, await r.json()];
}

function mostra(sim) {
  dentro = sim; $("#entrar").hidden = sim; $("#painel").hidden = !sim;
  if (!sim) { texto($("#titulo"), "Entrar"); ($("#usuario").value ? $("#senha") : $("#usuario")).focus(); }
}

function bonito(n) {  // "Nome.Da.Serie.S08E07.1080p.WEB-GRUPO" vira "Nome Da Serie · T8 E7"
  const s = n.replace(/\.(mkv|mp4|avi)$/i, "").replace(/^\[[^\]]*\]\s*/, "").replace(/[._]+/g, " ").trim();
  let m = s.match(/^(.+?)[ -]*\bS(\d{1,2})(?: ?E(\d{1,3})(?: ?- ?E?(\d{1,3})(?!\d))?)?(?!\d)/i);
  if (m) return m[1].replace(/[ ([-]+$/, "").replace(/ \(?((?:19|20)\d\d)\)?$/, " ($1)") + ` · T${+m[2]}` + (m[4] ? ` E${+m[3]} a E${+m[4]}` : m[3] ? ` E${+m[3]}` : " completa");
  const curto = s.replace(/[ ([]+(2160p|1080p|720p|480p|WEB|BluRay|x26[45]|HEVC)\b.*$/i, "");
  m = curto.match(/^(.+)[ ([]+((?:19|20)\d\d)\b/);
  return m ? `${m[1].replace(/[ -]+$/, "")} (${m[2]})` : curto || n;
}
function nome(n) { const b = cria("b", "", bonito(n)); b.title = n; return b; }

function linhaDownload(d) {
  const partes = d.situacao === "baixando"
    ? [numero(Math.floor(d.pct)) + "%", d.velocidade && tamanho(d.velocidade) + "/s", d.falta && "falta " + tempo(d.falta)] : [d.pct < 100 && numero(Math.floor(d.pct)) + "%", PALAVRA[d.situacao]];
  const barra = cria("i"), li = cria("li", "linha", "", cria("div", "par", "", nome(d.nome), cria("span", "calmo", partes.filter(Boolean).join(" · "))), cria("div", "trilho", "", barra));
  barra.dataset.pct = d.pct; return li;
}
function pintaDownloads(d) {
  const s = $("#downloads"), [lista, prontos] = s.querySelectorAll("ul"), v = s.querySelector(".vazio"), mais = s.querySelector("details");
  if (!d || d.erro) { texto(v, d ? "O qBittorrent não está respondendo." : "Olhando…"); v.hidden = false; troca(lista, []); mais.hidden = true; texto(s.querySelector("span"), ""); return; }
  const indo = d.lista.filter(x => x.situacao !== "baixado"), feitos = d.lista.filter(x => x.situacao === "baixado");
  texto(s.querySelector(".topo span"), d.velocidade ? tamanho(d.velocidade) + "/s" : "");
  v.hidden = indo.length > 0; texto(v, "Nada baixando agora.");
  troca(lista, indo.map(linhaDownload));
  for (const b of lista.querySelectorAll("i")) b.style.transform = `scaleX(${b.dataset.pct / 100})`;
  mais.hidden = !feitos.length; texto(mais.querySelector("summary"), feitos.length === 1 ? "1 já baixado" : feitos.length + " já baixados");
  troca(prontos, feitos.map(x => cria("li", "linha", "", cria("div", "par", "", nome(x.nome), cria("span", "calmo", tamanho(x.tamanho))))));
}

function pintaParados(lista) {
  parados = lista;
  $("#parados").hidden = !lista.length;
  troca($("#parados ul"), lista.map(p => {
    const li = cria("li", "linha", "", p.situacao === "guardado" ? cria("b", "", p.nome) : nome(p.nome));
    if (p.situacao === "guardado") { li.append(cria("div", "calmo", p.texto || "Guardado na biblioteca.")); return li; }
    li.append(cria("div", "calmo", p.motivo + "."));
    if (p.dica) li.append(cria("div", "", p.dica + "."));
    if (p.aviso) li.append(cria("div", "", p.aviso));
    if (p.situacao === "importando") li.append(cria("div", "", p.fazendo || "Guardando…"));
    else if (certeza?.id === p.id && p.opcoes[certeza.opcao]?.nome === certeza.nome) {
      const b = (rotulo, sim, classe) => { const x = cria("button", classe, rotulo); x.type = "button"; x.dataset.chave = p.id + sim; x.dataset[sim] = "1"; return x; };
      li.append(cria("div", "", p.opcoes[certeza.opcao].pergunta), cria("div", "opcoes", "", b("Sim", "sim", ""), b("Cancelar", "nao", "leve")));
    } else if (p.opcoes.length) {
      const nomes = p.opcoes.some(o => o.tipo === "importa");
      const bs = p.opcoes.map((o, n) => {
        const b = cria("button", o.tipo === "descarta" || nomes && o.tipo !== "importa" ? "leve" : "", (o.tipo === "importa" ? "É " : "") + o.nome);
        b.type = "button"; b.dataset.chave = p.id + n; b.dataset.id = p.id; b.dataset.opcao = n; b.dataset.nome = o.nome; if (o.pergunta) b.dataset.pergunta = "1"; return b;
      });
      if (p.opcoes[0].detalhe) li.append(cria("div", "calmo", p.opcoes[0].detalhe + "."));
      li.append(cria("div", "opcoes", "", ...bs));
    } else {
      const a = cria("a", "", "Ver no " + p.programa); a.href = endereco(PROGRAMAS.find(x => x[0] === p.programa)[1]); a.target = "_blank"; a.rel = "noreferrer";
      li.append(cria("div", "", "", a));
    }
    return li;
  }));
}

function pintaLegendas(l, espera) {
  const s = $("#legendas"), v = s.querySelector(".vazio"), b = $("#procurar"), recente = espera > 480;
  const tem = l && !l.erro && l.total > 0;
  b.hidden = !tem || !l.sites; b.disabled = espera > 0 || Date.now() - procurei < 3000;
  texto(b, recente ? "Procurando…" : espera > 0 ? `De novo em ${Math.ceil(espera / 60)} min` : "Procurar agora");
  texto(v, !l ? "Olhando…" : l.erro ? "O Bazarr não está respondendo." : !l.total ? "Nenhuma. Tudo com legenda." : !l.sites ? "Nenhum site de legendas está ligado no Bazarr."
    : recente ? "Procurando nos sites. O que chegar sai desta lista." : "Os sites ainda não têm. O Bazarr continua procurando sozinho.");
  const botao = (x, sim) => { const b = cria("button", "quieto", sim ? "Dispensar" : "Voltar"); b.type = "button"; b.dataset.chave = x.id; b.dataset.sim = +sim; b.setAttribute("aria-label", b.textContent + ": " + x.nome); return b; };
  troca(s.querySelector("ul"), tem ? l.lista.map(x => {
    const meio = cria("div", "", "", cria("b", "", x.nome));
    if (x.motivo) meio.append(cria("div", "calmo", x.motivo));
    if (x.de) {
      const i = cria("i"); i.dataset.parte = x.com / x.de;
      meio.append(cria("div", "calmo", `${x.com} de ${x.de} com legenda`), cria("div", "trilho", "", i));
    }
    return cria("li", "linha falta", "", meio, ...x.fixo ? [] : [botao(x, true)]);
  }) : []);
  for (const i of s.querySelectorAll("ul i")) i.style.transform = `scaleX(${i.dataset.parte})`;
  const p = $("#prontas"), feitas = l?.prontas || [];
  p.hidden = !feitas.length; texto(p.querySelector("summary"), `Prontas nas últimas 24 horas (${feitas.length + (l?.prontas_mais || 0)})`);
  troca(p.querySelector("ul"), feitas.map(x => cria("li", "linha", "", cria("b", "", x.nome), cria("div", "calmo", x.texto))));
  const q = $("#quietos"), fora = l?.dispensados || [];
  q.hidden = !fora.length; texto(q.querySelector("summary"), `Dispensados (${fora.length})`);
  troca(q.querySelector("ul"), fora.map(x => cria("li", "linha falta", "", cria("b", "", x.nome), botao(x, false))));
}
function pintaDisco(livre, total) {  // a barra e do que esta livre; servidor antigo nao diz o total e fica so o texto
  const s = $("#disco"), t = s.querySelector(".trilho"); s.hidden = livre == null; if (s.hidden) return;
  const pct = total > 0 ? Math.min(100, Math.max(0, livre / total * 100)) : null, pouco = livre < 20e9;
  texto(s.querySelector("b"), tamanho(livre) + " livres"); texto(s.querySelector("span"), pct === null ? "" : "de " + tamanho(total));
  s.classList.toggle("pouco", pouco); s.querySelector("p").hidden = !pouco; t.hidden = pct === null;
  if (pct !== null) { t.firstChild.style.transform = `scaleX(${pct / 100})`; t.setAttribute("aria-valuenow", Math.round(pct)); }
}
function pintaBiblioteca(b) {  // so alguns servidores contam isto
  const s = $("#biblioteca"), [falta, cheia] = s.querySelectorAll("ul"), d = s.querySelector("details"); s.hidden = !b?.length; if (s.hidden) return;
  const soma = k => b.reduce((n, x) => n + x[k], 0), linha = x => {
    const i = cria("i"); i.dataset.parte = x.com / x.total;
    return cria("li", "linha", "", cria("div", "par", "", cria("b", "", x.nome), cria("span", "calmo", `${x.com} de ${x.total}`)), cria("div", "trilho", "", i));
  };
  const inteiros = b.filter(x => x.com === x.total);
  texto(s.querySelector(".topo span"), `${soma("com")} de ${soma("total")} com legenda`);
  troca(falta, b.filter(x => x.com < x.total).sort((x, y) => x.com / x.total - y.com / y.total).slice(0, 30).map(linha)); troca(cheia, inteiros.slice(0, 60).map(linha));
  for (const i of s.querySelectorAll("ul i")) i.style.transform = `scaleX(${i.dataset.parte})`;
  d.hidden = !inteiros.length; texto(d.querySelector("summary"), inteiros.length === 1 ? "1 título completo" : inteiros.length + " títulos completos");
}
function parteFeita(e) {  // acende as pecas do alto dos temas
  const b = e.biblioteca?.length ? e.biblioteca : (e.legendas?.lista || []).map(x => ({com: x.com || 0, total: x.de || 1}));
  const total = b.reduce((n, x) => n + x.total, 0); return total ? b.reduce((n, x) => n + x.com, 0) / total : 1;
}
function pintaPlaca(p) {
  const pode = p?.pode; $("#ajuda-liga code").hidden = !pode || p.windows;
  texto($("#ia-como"), !p ? "" : !pode ? `Neste computador ela não está disponível. ${p.motivo} É preciso uma placa igual ou melhor que a RTX 2060 de 6 GB.`
    : `Sua placa de vídeo (${p.placa}) dá conta. ` + (p.windows ? "Para ligar, abra de novo o Instalar no Windows e escolha a opção 5." : "Para ligar:"));
}
function pintaAjudante(a, l) {
  const d = $("#ajudante"); d.hidden = !a; if (!a) return;
  const n = a.agora, i = a.ia, baixa = i?.fase === "baixando", pct = n ? n.pct : baixa ? i.pct : null;
  const diz = n ? `${n.fase === "ouvindo" ? "Ouvindo" : "Traduzindo"} ${n.nome}: ${n.pct}%` : baixa ? `Baixando a IA, parte ${i.parte} de ${i.de}: ${i.pct}%` : i?.fase === "parou" ? "O download da IA parou. Tento de novo sozinho."
    : a.conferindo ? `Conferindo com o som: ${bonito(a.conferindo)}` : i?.fila ? `IA ligada. ${i.fila} na fila.` : i ? "IA ligada. Nada na fila." : "";
  texto($("#ajuda-diz"), diz); $("#ajuda-diz").hidden = !diz;
  const t = d.querySelector(".trilho"); t.hidden = pct === null; if (pct !== null) t.firstChild.style.transform = `scaleX(${pct / 100})`;
  $("#ajuda-liga").hidden = !!i || !(l?.total > 0) || a.sem_ia;
  texto($("#ajuda-conta"), [a.certas && `${a.certas} no tempo do som`, a.corrigidas && `${a.corrigidas} delas corrigida${a.corrigidas > 1 ? "s" : ""}`, a.feitas && `${a.feitas} feita${a.feitas > 1 ? "s" : ""} pela IA`].filter(Boolean).join(" · "));
}
function pintaVersao(v) {
  const n = v?.nova; $("#nova").hidden = !n; texto($("#versao"), v ? "Versão " + v.atual : "");
  if (n) { texto($("#nova h2"), `Versão ${n.versao} disponível`); troca($("#nova ul"), n.novidades.map(x => cria("li", "", x))); }
}

const CONTA = {conferindo: "Entrando no OpenSubtitles…", ligada: "Conta do OpenSubtitles ligada.", limite: "Conta ligada. O limite de downloads de hoje acabou; volta sozinho.",
  fora: "Conta guardada, mas o OpenSubtitles não responde agora. Volta sozinho."};
let abri = null;  // o que a pessoa escolheu; sem escolha, fica aberto enquanto falta a conta
const depois = v => { try { return v === undefined ? localStorage.getItem("sem-conta") : localStorage.setItem("sem-conta", v); } catch { return null; } };
function pintaConta(l) {
  const c = $("#conta"); c.hidden = !l || !!l.erro || !("conta" in l); if (c.hidden) return;
  const e = l.conta, falta = !e || e === "recusada", aberta = e !== "conferindo" && (abri ?? (e === "recusada" || !e && depois() !== "1"));
  const perto = falta ? $("#parados") : $("#legendas"); if (c.nextElementSibling !== perto) perto.before(c);  // sem conta, no alto; com conta, junto das legendas
  c.classList.toggle("pronta", !aberta && e !== "recusada"); $("#acesso").hidden = !aberta;
  const s = $("#estado-conta"); s.hidden = e === "recusada";
  texto(s, CONTA[e] || "Sem conta, os filmes recebem quase só legendas em inglês. Entre com uma conta grátis do OpenSubtitles para buscar também em português.");
  const r = $("#recusada"), t = e === "recusada" ? "O OpenSubtitles recusou o usuário ou a senha. Confira e tente de novo." : ""; if (r.textContent !== t) avisa(r, t);
  const b = $("#abre-conta"); b.hidden = e === "conferindo"; b.setAttribute("aria-expanded", aberta);
  texto(b, aberta ? (e ? "Fechar" : "Agora não") : falta ? "Entrar ou criar conta" : "Trocar a conta");
  $("#desligar").hidden = !e; for (const x of $("#acesso").querySelectorAll("button")) x.disabled = mandando;
}

let maquina = "";  // onde os programas estao, quando nao e a mesma maquina desta pagina
const endereco = p => `http://${maquina || location.hostname}:${p}`;
function icone(n) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONES[n]); s.append(p); return s;
}
$("#programas").append(...PROGRAMAS.map(([n, porta, para]) => {
  const a = cria("a", "", "", cria("i"), icone(n), cria("span", "", "", cria("b", "", n), cria("small", "", para)));
  a.dataset.porta = porta; a.dataset.nome = n; return a;
}));
function liga() { for (const a of document.querySelectorAll("[data-porta]")) { a.href = endereco(a.dataset.porta); a.target = "_blank"; a.rel = "noreferrer"; } }
liga();

function pinta(e) {
  const m = typeof e.maquina === "string" && /^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$/i.test(e.maquina) ? e.maquina : ""; if (m !== maquina) { maquina = m; liga(); }
  alvo = parteFeita(e); pintaBiblioteca(e.biblioteca); $("#sair").hidden = e.login === false;
  pintaParados(e.parados); pintaDownloads(e.downloads); pintaLegendas(e.legendas, e.espera_procura); pintaConta(ultimas = e.legendas); pintaVersao(e.versao); pintaPlaca(e.placa); pintaAjudante(e.ajudante, e.legendas);
  $("#fontes").hidden = e.fontes !== 0;
  const caidos = [];
  for (const a of $("#programas").children) {
    const v = e.programas[a.dataset.nome]; a.className = v === undefined ? "" : v ? "ligado" : "desligado";
    if (v === false) caidos.push(a.dataset.nome);
    texto(a.querySelector("small"), v === false ? "não está respondendo" : PROGRAMAS.find(x => x[0] === a.dataset.nome)[2]);
  }
  pintaDisco(e.disco, e.disco_total);
  const baixando = e.downloads?.lista?.filter(x => x.situacao === "baixando").length || 0;
  texto($("#titulo"), e.parados.some(p => p.situacao === "parado") ? "Precisa de você" : caidos.length ? caidos[0] + " parou" : baixando ? (baixando === 1 ? "1 a caminho" : baixando + " a caminho") : "Boa sessão");
}

async function acompanha() {
  clearTimeout(relogio);
  if (document.hidden) return;
  try {
    const [cod, e] = await chama("situacao");
    if (cod === 401) { window.App?.voltou(); return mostra(false); }
    if (cod !== 200) throw 0;
    falhas = 0; window.App?.voltou(); if (!dentro) mostra(true); avisa($("#aviso")); pinta(e); pintaAcervo();
  } catch {
    if (ponte) { if (++falhas === 2) window.App.caiu(); }
    else if (++falhas === 3) { if (!dentro) mostra(true); texto($("#titulo"), "Sem sinal"); avisa($("#aviso"), "O servidor não está respondendo. Veja se ele está ligado."); }
  }
  relogio = setTimeout(acompanha, 2500);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && $("#entrar").hidden) acompanha(); });

async function faz(caminho, corpo) {
  try {
    const [cod, r] = await chama(caminho, corpo);
    if (cod === 401) return mostra(false);
    if (r.erro) era.delete($("#parados ul"));  // devolve os botões
    await acompanha(); if (r.erro) avisa($("#aviso"), r.erro);
  } catch { era.delete($("#parados ul")); avisa($("#aviso"), "O servidor não está respondendo. Tente de novo."); }
}
$("#entrar").addEventListener("submit", async ev => {
  ev.preventDefault();
  const onde = $("#entrar .erro"), b = $("#entrar button"); avisa(onde); b.disabled = true;
  try {
    const [cod, r] = await chama("entrar", {usuario: $("#usuario").value.trim(), senha: $("#senha").value});
    if (cod === 200) { await entraAcervo($("#usuario").value.trim(), $("#senha").value).catch(() => {}); $("#senha").value = ""; await acompanha(); } else { avisa(onde, r.erro); $("#senha").select(); }
  } catch { avisa(onde, "O servidor não está respondendo. Veja se ele está ligado."); }
  b.disabled = false;
});
$("#parados").addEventListener("click", ev => {
  const b = ev.target.closest("button"); if (!b) return;
  if (b.dataset.pergunta || b.dataset.nao) {
    certeza = b.dataset.nao ? null : {id: b.dataset.id, opcao: +b.dataset.opcao, nome: b.dataset.nome};
    pintaParados(parados); $("#parados button[data-nao]")?.focus(); return;
  }
  const pedido = b.dataset.sim ? certeza : {id: b.dataset.id, opcao: +b.dataset.opcao, nome: b.dataset.nome};
  certeza = null; for (const x of b.parentNode.children) x.disabled = true;
  faz("importar", pedido);
});
$("#legendas").addEventListener("click", async ev => {
  const b = ev.target.closest("button.quieto"); if (!b) return;
  b.disabled = true; await faz("dispensar", {id: b.dataset.chave, sim: b.dataset.sim === "1"}); b.disabled = false;
});
$("#procurar").addEventListener("click", () => { procurei = Date.now(); $("#procurar").disabled = true; faz("procurar", {agora: true}); });
async function mandaConta(corpo) {
  const onde = $("#conta form .erro"); avisa(onde); mandando = true; for (const b of $("#acesso").querySelectorAll("button")) b.disabled = true;
  try {
    const [cod, r] = await chama("conta", corpo);
    if (cod === 401) mostra(false);
    else if (cod === 200) { $("#site-usuario").value = $("#site-senha").value = ""; abri = null; }
    else avisa(onde, r.erro);
  } catch { avisa(onde, "O servidor não está respondendo. Tente de novo."); }
  mandando = false; if (dentro) await acompanha();
}
$("#conta form").addEventListener("submit", ev => { ev.preventDefault(); mandaConta({usuario: $("#site-usuario").value.trim(), senha: $("#site-senha").value}); });
$("#desligar").addEventListener("click", () => mandaConta({desligar: true}));
$("#abre-conta").addEventListener("click", ev => {
  abri = $("#acesso").hidden; depois(abri ? "0" : "1"); pintaConta(ultimas); if (abri) $("#site-usuario").focus(); else ev.target.focus();
});
$("#sair").addEventListener("click", async () => { try { await chama("sair", {agora: true}); } catch {} clearTimeout(relogio); saiAcervo(); mostra(false); });
if (!ponte) acompanha();  // no app, quem comeca e o ajustes.js, depois de achar o servidor
