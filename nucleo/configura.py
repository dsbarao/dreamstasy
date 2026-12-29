"""Cria o mesmo login em cada programa, liga um no outro e testa tudo de verdade.
Le o usuario e a senha da entrada, uma linha para cada. Nunca mostra senha nem chave.
Pode rodar de novo com a mesma senha: confere antes de criar."""
import json, os, re, secrets, sys, time, urllib.error, urllib.parse, urllib.request
import prepara

BASES = {"jellyfin": "http://jellyfin:8096", "radarr": "http://radarr:7878",
         "sonarr": "http://sonarr:8989", "prowlarr": "http://prowlarr:9696", "qbittorrent": "http://qbittorrent:8080",
         "bazarr": "http://bazarr:6767", "seerr": "http://seerr:5055", "inicio": "http://inicio:7777"}
for _n in BASES:
    BASES[_n] = os.environ.get(f"DS_URL_{_n.upper()}", BASES[_n])
PORTA = {"jellyfin": 8096, "radarr": 7878, "sonarr": 8989, "prowlarr": 9696, "qbittorrent": 8080}
API = {"radarr": "/api/v3", "sonarr": "/api/v3", "prowlarr": "/api/v1"}
NOME = {"jellyfin": "Jellyfin", "radarr": "Radarr", "sonarr": "Sonarr", "prowlarr": "Prowlarr",
        "qbittorrent": "qBittorrent", "bazarr": "Bazarr", "seerr": "Seerr", "inicio": "Página inicial"}
SAUDE = {"jellyfin": "/System/Info/Public", "radarr": "/ping", "sonarr": "/ping", "prowlarr": "/ping",
         "qbittorrent": "/", "bazarr": "/api/system/ping", "seerr": "/api/v1/status", "inicio": "/saude"}
PASTA = {"radarr": "/dados/biblioteca/filmes", "sonarr": "/dados/biblioteca/series"}
BIBLIOTECAS = (("Filmes", "movies", PASTA["radarr"]), ("S\u00e9ries", "tvshows", PASTA["sonarr"]))
PERFIL = "HD - 720p/1080p"
JELLYFIN, NAO_CONFIGURADO = 2, 4  # tipos de servidor na Seerr
SO_PROVA = False  # na conferencia, as ligacoes sao testadas mas nunca criadas nem alteradas
ESPERA = float(os.environ.get("DS_ESPERA", "3"))
TENTATIVAS = int(os.environ.get("DS_TENTATIVAS", "100"))


class Falha(Exception):
    pass


class Travado(Falha):
    """O programa parou de aceitar tentativas por um tempo."""


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


ABRE = urllib.request.build_opener(urllib.request.ProxyHandler({}), SemRedirecionar).open


def pede(url, metodo="GET", corpo=None, cab=None, forma=False, tempo=60):
    """Devolve (código, cabecalhos, dados). Nao levanta erro por código HTTP."""
    cab = dict(cab or {})
    if corpo is not None:
        corpo = (urllib.parse.urlencode(corpo) if forma else json.dumps(corpo)).encode()
        cab["Content-Type"] = "application/x-www-form-urlencoded" if forma else "application/json"
    try:
        r = ABRE(urllib.request.Request(url, corpo, cab, method=metodo), timeout=tempo)
    except urllib.error.HTTPError as e:
        r = e
    except OSError:
        raise Falha("sem resposta")
    try:
        with r:
            b = r.read()
    except OSError:
        raise Falha("a resposta foi interrompida")
    try:
        d = json.loads(b) if b.strip() else None
    except ValueError:
        d = None
    return r.status, r.headers, d


def motivo(cod, d):
    """So o aviso do programa: a resposta inteira poderia conter chaves."""
    if isinstance(d, list):
        t = "; ".join(str(x.get("errorMessage", "")) for x in d if isinstance(x, dict))
        t = re.sub(r"[A-Za-z0-9_+/=-]{20,}", "***", t)
        if t.strip("; "):
            return f"{t[:200]} (código {cod})"
    return f"código {cod}"


def certo(r):
    if not 200 <= r[0] < 300:
        raise Falha(motivo(r[0], r[2]))
    return r[2]


def arr(nome, caminho, metodo="GET", corpo=None):
    chave = prepara.le_chave(nome) or ""
    return certo(pede(BASES[nome] + API[nome] + caminho, metodo, corpo, {"X-Api-Key": chave}, tempo=120))


def jelly(caminho, metodo="GET", corpo=None, token="", aparelho="instalador"):
    cab = f'MediaBrowser Client="Dreamstasy", Device="Dreamstasy", DeviceId="dreamstasy-{aparelho}", Version="1"'
    return pede(BASES["jellyfin"] + caminho, metodo, corpo, {"Authorization": cab + (f', Token="{token}"' if token else "")})


def espera_todos():
    falta = dict(SAUDE)
    for _ in range(TENTATIVAS):
        for n, c in list(falta.items()):
            try:
                if pede(BASES[n] + c, tempo=5)[0] == 200:
                    del falta[n]
            except Falha:
                pass
        if not falta:
            return
        time.sleep(ESPERA)
    raise Falha("não ligou: " + ", ".join(NOME[n] for n in falta))


# ---- logins ----

def entra_jellyfin(u, s, aparelho="instalador"):
    # um novo login do mesmo aparelho cancela o anterior: por isso a prova usa outro
    cod, _, d = jelly("/Users/AuthenticateByName", "POST", {"Username": u, "Pw": s}, aparelho=aparelho)
    if cod == 200 and d and d.get("AccessToken"):
        return d
    if cod == 401:
        return None
    raise Falha(f"resposta inesperada ao entrar (código {cod})")


def prova_jellyfin(u, s):
    d = entra_jellyfin(u, s, "prova")
    if d:
        jelly("/Sessions/Logout", "POST", token=d["AccessToken"], aparelho="prova")
    return d is not None


def login_jellyfin(u, s):
    if not certo(jelly("/System/Info/Public")).get("StartupWizardCompleted"):
        # na 12.4 a conta inicial so passa a existir depois desta leitura
        certo(jelly("/Startup/User"))
        cod, _, d = jelly("/Startup/User", "POST", {"Name": u, "Password": s})
        # 403: uma tentativa interrompida ja criou a conta; o login abaixo diz se e a mesma
        if cod != 403 and not 200 <= cod < 300:
            raise Falha(motivo(cod, d))
        if entra_jellyfin(u, s) is None:
            raise Falha("já existe uma conta com outro usuário ou senha")
        certo(jelly("/Startup/Configuration", "POST", {"ServerName": "Dreamstasy", "UICulture": "pt-BR",
                                                       "MetadataCountryCode": "BR", "PreferredMetadataLanguage": "pt-BR"}))
        certo(jelly("/Startup/RemoteAccess", "POST", {"EnableRemoteAccess": True}))
        certo(jelly("/Startup/Complete", "POST", {}))
    d = entra_jellyfin(u, s)
    if d is None:
        raise Falha("já existe uma conta com outro usuário ou senha")
    if not d["User"]["Policy"]["IsAdministrator"]:
        raise Falha("a conta existe, mas não é administradora")
    return d["AccessToken"]


def chave_da_seerr():
    with open(os.path.join(prepara.CONFIG, "seerr/settings.json"), encoding="utf-8") as f:
        return json.load(f)["jellyfin"]["apiKey"]


def troca_jellyfin(u, s):
    """Com a chave que a Seerr guarda, nao e preciso saber a senha antiga. Os outros aparelhos sao desconectados."""
    if prova_jellyfin(u, s):
        return
    chave = chave_da_seerr()
    conta = next((x["Id"] for x in certo(jelly("/Users", token=chave)) if x["Name"].lower() == u.lower()), None)
    if not conta:
        raise Falha("a conta da instalação não existe mais no Jellyfin")
    certo(jelly("/Users/Password?" + urllib.parse.urlencode({"userId": conta}), "POST", {"NewPw": s}, chave))


def entra_arr(nome, u, s):
    cod, cab, _ = pede(BASES[nome] + "/login", "POST", {"username": u, "password": s}, forma=True)
    if cod != 302:
        raise Falha(f"resposta inesperada ao entrar (código {cod})")
    return "loginFailed" not in (cab.get("Location") or "") and bool(cab.get("Set-Cookie"))


def login_arr(nome, u, s):
    if not entra_arr(nome, u, s):
        grava_arr(nome, u, s)


def grava_arr(nome, u, s):
    d = arr(nome, "/config/host")
    d.update(username=u, password=s, passwordConfirmation=s, authenticationMethod="forms", authenticationRequired="enabled")
    arr(nome, f"/config/host/{d['id']}", "PUT", d)


def entra_qbit(u, s):
    cod = pede(BASES["qbittorrent"] + "/api/v2/auth/login", "POST", {"username": u, "password": s}, forma=True)[0]
    if cod == 403:
        raise Falha("muitas senhas erradas seguidas; espere uma hora")
    return 200 <= cod < 300


def login_qbit(u, s):
    if not entra_qbit(u, s):
        grava_qbit(u, s)


def grava_qbit(u, s):
    certo(pede(BASES["qbittorrent"] + "/api/v2/app/setPreferences", "POST",
               {"json": json.dumps({"web_ui_username": u, "web_ui_password": s})},
               {"Authorization": "Bearer " + (prepara.le_chave("qbittorrent") or "")}, forma=True))


def baz(caminho, corpo=None):
    return certo(pede(BASES["bazarr"] + "/api/" + caminho, "POST" if corpo else "GET", corpo,
                      {"X-API-KEY": prepara.le_chave("bazarr") or ""}, forma=True, tempo=120))


def entra_bazarr(u, s):
    cod = pede(BASES["bazarr"] + "/api/system/account", "POST", {"action": "login", "username": u, "password": s}, forma=True)[0]
    if cod == 429:
        raise Travado("muitas senhas erradas seguidas; espere um minuto e rode de novo")
    if cod not in (204, 403):
        raise Falha(f"resposta inesperada ao entrar (código {cod})")
    return cod == 204


def login_bazarr(u, s):
    if not entra_bazarr(u, s):
        grava_bazarr(u, s)


def grava_bazarr(u, s):
    baz("system/settings", [("settings-auth-type", "form"), ("settings-auth-username", u), ("settings-auth-password", s)])


def seerr(caminho, metodo="GET", corpo=None):
    return certo(pede(BASES["seerr"] + "/api/v1" + caminho, metodo, corpo, {"X-Api-Key": prepara.le_chave("seerr") or ""}))


def entra_seerr(u, s):
    cod = pede(BASES["seerr"] + "/api/v1/auth/jellyfin", "POST", {"username": u, "password": s})[0]
    if cod not in (200, 401, 403):
        raise Falha(f"resposta inesperada ao entrar (código {cod})")
    return cod == 200


def login_seerr(u, s):
    """A Seerr usa a conta do Jellyfin. Sem serverType ela responde que nao ha administrador."""
    if certo(pede(BASES["seerr"] + "/api/v1/settings/public"))["mediaServerType"] == NAO_CONFIGURADO:
        certo(pede(BASES["seerr"] + "/api/v1/auth/jellyfin", "POST",
                   {"username": u, "password": s, "email": u, "hostname": "jellyfin", "port": PORTA["jellyfin"],
                    "useSsl": False, "urlBase": "", "serverType": JELLYFIN}))
    elif not entra_seerr(u, s):
        raise Falha("já existe uma conta com outro usuário ou senha")


def entra_inicio(u, s):
    cod = pede(BASES["inicio"] + "/entrar", "POST", {"usuario": u, "senha": s}, {"X-Dreamstasy": "1"})[0]
    if cod == 429:
        raise Travado("muitas senhas erradas seguidas; espere um minuto e rode de novo")
    if cod not in (200, 403):
        raise Falha(f"resposta inesperada ao entrar (código {cod})")
    return cod == 200


ENTRA = {"jellyfin": prova_jellyfin, "inicio": entra_inicio, "qbittorrent": entra_qbit,
         "bazarr": entra_bazarr, "seerr": entra_seerr,
         **{n: (lambda u, s, n=n: entra_arr(n, u, s)) for n in API}}


def prova_login(nome, u, s):
    if not ENTRA[nome](u, s):
        raise Falha("a senha certa não entrou")
    try:
        entrou = ENTRA[nome](u, secrets.token_urlsafe(16))
    except Travado:  # nem avaliou a senha errada: tambem nao entrou
        entrou = False
    if entrou:
        raise Falha("aceitou uma senha errada")


# ---- ligacoes ----

def campo(item, nome):
    return next((c.get("value") for c in item.get("fields", []) if c["name"] == nome), None)


def liga(dono, onde, tipo, nome, valores, extra=None):
    """Cria ou corrige uma ligacao, sempre depois de o proprio programa testa-la."""
    atuais = arr(dono, onde)
    ja = next((x for x in atuais if x["name"] == nome and x["implementation"] == tipo), None)
    if SO_PROVA and not ja:
        return
    item = ja or next((x for x in arr(dono, onde + "/schema") if x["implementation"] == tipo), None)
    if not item:
        raise Falha(f"o {NOME[dono]} não conhece {tipo}")
    conhecidos = {c["name"] for c in item["fields"]}
    if set(valores) - conhecidos:
        raise Falha(f"o {NOME[dono]} mudou os campos de {tipo}")
    for c in item["fields"]:
        if c["name"] in valores:
            c["value"] = valores[c["name"]]
    item.update({"name": nome}, **(extra or {}))
    arr(dono, onde + "/test", "POST", item)
    if SO_PROVA:
        return
    arr(dono, f"{onde}/{ja['id']}" if ja else onde, "PUT" if ja else "POST", item)


def biblioteca(token):
    tem = lambda c: any(c in (p.get("Locations") or []) for p in certo(jelly("/Library/VirtualFolders", token=token)))
    for nome, tipo, caminho in BIBLIOTECAS:
        if not tem(caminho):
            q = urllib.parse.urlencode({"name": nome, "collectionType": tipo, "paths": caminho, "refreshLibrary": "false"})
            certo(jelly("/Library/VirtualFolders?" + q, "POST", {"LibraryOptions": {
                "PreferredMetadataLanguage": "pt-BR", "MetadataCountryCode": "BR", "PathInfos": [{"Path": caminho}]}}, token))
            if not tem(caminho):
                raise Falha(f"a biblioteca {nome} não foi criada")
    certo(jelly("/Library/Refresh", "POST", token=token))


def jellyfin_atento(token):
    """Nota arquivos novos em 15 segundos, nao em 60: a legenda aparece mais cedo. Outro valor escolhido pela pessoa fica."""
    d = certo(jelly("/System/Configuration", token=token))
    if d["LibraryMonitorDelay"] == 60:
        certo(jelly("/System/Configuration", "POST", d | {"LibraryMonitorDelay": 15}, token))


def chave_jellyfin(token):
    busca = lambda: next((k["AccessToken"] for k in certo(jelly("/Auth/Keys", token=token))["Items"] if k.get("AppName") == "Dreamstasy"), None)
    if not busca():
        certo(jelly("/Auth/Keys?app=Dreamstasy", "POST", token=token))
    chave = busca()
    if not chave:
        raise Falha("a chave não foi criada")
    return chave


def arr_qbit(nome):
    categoria = {"radarr": "movieCategory", "sonarr": "tvCategory"}[nome]
    liga(nome, "/downloadclient", "QBittorrent", "qBittorrent",
         {"host": "qbittorrent", "port": PORTA["qbittorrent"], "apiKey": prepara.le_chave("qbittorrent"), "username": "", "password": "", categoria: nome},
         {"enable": True})


def arr_pasta(nome):
    if not any(p["path"].rstrip("/") == PASTA[nome] for p in arr(nome, "/rootfolder")):
        arr(nome, "/rootfolder", "POST", {"path": PASTA[nome]})


def arr_jellyfin(nome, token):
    apaga = {"radarr": ("onMovieDelete", "onMovieFileDelete"), "sonarr": ("onSeriesDelete", "onEpisodeFileDelete")}[nome]
    liga(nome, "/notification", "MediaBrowser", "Jellyfin",
         {"host": "jellyfin", "port": PORTA["jellyfin"], "apiKey": chave_jellyfin(token), "updateLibrary": True, "notify": False},
         dict.fromkeys(("onDownload", "onUpgrade", "onRename", *apaga), True))


def prowlarr_arr(nome):
    liga("prowlarr", "/applications", NOME[nome], NOME[nome],
         {"prowlarrUrl": f"http://prowlarr:{PORTA['prowlarr']}", "baseUrl": f"http://{nome}:{PORTA[nome]}", "apiKey": prepara.le_chave(nome)},
         {"syncLevel": "fullSync"})


FLARE = "FlareSolverr"


def flare_cria():
    """Devolve a etiqueta que faz uma fonte passar pelo FlareSolverr. Quem cria e a pagina inicial, que fica sempre ligada."""
    quer = FLARE.lower()
    e = next((t for t in arr("prowlarr", "/tag") if t["label"] == quer), None) or arr("prowlarr", "/tag", "POST", {"label": quer})
    if not any(x["implementation"] == FLARE for x in arr("prowlarr", "/indexerProxy")):
        liga("prowlarr", "/indexerProxy", FLARE, FLARE, {"host": "http://flaresolverr:8191/", "requestTimeout": 60}, {"tags": [e["id"]]})
    return e["id"]


def flare_prova():
    x = next((x for x in arr("prowlarr", "/indexerProxy") if x["implementation"] == FLARE), None)
    if not x:
        raise Falha("o Prowlarr ainda não conhece o FlareSolverr")
    arr("prowlarr", "/indexerProxy/test", "POST", x)


def bazarr_idiomas():
    """Legenda brasileira e, junto, a inglesa. Escolhas feitas depois na tela do Bazarr sao respeitadas."""
    if baz("system/languages/profiles"):
        return
    item = lambda i, l: {"id": i, "language": l, "hi": "False", "forced": "False", "audio_exclude": "False", "audio_only_include": "False"}
    perfil = [{"profileId": 1, "name": "Brasileira e inglesa", "cutoff": None, "items": [item(1, "pb"), item(2, "en")],
               "mustContain": [], "mustNotContain": [], "originalFormat": None}]
    g = [("languages-enabled", "pb"), ("languages-enabled", "en"), ("languages-profiles", json.dumps(perfil))]
    for t in ("serie", "movie"):
        g += [(f"settings-general-{t}_default_enabled", "true"), (f"settings-general-{t}_default_profile", "1")]
    # os cinco funcionam sem conta: dois de series, dois de anime e um de filmes (este quase so em ingles)
    g += [("settings-general-enabled_providers", p) for p in ("subvault", "tvsubtitles", "animetosho_net", "tsukihime", "subtitlecat")]
    baz("system/settings", g)
    if not baz("system/languages/profiles"):
        raise Falha("os idiomas não foram guardados")


def bazarr_arr(nome):
    # sem ligacao, ele mostra a versao "unknown" e parece estar tudo bem
    if (baz("system/status")["data"].get(f"{nome}_version") or "unknown") == "unknown":
        raise Falha(f"não conseguiu falar com o {NOME[nome]}")


def seerr_bibliotecas():
    ids = {b["id"] for b in seerr("/settings/jellyfin/library/sync", "POST", {}) if b["type"] in ("movie", "show")}
    if len(ids) < len(BIBLIOTECAS):
        raise Falha("a Seerr não viu as bibliotecas do Jellyfin")
    for i in ids:
        seerr("/settings/jellyfin/library/" + urllib.parse.quote(i), "PUT", {"enabled": True})


def seerr_arr(nome):
    item = {"name": NOME[nome], "hostname": nome, "port": PORTA[nome], "apiKey": prepara.le_chave(nome), "useSsl": False, "baseUrl": ""}
    r = seerr(f"/settings/{nome}/test", "POST", item)
    if not any(p["path"].rstrip("/") == PASTA[nome] for p in r["rootFolders"]):
        raise Falha(f"a pasta do {NOME[nome]} não apareceu")
    if SO_PROVA:
        return
    ja = next((x for x in seerr(f"/settings/{nome}") if x["hostname"] == nome), None)
    if ja:  # so a ligacao; perfil e outras escolhas da pessoa ficam
        seerr(f"/settings/{nome}/{ja['id']}", "PUT", {k: v for k, v in (ja | item).items() if k != "id"})  # ela recusa receber o proprio id
        return
    p = next((x for x in r["profiles"] if x["name"] == PERFIL), r["profiles"][0])
    item |= {"activeProfileId": p["id"], "activeProfileName": p["name"], "activeDirectory": PASTA[nome], "tags": [], "is4k": False,
             "isDefault": True, "syncEnabled": True, "preventSearch": False, "tagRequests": False, "overrideRule": []}
    if nome == "radarr":
        item["minimumAvailability"] = "released"
    else:
        item |= {"seriesType": "standard", "animeSeriesType": "anime", "activeAnimeProfileId": p["id"], "activeAnimeProfileName": p["name"],
                 "activeAnimeDirectory": PASTA[nome], "animeTags": [], "enableSeasonFolders": True, "monitorNewItems": "all"}
    seerr(f"/settings/{nome}", "POST", item)


def seerr_termina():
    if certo(pede(BASES["seerr"] + "/api/v1/settings/public"))["initialized"]:
        return
    seerr("/settings/main", "POST", {"applicationTitle": "Dreamstasy", "locale": "pt-BR", "localLogin": False})
    seerr("/settings/initialize", "POST", {})


def mesma_copia():
    """O download e a biblioteca precisam poder dividir o mesmo arquivo, sem ocupar o dobro."""
    a = os.path.join(prepara.DADOS, "downloads", ".teste-" + secrets.token_hex(4))
    b = os.path.join(prepara.DADOS, "biblioteca", os.path.basename(a))
    try:
        with open(a, "x") as f:
            f.write("x")
        os.link(a, b)
        if os.stat(a).st_ino != os.stat(b).st_ino:
            raise Falha("os arquivos sairam separados")
    except OSError:
        raise Falha("downloads e biblioteca precisam ficar no mesmo disco")
    finally:
        for x in (a, b):
            if os.path.lexists(x):
                os.unlink(x)


def etapa(texto, faz, vezes=3):
    for n in range(vezes):
        try:
            r = faz()
            print(f"  [ok] {texto}", flush=True)
            return r
        except Falha as e:
            erro = str(e)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            erro = "resposta em formato inesperado"
        if n + 1 < vezes:
            time.sleep(ESPERA)
    print(f"  [falhou] {texto}: {erro}", flush=True)
    raise SystemExit(1)


def confere_entrada(u, s):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{2,31}", u):
        return "Usuário: de 3 a 32 letras sem acento, números, ponto, traço ou sublinhado."
    if not 10 <= len(s) <= 128 or s != s.strip() or not s.isprintable():
        return "Senha: de 10 a 128 caracteres, sem espaço no começo ou no fim."


def troca_senha():
    s = sys.stdin.readline().rstrip("\n")
    if erro := confere_entrada("pessoa", s):
        sys.exit(erro)
    etapa("Programas ligados", espera_todos, 1)
    # o usuario foi guardado na instalacao; repetir com a mesma senha nova completa uma troca interrompida
    u = etapa("Usuário encontrado", lambda: arr("radarr", "/config/host")["username"] or falta_instalar())
    etapa("Senha nova no Jellyfin", lambda: troca_jellyfin(u, s))
    # grava direto: experimentar antes contaria como senha errada, e alguns programas travam depois de cinco
    for n in API:
        etapa(f"Senha nova no {NOME[n]}", lambda: grava_arr(n, u, s))
    etapa("Senha nova no qBittorrent", lambda: grava_qbit(u, s))
    etapa("Senha nova no Bazarr", lambda: grava_bazarr(u, s))
    for n in NOME:
        etapa(f"{NOME[n]}: senha certa entra, errada não", lambda: prova_login(n, u, s), 12)
    print("Senha trocada em todos.")


def conta():
    """Quanto ha em cada programa: a copia leva estes numeros, e a conferencia compara."""
    ch = chave_da_seerr()
    return {"filmes": len(arr("radarr", "/movie")), "séries": len(arr("sonarr", "/series")), "fontes de busca": len(arr("prowlarr", "/indexer")),
            "downloads": len(certo(pede(BASES["qbittorrent"] + "/api/v2/torrents/info", cab={"Authorization": "Bearer " + (prepara.le_chave("qbittorrent") or "")}))),
            "contas": len(certo(jelly("/Users", token=ch))), "bibliotecas": len(certo(jelly("/Library/VirtualFolders", token=ch))),
            "pedidos": seerr("/request?take=1")["pageInfo"]["results"]}


def nada_sumiu(antes):
    agora = conta()
    if some := [f"{n} ({v} antes, {agora[n]} agora)" for n, v in antes.items() if agora[n] < v]:
        raise Falha("sumiu: " + ", ".join(some))


def confere():
    """Depois de atualizar ou restaurar: prova tudo so com as chaves, sem senha e sem alterar nada."""
    global SO_PROVA
    SO_PROVA = True
    antes = sys.stdin.read().strip()
    etapa("Programas ligados", espera_todos, 1)
    ch = etapa("Seerr guarda a chave do Jellyfin", chave_da_seerr)
    for n in PASTA:
        etapa(f"{NOME[n]} fala com o qBittorrent", lambda: arr_qbit(n), 10)
        etapa(f"{NOME[n]} avisa o Jellyfin", lambda: arr_jellyfin(n, ch), 10)
        etapa(f"Prowlarr fala com o {NOME[n]}", lambda: prowlarr_arr(n), 10)
        etapa(f"Bazarr fala com o {NOME[n]}", lambda: bazarr_arr(n), 10)
        etapa(f"Seerr fala com o {NOME[n]}", lambda: seerr_arr(n), 10)
    etapa("Prowlarr usa o FlareSolverr", flare_prova, 30)
    if antes:
        etapa("Nada sumiu", lambda: nada_sumiu(json.loads(antes)), 20)
    print("Tudo ligado e testado.")


def falta_instalar():
    raise Falha("termine a instalação antes de trocar a senha")


def main():
    linhas = sys.stdin.read().split("\n")
    u, s = (linhas + ["", ""])[:2]
    erro = confere_entrada(u, s)
    if erro:
        sys.exit(erro)
    etapa("Programas ligados", espera_todos, 1)
    token = etapa("Conta do Jellyfin", lambda: login_jellyfin(u, s))
    try:
        for n in API:
            etapa(f"Conta do {NOME[n]}", lambda: login_arr(n, u, s))
        etapa("Conta do qBittorrent", lambda: login_qbit(u, s))
        etapa("Conta do Bazarr", lambda: login_bazarr(u, s))
        etapa("Seerr usa a conta do Jellyfin", lambda: login_seerr(u, s))
        for n in NOME:
            etapa(f"{NOME[n]}: senha certa entra, errada não", lambda: prova_login(n, u, s), 1)
        etapa("Bibliotecas Filmes e Séries no Jellyfin", lambda: biblioteca(token))
        etapa("Jellyfin atento a arquivos novos", lambda: jellyfin_atento(token))
        for n in PASTA:
            etapa(f"Pasta do {NOME[n]}", lambda: arr_pasta(n))
            etapa(f"{NOME[n]} fala com o qBittorrent", lambda: arr_qbit(n))
            etapa(f"{NOME[n]} avisa o Jellyfin", lambda: arr_jellyfin(n, token))
            etapa(f"Prowlarr fala com o {NOME[n]}", lambda: prowlarr_arr(n))
            etapa(f"Bazarr fala com o {NOME[n]}", lambda: bazarr_arr(n), 10)
        etapa("Prowlarr usa o FlareSolverr", flare_prova, 30)
        etapa("Idiomas das legendas no Bazarr", bazarr_idiomas)
        etapa("Seerr vê as bibliotecas", seerr_bibliotecas)
        for n in PASTA:
            etapa(f"Seerr fala com o {NOME[n]}", lambda: seerr_arr(n))
        etapa("Seerr pronta para pedidos", seerr_termina)
        etapa("Vídeo baixado não ocupa espaço em dobro", mesma_copia, 1)
    finally:
        try:
            jelly("/Sessions/Logout", "POST", token=token)
        except Falha:
            pass
    print("Tudo ligado e testado.")


if __name__ == "__main__":
    if sys.argv[1:] == ["senha"]:
        troca_senha()
    elif sys.argv[1:] == ["confere"]:
        confere()
    elif sys.argv[1:] == ["conta"]:
        try:
            print(json.dumps(conta(), ensure_ascii=False))
        except (Falha, KeyError, TypeError, ValueError, OSError):
            sys.exit("um programa não respondeu")
    else:
        main()
