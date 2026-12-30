"""Pagina inicial: mostra downloads, o que parou e as legendas que faltam. Entra quem administra o Jellyfin, com a mesma senha.
As chaves dos programas ficam aqui dentro; a tela so recebe nomes, motivos e numeros."""
import hashlib, http.cookies, json, os, re, secrets, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import configura as c, parados, prepara

PORTA = int(os.environ.get("DS_PORTA_INICIO", "7777"))
API = 1                     # muda quando /situacao ou os pedidos deixam de servir para um app mais antigo
PAGINA = os.environ.get("DS_PAGINA", "/pagina/inicio.html")
RITMO = float(os.environ.get("DS_RITMO", "1"))  # so os testes mudam
VALE = 30 * 86400           # segundos sem uso ate pedir a senha de novo
ERROS, CASTIGO = 5, 60      # senhas erradas seguidas; segundos de espera
DESCANSO = 60               # sem ninguem olhando, para de perguntar aos programas
REPETE = 600                # intervalo minimo entre duas procuras de legenda
trava, entrada = threading.Lock(), threading.Lock()
olhando = threading.Event()
estado = {"downloads": None, "legendas": None, "disco": None, "disco_total": None, "fontes": None, "programas": {}, "versao": None}
NOVIDADES = os.path.join(os.path.dirname(PAGINA), "novidades.json")
GUARDA = os.path.join(prepara.CONFIG, "inicio", "dispensados.json")
FONTES = os.path.join(prepara.CONFIG, "inicio", "fontes.json")
PLACA = os.path.join(prepara.CONFIG, "inicio", "placa.json")     # o instalador diz se a IA serve para este computador
TELA = os.path.join(prepara.CONFIG, "legendas", "tela.json")
SESSOES = os.path.join(prepara.CONFIG, "inicio", "sessoes.json")
sessoes, erradas = {}, {}   # resumo do cookie -> ultimo uso; endereco -> (quantas, quando)
ultimo_olhar = 0.0
procurou = 0.0
conferindo = False           # a conta de legendas esta sendo provada agora
SITE = "opensubtitlescom"


# ---- o que os programas contam ----

ORDEM = ["baixando", "movendo", "conferindo", "preparando", "parado", "erro", "fila", "pausado", "baixado"]


def situacao(t):
    s = str(t.get("state") or "")
    if s in ("error", "missingFiles"):
        return "erro"
    if s.startswith("checking"):
        return "conferindo"
    if s == "moving":
        return "movendo"
    if s.endswith("UP") or s == "uploading" or (t.get("progress") or 0) >= 1:
        return "baixado"
    return {"metaDL": "preparando", "forcedMetaDL": "preparando", "allocating": "preparando", "queuedDL": "fila",
            "pausedDL": "pausado", "stoppedDL": "pausado", "stalledDL": "parado"}.get(s, "baixando")


def olha_downloads():
    d = c.certo(c.pede(c.BASES["qbittorrent"] + "/api/v2/torrents/info", cab={"Authorization": "Bearer " + (prepara.le_chave("qbittorrent") or "")}, tempo=8))
    r = []
    for t in d:
        falta = int(t.get("eta") or 0)
        r.append({"nome": str(t.get("name") or "?")[:200], "situacao": situacao(t), "tamanho": max(0, int(t.get("size") or 0)),
                  "pct": int(min(1, max(0, float(t.get("progress") or 0))) * 1000) / 10, "velocidade": int(t.get("dlspeed") or 0),
                  "falta": falta if 0 < falta < 8640000 else None})
    r.sort(key=lambda x: (ORDEM.index(x["situacao"]), -x["pct"], x["nome"]))
    estado["downloads"] = {"total": len(r), "velocidade": sum(x["velocidade"] for x in r), "lista": r[:30]}
    return 2 if any(x["situacao"] in ORDEM[:5] for x in r) else 5


def olha_parados(prog):
    parados.olha(prog)
    return 15


def ajudante():
    """O que conta quem confere e traduz as legendas (legendas.py)."""
    try:
        with open(TELA, encoding="utf-8") as f:
            return dict(json.load(f))
    except (OSError, ValueError, TypeError):
        return {}


def falta_legenda():
    """Filmes e series sem legenda no idioma da pessoa. A inglesa e so reserva: sozinha, nao conta como falta. A feita pela IA conta como pronta."""
    a = ajudante()
    da_ia = {"radarrId": a.get("filmes") or [], "sonarrEpisodeId": a.get("episodios") or []}
    sem = lambda x: [str(l.get("name") or "") for l in x.get("missing_subtitles") or [] if l.get("code2") != "en"]
    filmes = [x for x in c.baz("movies/wanted?length=500")["data"] if sem(x) and x["radarrId"] not in da_ia["radarrId"]]
    series = {}
    for x in c.baz("episodes/wanted?length=500")["data"]:
        if sem(x) and x.get("sonarrEpisodeId") not in da_ia["sonarrEpisodeId"]:
            series.setdefault(x["sonarrSeriesId"], {"nome": x["seriesTitle"], "n": 0})["n"] += 1
    return filmes, series


def dispensados():
    try:
        with open(GUARDA, encoding="utf-8") as f:
            return dict(json.load(f))
    except (OSError, ValueError, TypeError):
        return {}


def pendentes():
    """(filmes, series, dispensados): os dispensados que ainda estao sem legenda nao contam como falta."""
    filmes, series = falta_legenda()
    fora, quietos = dispensados(), []
    for i, nome in [(f"filme-{x['radarrId']}", x["title"]) for x in filmes] + [(f"serie-{k}", s["nome"]) for k, s in series.items()]:
        if fora.get(i) == nome:
            quietos.append({"id": i, "nome": nome})
    ids = {x["id"] for x in quietos}
    return [x for x in filmes if f"filme-{x['radarrId']}" not in ids], {k: s for k, s in series.items() if f"serie-{k}" not in ids}, quietos


def olha_legendas():
    filmes, series, quietos = pendentes()
    arquivos = {x["sonarrSeriesId"]: x.get("episodeFileCount") or 0 for x in c.baz("series?start=0&length=-1")["data"]} if series else {}
    lista = [{"id": f"filme-{x['radarrId']}", "nome": x["title"]} for x in filmes]
    for k, s in series.items():
        total = max(arquivos.get(k, 0), s["n"])
        lista.append({"id": f"serie-{k}", "nome": s["nome"], "com": total - s["n"], "de": total})
    estado["legendas"] = {"total": len(filmes) + sum(s["n"] for s in series.values()), "lista": lista[:30], "dispensados": quietos[:100],
                          "sites": bool(c.baz("system/settings")["general"].get("enabled_providers")), "conta": conta()}
    return 2 if conferindo else 10 if time.time() - procurou < 120 else 30


def dispensa(i, sim):
    """Tira da lista, ou devolve, um filme ou serie que esta na tela agora."""
    with trava:
        l = estado["legendas"] or {}
        nome = next((x["nome"] for x in l.get("lista" if sim else "dispensados") or [] if x["id"] == i), None)
        if nome is None:
            return False
        fora = dispensados()
        fora.pop(i, None)
        if sim:
            fora[i] = nome
        os.makedirs(os.path.dirname(GUARDA), exist_ok=True)
        with open(GUARDA + ".novo", "w", encoding="utf-8") as f:
            json.dump(fora, f, ensure_ascii=False)
        os.replace(GUARDA + ".novo", GUARDA)
    try:
        olha_legendas()
    except (c.Falha, KeyError, TypeError, AttributeError):
        pass  # ja esta guardado; a tela muda na proxima olhada
    return True


NUMERO = re.compile(r"\d{1,4}(\.\d{1,4}){1,3}")


def fonte(projeto):
    """Pasta publica onde fica o novidades.json do ramo principal, a partir do endereco do projeto."""
    m = re.fullmatch(r"https://(codeberg\.org|github\.com)/([\w.-]+/[\w.-]+)", projeto, re.A)
    return m and (f"https://codeberg.org/{m[2]}/raw/branch/principal/pagina" if m[1] == "codeberg.org" else f"https://raw.githubusercontent.com/{m[2]}/principal/pagina")


def olha_novidades():
    """Uma vez por dia, com alguem olhando, le o arquivo publico da versao mais nova. Nao manda nada sobre a pessoa nem sobre a maquina."""
    with open(NOVIDADES, encoding="utf-8") as f:
        d = json.load(f)
    atual, projeto = d["versao"], d.get("projeto") or ""
    estado["versao"] = dict(estado["versao"] or {"nova": None}, atual=atual)
    onde = os.environ.get("DS_FONTE") or fonte(projeto)
    if not onde:
        return 86400
    try:
        n = c.certo(c.pede(onde + "/novidades.json", tempo=20))
        ordem = lambda v: [int(x) for x in v.split(".")]
        v = n["versao"]
        nova = {"versao": v, "novidades": [str(x)[:200] for x in n["novidades"][:8]]} if NUMERO.fullmatch(v) and ordem(v) > ordem(atual) else None
    except (c.Falha, KeyError, TypeError, ValueError, AttributeError):
        return 3600  # sem internet, por exemplo: fica o que ja se sabia
    estado["versao"] = {"atual": atual, "nova": nova}
    return 86400


def total_do_disco(caminho):
    """Tamanho do disco onde a pasta fica: o ponto de montagem mais proximo dela. Sem resposta, a pagina mostra so o livre."""
    try:
        d = [x for x in c.arr("radarr", "/diskspace") if x.get("totalSpace") and (caminho + "/").startswith(x["path"].rstrip("/") + "/")]
    except (c.Falha, KeyError, TypeError, AttributeError):
        return None
    return max(d, key=lambda x: len(x["path"]))["totalSpace"] if d else None


def olha_maquina():
    vivos = {}
    for n, caminho in c.SAUDE.items():
        if n != "inicio":
            try:
                vivos[c.NOME[n]] = c.pede(c.BASES[n] + caminho, tempo=5)[0] == 200
            except c.Falha:
                vivos[c.NOME[n]] = False
    estado["programas"] = vivos
    pasta = next((p for p in c.arr("radarr", "/rootfolder") if p.get("freeSpace") is not None), None)
    estado["disco"], estado["disco_total"] = pasta and pasta["freeSpace"], pasta and total_do_disco(pasta["path"])
    estado["fontes"] = len(c.arr("radarr", "/indexer")) + len(c.arr("sonarr", "/indexer"))
    return 30


def procura_legendas():
    """Pede ao Bazarr uma procura na hora. Ele responde logo e trabalha na propria fila."""
    global procurou
    with trava:
        if time.time() - procurou < REPETE:
            return False
        antes, procurou = procurou, time.time()
    try:
        filmes, series, _ = pendentes()
        for tipo, chave, ids in (("movies", "radarrid", [x["radarrId"] for x in filmes]), ("series", "seriesid", list(series))):
            for i in ids[:50]:
                c.certo(c.pede(f"{c.BASES['bazarr']}/api/{tipo}?" + urllib.parse.urlencode({chave: i, "action": "search-missing"}), "PATCH",
                               cab={"X-API-KEY": prepara.le_chave("bazarr") or ""}))
    except (c.Falha, KeyError, TypeError):
        procurou = antes
        raise c.Falha("o Bazarr não respondeu")
    return True


# ---- conta opcional de um site de legendas: quem guarda e usa e o Bazarr ----

def conta():
    """None: sem conta. Senao, o que o Bazarr conta do site."""
    if conferindo:
        return "conferindo"
    s = next((x["status"] for x in c.baz("providers")["data"] if x["name"] == SITE), None)
    return s and {"Good": "ligada", "AuthenticationError": "recusada", "ConfigurationError": "recusada", "DownloadLimitExceeded": "limite"}.get(s, "fora")


def muda_conta(u, s):
    """Guarda a conta no Bazarr (vazia: esquece). As outras escolhas de sites ficam como estao."""
    sites = [x for x in c.baz("system/settings")["general"].get("enabled_providers") or [] if x != SITE] + ([SITE] if u else [])
    c.baz("system/settings", [("settings-general-enabled_providers", x) for x in sites or [""]] + [(f"settings-{SITE}-username", u), (f"settings-{SITE}-password", s)])
    g = c.baz("system/settings")[SITE]
    return (g.get("username") or "", g.get("password") or "") == (u, s)


def confere_conta():
    """O Bazarr so entra no site quando procura: pede a procura de um video, e depois a de tudo que falta."""
    global conferindo, procurou
    try:
        for tipo, chave, campo in (("movies", "radarrid", "radarrId"), ("episodes", "episodeid", "sonarrEpisodeId")):
            if videos := c.baz(f"{tipo}/wanted?length=1")["data"]:
                c.baz(f"providers/{tipo}?{chave}={videos[0][campo]}")
                break
        conferindo = False
        if videos and conta() == "ligada":
            procurou = 0.0
            procura_legendas()
    except (c.Falha, KeyError, TypeError, IndexError):
        pass  # a conta ja esta guardada; a tela mostra o que o Bazarr disser dela
    finally:
        conferindo = False
        if isinstance(estado["legendas"], dict) and "conta" in estado["legendas"]:
            try:
                estado["legendas"] = dict(estado["legendas"], conta=conta())
            except (c.Falha, KeyError, TypeError):
                pass


def pede_conta(u, s):
    """Devolve (codigo, resposta)."""
    global conferindo
    with trava:
        if conferindo:
            return 409, {"erro": "Ainda estou conferindo a conta anterior. Espere um pouco."}
        conferindo = True
    segue = False
    try:
        if not muda_conta(u, s):
            muda_conta("", "")
            return 400, {"erro": "O Bazarr não consegue guardar esta senha. Troque-a no site por uma com letras e números."}
        segue = bool(u)
    except (c.Falha, KeyError, TypeError):
        return 503, {"erro": "O Bazarr não respondeu. Tente de novo daqui a pouco."}
    finally:
        conferindo = segue
        if isinstance(estado["legendas"], dict):
            estado["legendas"] = dict(estado["legendas"], conta="conferindo" if segue else None)
    if segue:
        threading.Thread(target=confere_conta, daemon=True).start()
    return 200, {}


def cuida_das_fontes():
    """Toda fonte nova do Prowlarr ganha uma vez a etiqueta do FlareSolverr. Ele so entra em acao se o site pedir, e quem tirar a etiqueta fica sem ela."""
    try:
        with open(FONTES, encoding="utf-8") as f:
            vistas = set(json.load(f))
    except (OSError, ValueError, TypeError):
        vistas = set()
    recentes = {}                                            # fonte -> quantas olhadas ainda merece
    while True:
        try:
            e = c.flare_cria(); agora = c.arr("prowlarr", "/indexer")
            novas = [x["id"] for x in agora if x["id"] not in vistas]
            if faltam := [x["id"] for x in agora if x["id"] in novas and e not in x["tags"]]:
                c.arr("prowlarr", "/indexer/bulk", "PUT", {"ids": faltam, "tags": [e], "applyTags": "add"})
                recentes |= dict.fromkeys(faltam, 6)
            if vistas != {x["id"] for x in agora}:
                vistas = {x["id"] for x in agora}
                prepara.grava_novo(FONTES, json.dumps(sorted(vistas)))
            # ao salvar, antes da etiqueta, o Prowlarr tenta ligar a fonte ao Radarr e ao Sonarr, falha, pode po-la de castigo e nao repete.
            # Aqui um teste que passa a libera, e a ligacao e refeita logo depois e de novo no fim
            refaz = any(n in (6, 1) for n in recentes.values())
            presas = {x["indexerId"] for x in c.arr("prowlarr", "/indexerstatus")} & set(recentes) if recentes else set()
            recentes = {i: n - 1 for i, n in recentes.items() if n > 1}
            for x in [x for x in c.arr("prowlarr", "/indexer") if x["id"] in presas] if presas else []:
                try:
                    c.arr("prowlarr", "/indexer/test", "POST", x); refaz = True
                except c.Falha:
                    pass                                     # o site pode estar mesmo fora do ar
            if refaz:
                c.arr("prowlarr", "/command", "POST", {"name": "ApplicationIndexerSync", "forceSync": True})
        except (c.Falha, KeyError, TypeError, ValueError, AttributeError, OSError):
            pass                                             # o Prowlarr ainda esta ligando
        time.sleep(5 * RITMO)


def vigia(nome, olha):
    falhas = 0
    while True:
        olhando.wait()
        if time.time() - ultimo_olhar > DESCANSO:
            olhando.clear()
            continue
        try:
            espera, falhas = olha(), 0
        except (c.Falha, KeyError, TypeError, ValueError, AttributeError, OSError):
            falhas += 1
            espera = 5
            if falhas == 3 and nome in estado:  # reiniciar leva alguns segundos; so depois disso a tela avisa
                estado[nome] = {"erro": True}
        time.sleep(espera * RITMO)


# ---- quem pode ver ----

resume = lambda cookie: hashlib.sha256(cookie.encode()).hexdigest()


def guarda_sessoes():
    """So os resumos: quem ler o arquivo nao consegue entrar com eles. Se o disco falhar, vale ate o proximo reinicio. Chame com a trava."""
    try:
        prepara.grava_novo(SESSOES, json.dumps(sessoes))
    except OSError:
        pass


def le_sessoes():
    try:
        with open(SESSOES, encoding="utf-8") as f:
            return {k: float(v) for k, v in json.load(f).items() if re.fullmatch(r"[0-9a-f]{64}", k) and 0 <= time.time() - v < VALE}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def entra(u, s, de):
    """Devolve (codigo, resposta, cookie)."""
    with entrada:  # uma tentativa por vez
        n, quando = erradas.get(de, (0, 0))
        if n >= ERROS and time.time() - quando < CASTIGO:
            return 429, {"erro": "Muitas senhas erradas. Espere um minuto."}, None
        try:
            d = c.entra_jellyfin(u, s, "inicio")
            if d:
                c.jelly("/Sessions/Logout", "POST", token=d["AccessToken"], aparelho="inicio")
        except c.Falha:
            return 503, {"erro": "O Jellyfin não respondeu. Espere um pouco e tente de novo."}, None
        if not d:
            if len(erradas) > 1000:
                erradas.clear()
            erradas[de] = (n + 1, time.time())
            return 403, {"erro": "Usuário ou senha não conferem."}, None
        erradas.pop(de, None)
    if not d["User"]["Policy"]["IsAdministrator"]:
        return 403, {"erro": "Esta página é só para quem administra o servidor. Para assistir, use o Jellyfin."}, None
    cookie = secrets.token_urlsafe(32)
    with trava:
        agora = time.time()
        for k in [k for k, v in sessoes.items() if agora - v > VALE]:
            del sessoes[k]
        sessoes[resume(cookie)] = agora
        guarda_sessoes()
    return 200, {}, cookie


TIPOS = {"css": "text/css", "js": "text/javascript"}
REGRA = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src data:%s; connect-src 'self'%s; "
         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def regra(host):
    """A pagina so fala com este servidor e com o Jellyfin do mesmo endereco."""
    n = re.fullmatch(r"([A-Za-z0-9.-]{1,253}|\[[0-9A-Fa-f:.]{2,45}\])(?::\d{1,5})?", host or "")
    return REGRA % ((f" http://{n[1]}:8096",)*2 if n else ("", ""))


def carrega():
    """Le uma vez a pagina e as partes dela. So o que esta aqui pode ser pedido."""
    pasta = os.path.join(os.path.dirname(PAGINA), "app")
    r = {"/app/" + n: (TIPOS[n.split(".")[-1]], open(os.path.join(pasta, n), "rb").read()) for n in sorted(os.listdir(pasta)) if re.fullmatch(r"[a-z]+\.(css|js)", n)}
    with open(PAGINA, "rb") as f:
        r["/"] = ("text/html", f.read())
    return r


class Inicio(BaseHTTPRequestHandler):
    timeout = 15
    server_version, sys_version = "Dreamstasy", ""

    def log_message(self, *a):
        pass

    def fala(self, cod, corpo, tipo="application/json", cookie=None):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        self.send_response(cod)
        for k, v in {"Content-Type": tipo + "; charset=utf-8", "Content-Length": str(len(b)), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                     "X-Content-Type-Options": "nosniff", "Content-Security-Policy": regra(self.headers.get("Host"))}.items():
            self.send_header(k, v)
        if cookie is not None:
            self.send_header("Set-Cookie", f"dreamstasy={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={VALE if cookie else 0}")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(b)

    def sessao(self):
        try:
            v = http.cookies.SimpleCookie(self.headers.get("Cookie", "")).get("dreamstasy")
        except http.cookies.CookieError:
            return None
        k = v and resume(v.value)
        with trava:
            if k not in sessoes or time.time() - sessoes[k] > VALE:
                return None
            velha, sessoes[k] = sessoes[k], time.time()
            if sessoes[k] - velha > 3600:            # depois de um tempo sem uso, renova tambem no disco
                guarda_sessoes()
        return k

    def do_GET(self):
        global ultimo_olhar
        if self.path in PARTES:
            tipo, corpo = PARTES[self.path]
            return self.fala(200, corpo, tipo)
        if self.path == "/saude":                   # e por aqui que o app reconhece o servidor
            return self.fala(200, {"dreamstasy": True, "api": API})
        if self.path != "/situacao":
            return self.fala(404, {})
        if not self.sessao():
            return self.fala(401, {"erro": "Entre de novo."})
        ultimo_olhar = time.time()
        olhando.set()
        falta = max(0, int(procurou + REPETE - time.time()))
        a = ajudante()
        a = {k: a.get(k) for k in ("ia", "agora", "conferindo", "certas", "corrigidas")} | {"feitas": len(a.get("filmes") or []) + len(a.get("episodios") or [])} if a else None
        try:
            with open(PLACA, encoding="utf-8") as f:
                p = json.load(f)
        except (OSError, ValueError):
            p = None
        self.fala(200, dict(estado, api=API, ajudante=a, placa=p, parados=parados.resumo(), espera_procura=falta))

    do_HEAD = do_GET

    def do_POST(self):
        # outro site nao consegue mandar este cabecalho
        if self.path not in ("/entrar", "/sair", "/importar", "/procurar", "/conta", "/dispensar") or self.headers.get("X-Dreamstasy") != "1":
            return self.fala(404, {})
        try:
            n = int(self.headers.get("Content-Length", ""))
            if not 0 < n <= 4096 or self.headers.get("Content-Type") != "application/json":
                raise ValueError
            d = json.loads(self.rfile.read(n))
            if not isinstance(d, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.fala(400, {"erro": "O pedido chegou incompleto."})
        if self.path == "/entrar":
            u, s = d.get("usuario"), d.get("senha")
            if not isinstance(u, str) or not isinstance(s, str) or not 0 < len(u) <= 64 or not 0 < len(s) <= 128:
                return self.fala(400, {"erro": "Digite o usuário e a senha."})
            cod, r, cookie = entra(u, s, self.client_address[0])
            return self.fala(cod, r, cookie=cookie)
        k = self.sessao()
        if not k:
            return self.fala(401, {"erro": "Entre de novo."})
        if self.path == "/sair":
            with trava:
                sessoes.pop(k, None)
                guarda_sessoes()
            return self.fala(200, {}, cookie="")
        if self.path == "/importar":
            ok = parados.pede_importar(d.get("id"), d.get("opcao"), d.get("nome"))
            return self.fala(200 if ok else 409, {} if ok else {"erro": "Isto mudou. Veja a lista de novo."})
        if self.path == "/dispensar":
            if not isinstance(d.get("id"), str) or type(d.get("sim")) is not bool:
                return self.fala(400, {"erro": "O pedido chegou incompleto."})
            try:
                ok = dispensa(d["id"], d["sim"])
            except OSError:
                return self.fala(503, {"erro": "Não consegui guardar a escolha. Veja se o disco está cheio."})
            return self.fala(200 if ok else 409, {} if ok else {"erro": "Isto mudou. Veja a lista de novo."})
        if self.path == "/conta":
            u, s = d.get("usuario"), d.get("senha")
            if d.get("desligar") is True:
                return self.fala(*pede_conta("", ""))
            if not isinstance(u, str) or not isinstance(s, str) or not 0 < len(u.strip()) <= 64 or not 0 < len(s) <= 128:
                return self.fala(400, {"erro": "Digite o usuário e a senha do OpenSubtitles."})
            if "@" in u:
                return self.fala(400, {"erro": "Use o nome de usuário do OpenSubtitles, não o e-mail."})
            return self.fala(*pede_conta(u.strip(), s))
        try:
            ok = procura_legendas()
        except c.Falha:
            return self.fala(503, {"erro": "O Bazarr não respondeu. Tente de novo daqui a pouco."})
        self.fala(200 if ok else 409, {} if ok else {"erro": "Já procurei há pouco. Espere alguns minutos."})


if __name__ == "__main__":
    PARTES = carrega()
    sessoes.update(le_sessoes())
    for nome, olha in (("downloads", olha_downloads), ("legendas", olha_legendas), ("maquina", olha_maquina), ("versao", olha_novidades),
                       ("radarr", lambda: olha_parados("radarr")), ("sonarr", lambda: olha_parados("sonarr"))):
        threading.Thread(target=vigia, args=(nome, olha), daemon=True).start()
    for cuida in (cuida_das_fontes, parados.cuida_dos_apagados):
        threading.Thread(target=cuida, daemon=True).start()
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer((os.environ.get("DS_ESCUTA", "0.0.0.0"), PORTA), Inicio).serve_forever()
