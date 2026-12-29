"""Cria o mesmo login em cada programa, liga um no outro e testa tudo de verdade.
Le o usuario e a senha da entrada, uma linha para cada. Nunca mostra senha nem chave.
Pode rodar de novo com a mesma senha: confere antes de criar."""
import json, os, re, secrets, sys, time, urllib.error, urllib.parse, urllib.request
import prepara

BASES = {"jellyfin": "http://jellyfin:8096", "radarr": "http://radarr:7878",
         "prowlarr": "http://prowlarr:9696", "qbittorrent": "http://qbittorrent:8080"}
for _n in BASES:
    BASES[_n] = os.environ.get(f"DS_URL_{_n.upper()}", BASES[_n])
INTERNO = {"jellyfin": ("jellyfin", 8096), "qbittorrent": ("qbittorrent", 8080),
           "radarr": "http://radarr:7878", "prowlarr": "http://prowlarr:9696"}
API = {"radarr": "/api/v3", "prowlarr": "/api/v1"}
NOME = {"jellyfin": "Jellyfin", "radarr": "Radarr", "prowlarr": "Prowlarr", "qbittorrent": "qBittorrent"}
FILMES = "/dados/biblioteca/filmes"
ESPERA = float(os.environ.get("DS_ESPERA", "3"))
TENTATIVAS = int(os.environ.get("DS_TENTATIVAS", "100"))


class Falha(Exception):
    pass


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


ABRE = urllib.request.build_opener(urllib.request.ProxyHandler({}), SemRedirecionar).open


def pede(url, metodo="GET", corpo=None, cab=None, forma=False, tempo=60):
    """Devolve (codigo, cabecalhos, dados). Nao levanta erro por codigo HTTP."""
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
            return f"{t[:200]} (codigo {cod})"
    return f"codigo {cod}"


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
    saude = {"jellyfin": "/System/Info/Public", "radarr": "/ping", "prowlarr": "/ping", "qbittorrent": "/"}
    falta = dict(saude)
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
    raise Falha("nao ligou: " + ", ".join(NOME[n] for n in falta))


# ---- logins ----

def entra_jellyfin(u, s, aparelho="instalador"):
    # um novo login do mesmo aparelho cancela o anterior: por isso a prova usa outro
    cod, _, d = jelly("/Users/AuthenticateByName", "POST", {"Username": u, "Pw": s}, aparelho=aparelho)
    if cod == 200 and d and d.get("AccessToken"):
        return d
    if cod == 401:
        return None
    raise Falha(f"resposta inesperada ao entrar (codigo {cod})")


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
            raise Falha("ja existe uma conta com outro usuario ou senha")
        certo(jelly("/Startup/Configuration", "POST", {"ServerName": "Dreamstasy", "UICulture": "pt-BR",
                                                       "MetadataCountryCode": "BR", "PreferredMetadataLanguage": "pt-BR"}))
        certo(jelly("/Startup/RemoteAccess", "POST", {"EnableRemoteAccess": True}))
        certo(jelly("/Startup/Complete", "POST", {}))
    d = entra_jellyfin(u, s)
    if d is None:
        raise Falha("ja existe uma conta com outro usuario ou senha")
    if not d["User"]["Policy"]["IsAdministrator"]:
        raise Falha("a conta existe, mas nao e administradora")
    return d["AccessToken"]


def entra_arr(nome, u, s):
    cod, cab, _ = pede(BASES[nome] + "/login", "POST", {"username": u, "password": s}, forma=True)
    if cod != 302:
        raise Falha(f"resposta inesperada ao entrar (codigo {cod})")
    return "loginFailed" not in (cab.get("Location") or "") and bool(cab.get("Set-Cookie"))


def login_arr(nome, u, s):
    if entra_arr(nome, u, s):
        return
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
        certo(pede(BASES["qbittorrent"] + "/api/v2/app/setPreferences", "POST",
                   {"json": json.dumps({"web_ui_username": u, "web_ui_password": s})},
                   {"Authorization": "Bearer " + (prepara.le_chave("qbittorrent") or "")}, forma=True))


ENTRA = {"jellyfin": prova_jellyfin, "qbittorrent": entra_qbit,
         "radarr": lambda u, s: entra_arr("radarr", u, s), "prowlarr": lambda u, s: entra_arr("prowlarr", u, s)}


def prova_login(nome, u, s):
    if not ENTRA[nome](u, s):
        raise Falha("a senha certa nao entrou")
    if ENTRA[nome](u, secrets.token_urlsafe(16)):
        raise Falha("aceitou uma senha errada")


# ---- ligacoes ----

def campo(item, nome):
    return next((c.get("value") for c in item.get("fields", []) if c["name"] == nome), None)


def liga(dono, onde, tipo, nome, valores, extra=None):
    """Cria ou corrige uma ligacao, sempre depois de o proprio programa testa-la."""
    atuais = arr(dono, onde)
    ja = next((x for x in atuais if x["name"] == nome and x["implementation"] == tipo), None)
    item = ja or next((x for x in arr(dono, onde + "/schema") if x["implementation"] == tipo), None)
    if not item:
        raise Falha(f"o {NOME[dono]} nao conhece {tipo}")
    conhecidos = {c["name"] for c in item["fields"]}
    if set(valores) - conhecidos:
        raise Falha(f"o {NOME[dono]} mudou os campos de {tipo}")
    for c in item["fields"]:
        if c["name"] in valores:
            c["value"] = valores[c["name"]]
    item.update({"name": nome}, **(extra or {}))
    arr(dono, onde + "/test", "POST", item)
    arr(dono, f"{onde}/{ja['id']}" if ja else onde, "PUT" if ja else "POST", item)


def biblioteca(token):
    pastas = certo(jelly("/Library/VirtualFolders", token=token))
    if not any(FILMES in (p.get("Locations") or []) for p in pastas):
        q = urllib.parse.urlencode({"name": "Filmes", "collectionType": "movies", "paths": FILMES, "refreshLibrary": "false"})
        certo(jelly("/Library/VirtualFolders?" + q, "POST", {"LibraryOptions": {"PreferredMetadataLanguage": "pt-BR", "MetadataCountryCode": "BR",
                                                                                "PathInfos": [{"Path": FILMES}]}}, token))
        pastas = certo(jelly("/Library/VirtualFolders", token=token))
    if not any(FILMES in (p.get("Locations") or []) for p in pastas):
        raise Falha("a biblioteca Filmes nao foi criada")
    certo(jelly("/Library/Refresh", "POST", token=token))


def chave_jellyfin(token):
    busca = lambda: next((k["AccessToken"] for k in certo(jelly("/Auth/Keys", token=token))["Items"] if k.get("AppName") == "Dreamstasy"), None)
    if not busca():
        certo(jelly("/Auth/Keys?app=Dreamstasy", "POST", token=token))
    chave = busca()
    if not chave:
        raise Falha("a chave nao foi criada")
    return chave


def radarr_qbit():
    host, porta = INTERNO["qbittorrent"]
    liga("radarr", "/downloadclient", "QBittorrent", "qBittorrent",
         {"host": host, "port": porta, "apiKey": prepara.le_chave("qbittorrent"), "username": "", "password": "", "movieCategory": "radarr"},
         {"enable": True})


def radarr_pasta():
    if not any(p["path"].rstrip("/") == FILMES for p in arr("radarr", "/rootfolder")):
        arr("radarr", "/rootfolder", "POST", {"path": FILMES})


def radarr_jellyfin(token):
    host, porta = INTERNO["jellyfin"]
    liga("radarr", "/notification", "MediaBrowser", "Jellyfin",
         {"host": host, "port": porta, "apiKey": chave_jellyfin(token), "updateLibrary": True, "notify": False},
         {"onDownload": True, "onUpgrade": True, "onRename": True, "onMovieDelete": True, "onMovieFileDelete": True})


def prowlarr_radarr():
    liga("prowlarr", "/applications", "Radarr", "Radarr",
         {"prowlarrUrl": INTERNO["prowlarr"], "baseUrl": INTERNO["radarr"], "apiKey": prepara.le_chave("radarr")},
         {"syncLevel": "fullSync"})


def mesma_copia():
    """O download e a biblioteca precisam poder dividir o mesmo arquivo, sem ocupar o dobro."""
    a = os.path.join(prepara.DADOS, "downloads", ".teste-" + secrets.token_hex(4))
    b = os.path.join(prepara.DADOS, "biblioteca/filmes", os.path.basename(a))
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
        return "Usuario: de 3 a 32 letras sem acento, numeros, ponto, traco ou sublinhado."
    if not 10 <= len(s) <= 128 or s != s.strip() or not s.isprintable():
        return "Senha: de 10 a 128 caracteres, sem espaco no comeco ou no fim."


def main():
    linhas = sys.stdin.read().split("\n")
    u, s = (linhas + ["", ""])[:2]
    erro = confere_entrada(u, s)
    if erro:
        sys.exit(erro)
    etapa("Programas ligados", espera_todos, 1)
    token = etapa("Conta do Jellyfin", lambda: login_jellyfin(u, s))
    try:
        for n in ("radarr", "prowlarr"):
            etapa(f"Conta do {NOME[n]}", lambda: login_arr(n, u, s))
        etapa("Conta do qBittorrent", lambda: login_qbit(u, s))
        for n in NOME:
            etapa(f"{NOME[n]}: senha certa entra, errada nao", lambda: prova_login(n, u, s), 1)
        etapa("Biblioteca Filmes no Jellyfin", lambda: biblioteca(token))
        etapa("Pasta de filmes no Radarr", radarr_pasta)
        etapa("Radarr fala com o qBittorrent", radarr_qbit)
        etapa("Radarr avisa o Jellyfin", lambda: radarr_jellyfin(token))
        etapa("Prowlarr fala com o Radarr", prowlarr_radarr)
        etapa("Filme baixado nao ocupa espaco em dobro", mesma_copia, 1)
    finally:
        try:
            jelly("/Sessions/Logout", "POST", token=token)
        except Falha:
            pass
    print("Tudo ligado e testado.")


if __name__ == "__main__":
    main()
