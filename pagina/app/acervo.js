"use strict";
/* Filmes e series do Jellyfin nesta tela. A pagina fala direto com ele: a senha vai so para o Jellyfin e aqui fica so a chave que ele devolve. */
const LETRAS = "0123456789abcdef", CHAVE = "jellyfin", PAGINA_DE = 60;
const cofre = {
  le() { try { return JSON.parse((ponte ? ponte.conta() : localStorage.getItem(CHAVE)) || "{}"); } catch { return {}; } },
  poe(d) { try { ponte ? ponte.guardaConta(JSON.stringify(d)) : localStorage.setItem(CHAVE, JSON.stringify(d)); } catch {} },
};
let eu = cofre.le(), jfServidor = null, vistoEm = 0, camada = null, volta_a = null, vez = 0, fim = false, carregando = false;
if (!eu.aparelho) { eu = {aparelho: Array.from(crypto.getRandomValues(new Uint8Array(16)), b => LETRAS[b >> 4] + LETRAS[b & 15]).join("")}; cofre.poe(eu); }

class SemEntrada extends Error {}
const autoriza = () => `MediaBrowser Client="Dreamstasy", Device="${ponte ? "Celular" : "Navegador"}", DeviceId="${eu.aparelho}", Version="1"` + (conhecido() ? `, Token="${eu.token}"` : "");
async function jelly(caminho, q, corpo) {
  const u = new URL(endereco(8096) + caminho); for (const [k, v] of Object.entries(q || {})) u.searchParams.set(k, v);
  const r = await fetch(u, {method: corpo ? "POST" : "GET", headers: {Authorization: autoriza(), ...corpo ? {"Content-Type": "application/json"} : {}}, body: corpo && JSON.stringify(corpo), signal: AbortSignal.timeout(20000)});
  if (r.status === 401 || r.status === 403) throw new SemEntrada();
  if (!r.ok) throw new Error(r.status);
  return r.status === 204 ? null : r.json();
}
const meu = (caminho, q) => jelly(caminho, {userId: eu.id, ...q});
const conhecido = () => !!eu.token && !!jfServidor && eu.servidor === jfServidor;   // a chave so vai para o servidor que a deu
function esquece() { eu = {aparelho: eu.aparelho}; cofre.poe(eu); }

/* ---------- entrar e sair ---------- */
async function entraAcervo(usuario, senha) {
  if (!jfServidor) jfServidor = (await jelly("/System/Info/Public")).Id;
  const antes = eu; eu = {aparelho: eu.aparelho};
  try {
    const r = await jelly("/Users/AuthenticateByName", null, {Username: usuario, Pw: senha});
    eu = {aparelho: eu.aparelho, token: r.AccessToken, id: r.User.Id, nome: r.User.Name, servidor: jfServidor}; cofre.poe(eu);
  } catch (e) { eu = antes; throw e; }
}
$("#acervo form").addEventListener("submit", async ev => {
  ev.preventDefault(); const f = ev.target, onde = $(".erro", f), b = $("button", f); avisa(onde); b.disabled = true;
  try { await entraAcervo($("#jf-usuario").value.trim(), $("#jf-senha").value); $("#jf-senha").value = ""; await pintaAcervo(true); $("#acervo h2").focus(); }
  catch (e) { avisa(onde, e instanceof SemEntrada ? "Usuário ou senha errados." : "O Jellyfin não respondeu. Tente de novo."); if (e instanceof SemEntrada) $("#jf-senha").select(); }
  b.disabled = false;
});
$("#jf-abre").addEventListener("click", ev => { ev.target.hidden = true; $("#acervo form").hidden = false; $("#jf-usuario").focus(); });
async function saiAcervo() {
  if (conhecido()) jelly("/Sessions/Logout", null, {}).catch(() => {});
  esquece(); fechaTudo(); $("#jf-continua ul").replaceChildren(); $("#jf-novos ul").replaceChildren(); feito.clear(); mostraEntrada();
}
$("#jf-sai").addEventListener("click", saiAcervo);
function mostraEntrada() {
  $("#acervo").hidden = false; $("#jf-dentro").hidden = $("#jf-ferramentas").hidden = true; $("#jf-fora").hidden = false; $("#acervo form").hidden = true; $("#jf-abre").hidden = false;
}

/* ---------- cartazes ---------- */
const minutos = t => Math.max(1, Math.round(t / 6e8));
const duracao = t => { const m = minutos(t); return m < 60 ? m + " min" : Math.floor(m / 60) + " h" + (m % 60 ? " " + m % 60 + " min" : ""); };
const ep = i => i.ParentIndexNumber == null || i.IndexNumber == null ? "Especial" : `T${i.ParentIndexNumber} E${i.IndexNumber}`;
const parte = i => i.UserData?.PlaybackPositionTicks > 0 && i.RunTimeTicks ? Math.min(1, i.UserData.PlaybackPositionTicks / i.RunTimeTicks) : 0;
const figura = (id, tipo, marca_, largura) => `${endereco(8096)}/Items/${encodeURIComponent(id)}/Images/${tipo}?tag=${encodeURIComponent(marca_)}&maxWidth=${largura}&quality=88`;
function imagem(src, alt = "") {
  const f = cria("span", "figura"); if (!src) return f;
  const g = cria("img"); g.loading = "lazy"; g.decoding = "async"; g.alt = alt; g.addEventListener("error", () => g.remove()); g.src = src; f.append(g); return f;
}
function capa(i, largura = 300) {
  if (i.Type === "Episode" || i.Type === "Season") return i.SeriesPrimaryImageTag ? figura(i.SeriesId, "Primary", i.SeriesPrimaryImageTag, largura) : "";
  return i.ImageTags?.Primary ? figura(i.Id, "Primary", i.ImageTags.Primary, largura) : "";
}
function trilho(v) { const b = cria("i"), t = cria("span", "trilho", "", b); b.style.transform = `scaleX(${v})`; return t; }
function cartaz(i) {
  const serie = i.Type === "Episode" || i.Type === "Season", nome_ = serie ? i.SeriesName : i.Name, faltam = i.Type === "Series" ? i.UserData?.UnplayedItemCount : 0;
  const sub = i.Type === "Episode" ? `${ep(i)} · ${i.Name}` : i.Type === "Season" ? i.Name : i.ProductionYear ? String(i.ProductionYear) : "";
  const f = imagem(capa(i)); f.append(cria("span", "sem-capa", nome_));
  if (i.UserData?.Played) f.append(cria("span", "selo", "Visto")); else if (faltam) f.append(cria("span", "selo", String(faltam)));
  if (parte(i)) f.append(trilho(parte(i)));
  const b = cria("button", "cartaz", "", f, cria("b", "", nome_), cria("small", "", sub)); b.type = "button"; b.dataset.id = serie ? i.SeriesId : i.Id;
  if (faltam) b.setAttribute("aria-label", `${nome_}, ${faltam} por ver`);
  return cria("li", "", "", b);
}
const feito = new Map();
function enche(alvo, itens) {   // refaz so se algo mudou: a rolagem e o foco ficam onde estavam
  const s = JSON.stringify(itens.map(i => [i.Id, i.Name, capa(i), parte(i), i.UserData?.Played, i.UserData?.UnplayedItemCount])); if (feito.get(alvo) === s) return;
  const foco = alvo.contains(document.activeElement) && document.activeElement.dataset.id;
  feito.set(alvo, s); alvo.replaceChildren(...itens.map(cartaz)); if (foco) [...alvo.querySelectorAll("button")].find(b => b.dataset.id === foco)?.focus({preventScroll: true});
}

/* ---------- na tela inicial ---------- */
const BASE = {enableImageTypes: "Primary,Backdrop,Thumb", imageTypeLimit: 1};
async function pintaAcervo(ja) {
  if (maquina && maquina !== location.hostname) return;   // programas em outra maquina: a regra da pagina nao deixa falar com ela
  if (!ja && Date.now() - vistoEm < 90000) return;
  vistoEm = Date.now();
  try {
    if (!jfServidor) jfServidor = (await jelly("/System/Info/Public")).Id;
    if (!conhecido()) return mostraEntrada();
    const [indo, proximos, novos] = await Promise.all([meu("/UserItems/Resume", {...BASE, limit: 12, mediaTypes: "Video"}), meu("/Shows/NextUp", {...BASE, limit: 12, enableResumable: false}),
      meu("/Items/Latest", {...BASE, limit: 18, includeItemTypes: "Movie,Episode", groupItems: true})]);
    if (!conhecido()) return;
    const vistos = new Set(), seguir = [...indo.Items, ...proximos.Items].filter(i => { const k = i.SeriesId || i.Id; return !vistos.has(k) && vistos.add(k); });
    $("#jf-continua").hidden = !seguir.length; enche($("#jf-continua ul"), seguir); $("#jf-novos").hidden = !novos.length; enche($("#jf-novos ul"), novos);
    $("#jf-vazio").hidden = seguir.length + novos.length > 0; texto($("#jf-quem"), eu.nome);
    $("#acervo").hidden = $("#jf-dentro").hidden = $("#jf-ferramentas").hidden = false; $("#jf-fora").hidden = true; avisa($("#jf-erro"));
  } catch (e) {
    if (e instanceof SemEntrada) { esquece(); mostraEntrada(); }
    else { vistoEm = Date.now() - 75000; if (!$("#jf-dentro").hidden) avisa($("#jf-erro"), "O Jellyfin não está respondendo. Tento de novo sozinho."); }
  }
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && dentro) { pintaAcervo(true); if (camada?.v === "titulo") abreTitulo(camada.id, true); } });   // voltou do player

/* ---------- telas por cima, com o Voltar do aparelho ---------- */
function vai(v) { if (!camada) volta_a = document.activeElement; history.pushState(v, ""); mostraCamada(v); }
function voltaAcervo() { if (!camada) return false; history.back(); return true; }
function fechaTudo() { camada = null; $("#estante").hidden = $("#ficha").hidden = true; prende(); }
function mostraCamada(v) {
  const era_ = camada; camada = v && conhecido() ? v : null;
  if (!camada) { fechaTudo(); if (era_) volta_a?.focus?.({preventScroll: true}); return; }
  if (v.v === "titulo") { $("#ficha").hidden = false; prende(); abreTitulo(v.id); return; }
  $("#ficha").hidden = true; $("#estante").hidden = false; prende();
  if ($("#estante").dataset.tipo !== v.tipo) abreEstante(v.tipo); else if (era_?.v !== "titulo") $("#estante").scrollTop = 0;
  if (era_?.v === "titulo") [...$("#estante ul").querySelectorAll("button")].find(b => b.dataset.id === era_.id)?.focus({preventScroll: true});
}
history.replaceState(null, ""); addEventListener("popstate", ev => mostraCamada(ev.state));
for (const b of document.querySelectorAll(".jf-volta")) b.addEventListener("click", voltaAcervo);
for (const b of document.querySelectorAll("#jf-ferramentas [data-tipo]")) b.addEventListener("click", () => vai({v: "estante", tipo: b.dataset.tipo}));
for (const u of document.querySelectorAll("#acervo ul,#estante ul")) u.addEventListener("click", ev => { const b = ev.target.closest(".cartaz"); if (b) vai({v: "titulo", id: b.dataset.id}); });

/* ---------- todos os filmes, todas as series e a busca ---------- */
const TIPO = {Movie: "Filmes", Series: "Séries", "Movie,Series": "Buscar"}, ORDEM = {nome: ["SortName", "Ascending"], novos: ["DateCreated", "Descending"], ano: ["PremiereDate,SortName", "Descending"]};
function abreEstante(tipo) {
  const e = $("#estante"), busca = tipo === "Movie,Series"; e.dataset.tipo = tipo; texto($("h2", e), TIPO[tipo]); $("#jf-ordem").hidden = busca; $("#jf-busca").value = "";
  $("#jf-busca").placeholder = busca ? "Nome do filme ou da série" : "Procurar em " + TIPO[tipo]; recomeca(); (busca ? $("#jf-busca") : $(".jf-volta", e)).focus({preventScroll: true});
}
function recomeca() { vez++; fim = carregando = false; $("#estante ul").replaceChildren(); feito.delete($("#estante ul")); $("#estante").scrollTop = 0; mais(); }
async function mais() {
  if (fim || carregando) return;
  const e = $("#estante"), lista = $("ul", e), diz = $("#jf-diz"), agora = vez, termo = $("#jf-busca").value.trim(), busca = e.dataset.tipo === "Movie,Series";
  if (busca && !termo) { texto(diz, "Escreva o nome para procurar."); return; }
  carregando = true; texto(diz, "Carregando…"); $("#jf-repete").hidden = true;
  try {
    const [por, sentido] = termo ? ["SortName", "Ascending"] : ORDEM[$("#jf-ordem").value];
    const r = await meu("/Items", {...BASE, recursive: true, includeItemTypes: e.dataset.tipo, sortBy: por, sortOrder: sentido, startIndex: lista.children.length, limit: PAGINA_DE, ...termo ? {searchTerm: termo} : {}});
    if (agora !== vez) return;
    lista.append(...r.Items.map(cartaz)); fim = !r.Items.length || lista.children.length >= r.TotalRecordCount;
    texto(diz, fim ? (lista.children.length ? "" : termo ? `Nada encontrado para “${termo}”.` : "Nada por aqui ainda.") : "");
  } catch (x) {
    if (agora !== vez) return;
    if (x instanceof SemEntrada) return saiAcervo();
    texto(diz, "O Jellyfin não respondeu."); $("#jf-repete").hidden = false; carregando = false; return;
  }
  carregando = false; if (!fim && $("#jf-fim").getBoundingClientRect().top < innerHeight + 600) mais();   // a tela ainda nao encheu
}
new IntersectionObserver(x => { if (x[0].isIntersecting && !$("#estante").hidden && $("#jf-repete").hidden) mais(); }, {root: $("#estante"), rootMargin: "600px"}).observe($("#jf-fim"));
let digitando = 0; $("#jf-busca").addEventListener("input", () => { clearTimeout(digitando); digitando = setTimeout(recomeca, 350); });
$("#jf-ordem").addEventListener("change", recomeca); $("#jf-repete").addEventListener("click", mais);

/* ---------- um titulo ---------- */
const noJellyfin = id => `${endereco(8096)}/web/#/details?id=${encodeURIComponent(id)}&serverId=${encodeURIComponent(jfServidor)}`;
function assiste(rotulo, id, detalhe) { const a = cria("a", "ir", rotulo); if (detalhe) a.append(cria("small", "", detalhe)); a.href = noJellyfin(id); a.target = "_blank"; a.rel = "noreferrer"; return a; }
let ficha = 0, temporada = null;
async function abreTitulo(id, denovo) {
  const f = $("#ficha"), corpo = $("#jf-corpo"), n = ++ficha; if (!denovo) { temporada = null; corpo.replaceChildren(cria("p", "calmo", "Carregando…")); f.scrollTop = 0; $(".jf-volta", f).focus({preventScroll: true}); }
  try {
    const i = await meu("/Items/" + encodeURIComponent(id)), serie = i.Type === "Series";
    const [seguinte, temporadas] = serie ? await Promise.all([meu("/Shows/NextUp", {seriesId: id, limit: 1}), meu(`/Shows/${encodeURIComponent(id)}/Seasons`, {})]) : [];
    if (n !== ficha) return;
    const alto = cria("div", "alto"), fundo = i.BackdropImageTags?.[0]; if (fundo) alto.append(imagem(figura(i.Id, "Backdrop/0", fundo, 1280)));
    const dados = [i.ProductionYear, serie ? temporadas.Items.length && (temporadas.Items.length === 1 ? "1 temporada" : temporadas.Items.length + " temporadas") : i.RunTimeTicks && duracao(i.RunTimeTicks), i.OfficialRating, i.CommunityRating && "★ " + numero(i.CommunityRating, 1), i.UserData?.Played && "Visto"];
    const lado = cria("div", "lado", "", cria("h2", "", i.Name), cria("p", "calmo", dados.filter(Boolean).join(" · ")));
    if (i.Genres?.length) lado.append(cria("p", "calmo", i.Genres.slice(0, 4).join(", ")));
    const acoes = cria("div", "opcoes"), prox = seguinte?.Items[0];
    if (!serie) acoes.append(parte(i) ? assiste("Continuar", i.Id, `parou em ${duracao(i.UserData.PlaybackPositionTicks)}`) : assiste("Assistir", i.Id));
    else if (prox) acoes.append(assiste(parte(prox) ? "Continuar" : "Assistir", prox.Id, `${ep(prox)} · ${prox.Name}`));
    if (ponte) { const a = cria("a", "ir segundo", "App do Jellyfin"); a.href = endereco(8096); acoes.append(a); }
    lado.append(acoes); if (parte(i)) lado.append(trilho(parte(i)));
    const partes = [alto, cria("div", "dupla", "", imagem(capa(i, 400), ""), lado)];
    if (i.Overview) partes.push(cria("p", "sinopse", i.Overview));
    if (serie && temporadas.Items.length) {
      temporada = temporadas.Items.some(t => t.Id === temporada) ? temporada : temporadas.Items.find(t => t.Id === prox?.SeasonId)?.Id || (temporadas.Items.find(t => t.IndexNumber > 0) || temporadas.Items[0]).Id;
      const abas = cria("div", "abas"); abas.setAttribute("role", "group"); abas.setAttribute("aria-label", "Temporadas");
      for (const t of temporadas.Items) { const b = cria("button", "quieto", t.Name); b.type = "button"; b.setAttribute("aria-pressed", t.Id === temporada); b.addEventListener("click", () => { temporada = t.Id; for (const x of abas.children) x.setAttribute("aria-pressed", x === b); episodios(id, n); }); abas.append(b); }
      const l = cria("ul"); l.id = "jf-episodios"; partes.push(abas, l);
    }
    const onde = f.scrollTop; corpo.replaceChildren(...partes); if (denovo) f.scrollTop = onde; if (serie && temporada) await episodios(id, n, denovo && onde);
  } catch (x) {
    if (n !== ficha) return;
    if (x instanceof SemEntrada) return saiAcervo();
    if (denovo) return;
    const b = cria("button", "quieto", "Tentar de novo"); b.type = "button"; b.addEventListener("click", () => abreTitulo(id)); corpo.replaceChildren(cria("p", "", x.message === "404" ? "Este título não está mais no Jellyfin." : "O Jellyfin não respondeu."), b);
  }
}
async function episodios(id, n, rolagem) {
  const l = $("#jf-episodios"), qual = temporada; if (!l) return;
  try {
    const r = await meu(`/Shows/${encodeURIComponent(id)}/Episodes`, {...BASE, seasonId: qual, fields: "Overview"}); if (n !== ficha || qual !== temporada) return;
    l.replaceChildren(...r.Items.map(i => {
      const f = imagem(i.ImageTags?.Primary ? figura(i.Id, "Primary", i.ImageTags.Primary, 400) : ""); if (i.UserData?.Played) f.append(cria("span", "selo", "Visto")); if (parte(i)) f.append(trilho(parte(i)));
      const falta = i.LocationType === "Virtual", t = cria("span", "", "", cria("b", "", (i.IndexNumber != null ? i.IndexNumber + ". " : "") + i.Name), cria("small", "", falta ? "ainda não baixado" : i.RunTimeTicks ? duracao(i.RunTimeTicks) : ""));
      if (i.Overview) t.append(cria("span", "resumo", i.Overview));
      const a = cria(falta ? "div" : "a", "episodio", "", f, t); if (!falta) { a.href = noJellyfin(i.Id); a.target = "_blank"; a.rel = "noreferrer"; }
      return cria("li", "", "", a);
    }));
    if (rolagem) $("#ficha").scrollTop = rolagem;
  } catch (x) { if (n !== ficha || qual !== temporada) return; if (x instanceof SemEntrada) return saiAcervo(); l.replaceChildren(cria("li", "calmo", "Não consegui ver os episódios. Toque na temporada para tentar de novo.")); }
}
