"""Mostra a página inicial com programas de mentira: python3 testes/demo_inicio.py [porta]
Só neste computador. Usuário: pessoa. Senha: demonstra123. Nada é baixado nem importado."""
import http.server, json, os, subprocess, sys, tempfile, threading, time, urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ + "/nucleo"); sys.dont_write_bytecode = True
import prepara

CONTA = {"pessoa": ("demonstra123", True), "visita": ("demonstra123", False)}
F = lambda i, t, a: {"id": i, "title": t, "year": a, "hasFile": False}
FILMES = [F(1, "Sprite Fright", 2021), F(2, "Big Buck Bunny", 2008), F(3, "Big Buck Bunny Returns", 2009), F(4, "Cosmos Laundromat", 2015), F(6, "Agent 327", 2017), F(7, "Tears of Steel", 2012)]
SERIE = {"id": 9, "title": "Pioneer One", "year": 2010}
PELO_ID = "Found matching movie via grab history, but release was matched to movie by ID. Manual Import required."


def parado(did, titulo, msg, est="importBlocked", **k):
    return {"downloadId": did, "title": titulo, "trackedDownloadState": est, "trackedDownloadStatus": "warning", "statusMessages": [{"messages": [msg]}], **k}


def arq(did, nome, tam, *rej, **k):
    return {"id": 1, "path": "/dados/downloads/" + nome, "folderName": nome, "size": tam, "quality": {}, "languages": [], "releaseGroup": "", "indexerFlags": 0,
            "downloadId": did, "rejections": [{"reason": r} for r in rej], **k}


class Mundo:
    """Radarr, Sonarr, Bazarr, qBittorrent e Jellyfin de mentira."""
    def __init__(s, config, cheio=True):
        s.config, s.pedidos, s.ordens, s.ini, s.fontes, s.fora = config, [], [], time.time(), 2, set()
        s.baz = {"general": {"enabled_providers": ["subvault"]}, "opensubtitlescom": {"username": "", "password": ""}}; s.site = "Good"
        s.prowlarr = {"tag": [], "indexerProxy": [], "indexer": [{"id": 1, "tags": []}, {"id": 2, "tags": [7]}], "indexerstatus": [], "command": []}
        s.nova = {"projeto": "", "versao": "99.0", "novidades": ["Um exemplo de novidade", "Outro exemplo"]}
        s.fila = {"radarr": [
            parado("D1", "Untitled.Blender.Movie.2021.1080p", PELO_ID, movieId=1, movie=FILMES[0]),
            parado("D2", "Big.Buck.Bunny.2008.1080p.WEB", "Movie title mismatch, automatic import is not possible. Manual Import required."),
            parado("D3", "Cosmos.Laundromat.2015.Sample", PELO_ID, movieId=4, movie=FILMES[3]),
            parado("D5", "Recente.2020", "No files found are eligible for import in /x", "importPending"),
            {**parado("D6", "Normal.2020", "", "downloading"), "trackedDownloadStatus": "ok"},
            parado("D7", "Teimoso.Agent.2017", PELO_ID, movieId=6, movie=FILMES[4]),
            parado("D9", "Quebrado.2010", "Unable to parse download"),
            parado("DA", "Big.Bunny.Buck.1080p.WEB", "Movie title mismatch, automatic import is not possible. Manual Import required."),
            parado("DB", "Ja.Tenho.1080p", PELO_ID, movieId=20, movie={"id": 20, "title": "Já Tenho", "year": 2001, "hasFile": True}),
            parado("DC", "Repetido.2003.Dual-Audio", "Not an upgrade for existing movie file", movieId=22),
            parado("DD", "Repetido.2003.Sozinho", "Not an upgrade for existing movie file", movieId=22),
            parado("D8", "Tears.Pack.2012", PELO_ID, movieId=7, movie=FILMES[5])] if cheio else [],
            "sonarr": [parado("S1", "P1.Temporada.1", "Unknown Series", seriesId=9, episodeId=n, series=SERIE) for n in (91, 92)] if cheio else []}
        s.arqs = {"D1": [arq("D1", "u.mkv", 9e9, "Unknown Movie"), arq("D1", "extra.mkv", 1e7, "Sample")], "D2": [arq("D2", "b.mkv", 9e9, "Unknown Movie")],
                  "D3": [arq("D3", "c.mkv", 1e7, "Sample")], "D7": [arq("D7", "t.mkv", 9e9, "Unknown Movie")], "D8": [arq("D8", "1.mkv", 9e9), arq("D8", "2.mkv", 8e9)],
                  "DA": [arq("DA", "semano.mkv", 9e9, "Unknown Movie")], "DB": [arq("DB", "tem.mkv", 9e9, "Unknown Movie")],
                  **{d: [arq(d, "r.mkv", 2.8e9, "Not an upgrade for existing movie file")] for d in ("DC", "DD")},
                  "S1": [arq("S1", f"e{n}.mkv", 1e9, series=SERIE, episodes=[{"id": 90 + n}], releaseType="singleEpisode") for n in (1, 2)] + [arq("S1", "x.mkv", 1e8, "Unable to parse file")]}
        for i, x in enumerate(s.fila["radarr"] + s.fila["sonarr"]): x["id"] = 100 + i
        arqv = lambda n, g: {"size": g, "path": f"/dados/biblioteca/filmes/{n}/{n}.mkv"}
        # guardados: W1 perdeu o video; W2 foi trocado por um melhor; W4 nunca foi guardado; T7 perdeu o titulo; W3 ninguem conhece
        s.guardados = {22: {**F(22, "Repetido", 2003), "hasFile": True, "movieFile": {"size": 2e9, "path": "/x/r.mkv", "quality": {"quality": {"name": "WEBDL-1080p"}}, "mediaInfo": {"audioLanguages": "spa/jpn"}}},
                       23: {"id": 23, "movieFile": arqv("W1", 3e9)}, 24: {"id": 24, "movieFile": arqv("W2", 4e9)}, 25: {"id": 25}}
        s.pastas = {"/dados/biblioteca/filmes/W2/": [{"path": "/dados/biblioteca/filmes/W2/W2.mkv", "size": 4e9}], "/dados/biblioteca/series/P/": [{"path": "/dados/biblioteca/series/P/2.mkv", "size": 2e9}]}
        s.historia = {"radarr": [("W1", 23), ("W2", 24), ("W4", 25), ("T7", 77)], "sonarr": [("E1", 9), ("E2", 9), ("G1", 78)]}
        s.veio = {"W1": [{"movieId": 23}], "W2": [{"movieId": 24}], "E1": [{"episodeId": 51}], "E2": [{"episodeId": 51}, {"episodeId": 52}]}
        s.sobra, s.acesso, s.sem_titulos, s.midia = [], True, False, {"radarr": {"id": 1, "autoUnmonitorPreviouslyDownloadedMovies": False}, "sonarr": {"id": 1, "autoUnmonitorPreviouslyDownloadedEpisodes": True}}
        s.tirados, s.apagados, s.mudou = [], [], []
        pb, en = {"name": "Brazilian Portuguese", "code2": "pb"}, {"name": "English", "code2": "en"}
        s.filmes = [{"title": "Sintel", "radarrId": 5, "missing_subtitles": [pb, en]}, {"title": "Só falta a inglesa", "radarrId": 6, "missing_subtitles": [en]}] if cheio else []
        s.episodios = [{"seriesTitle": "Pioneer One", "sonarrSeriesId": 9, "sonarrEpisodeId": n, "missing_subtitles": [pb]} for n in (1, 2, 3)] if cheio else []
        s.torrents = lambda: [dict(hash=n.lower(), name=n, state=e, progress=min(1, p + (time.time() - s.ini) * v / 1000), dlspeed=v * 2e6, eta=f, size=t) for n, e, p, v, f, t in (
            ("Elephants.Dream.2006.1080p", "downloading", .42, 3, 760, 1.4e9), ("Caminandes.S01.1080p", "stalledDL", .08, 0, 8640000, 6e8),
            ("Glass.Half.2015", "queuedDL", 0, 0, 8640000, 3e8), ("Spring.2019.1080p", "stalledUP", 1, 0, 8640000, 1.1e9), ("Hero.2018.1080p", "uploading", 1, 0, 8640000, 7e8))] if cheio else []

    def responde(s, nome, metodo, rota, q, corpo, cab):
        s.pedidos.append((nome, metodo, rota, q))
        if nome in s.fora: return 503, None
        if rota == "/novidades.json": return 200, s.nova
        if nome == "jellyfin":
            if rota != "/Users/AuthenticateByName": return 200, {}
            certa, adm = CONTA.get(corpo["Username"], (None, 0))
            return (200, {"AccessToken": "tok", "User": {"Policy": {"IsAdministrator": adm}}}) if corpo["Pw"] == certa else (401, None)
        if rota in ("/ping", "/", "/api/system/ping", "/api/v1/status"): return 200, {}
        chave = prepara.le_chave(nome, s.config)
        if chave not in (cab.get("X-Api-Key"), cab.get("X-API-KEY"), (cab.get("Authorization") or "")[7:]): return 401, None
        if nome == "qbittorrent":
            if rota.endswith("/delete"):
                d = dict(corpo); s.apagados.append((d["hashes"], d["deleteFiles"])); s.sobra = [t for t in s.sobra if t["hash"] != d["hashes"]]; return 200, None
            return 200, s.torrents() + s.sobra
        if nome == "bazarr":
            if metodo == "PATCH": return 204, None
            if metodo == "POST":
                f = lambda k: [v for n, v in corpo if n == "settings-" + k]
                if f("general-enabled_providers"): s.baz["general"]["enabled_providers"] = [x for x in f("general-enabled_providers") if x]
                u, p = (f("opensubtitlescom-" + k)[0] for k in ("username", "password")); s.baz["opensubtitlescom"] = {"username": u, "password": int(p) if p.isdigit() else p}  # como o real, estraga senha so de numeros
                s.site = "Good"; return 204, None
            if rota.startswith("/api/providers/"):
                time.sleep(float(os.environ.get("DS_LENTO", "3")))
                if s.baz["opensubtitlescom"]["password"] == "errada": s.site = "AuthenticationError"
                return 200, {"data": []}
            if rota == "/api/providers": return 200, {"data": [{"name": n, "status": s.site if n == "opensubtitlescom" else "Good", "retry": "-"} for n in s.baz["general"]["enabled_providers"]]}
            if rota == "/api/series": return 200, {"data": [{"sonarrSeriesId": 9, "title": "Pioneer One", "episodeFileCount": 6}]}
            return 200, {"/api/movies/wanted": {"data": s.filmes}, "/api/episodes/wanted": {"data": s.episodios}, "/api/system/settings": s.baz}[rota]
        r = rota[len("/api/v3/"):]
        if nome == "prowlarr":
            onde, _, resto = r.partition("/"); l = s.prowlarr[onde]
            if resto == "schema": return 200, [{"implementation": "FlareSolverr", "fields": [{"name": "host"}, {"name": "requestTimeout"}], "tags": []}]
            if resto == "test":
                if onde == "indexer": s.prowlarr["indexerstatus"] = [x for x in s.prowlarr["indexerstatus"] if x["indexerId"] != corpo["id"]]
                return 200, {}
            if resto == "bulk":
                for x in l:
                    if x["id"] in corpo["ids"]: x["tags"] = x["tags"] + corpo["tags"]
                return 202, l
            if metodo == "POST": l.append(corpo | {"id": len(l) + 1}); return 201, l[-1]
            return 200, l
        if r == "queue": return 200, {"records": s.fila[nome]}
        if r.startswith("queue/"):
            x = next(x for x in s.fila[nome] if x["id"] == int(r[6:])); s.tirados.append((x["downloadId"], metodo, q))
            if x["downloadId"] != "D8": s.fila[nome] = [y for y in s.fila[nome] if y["downloadId"] != x["downloadId"]]  # D8: teimoso, nao sai
            return 200, {}
        if r == "history" and "downloadId" in q:
            if q["downloadId"] in ("DC", "DD"): return 200, {"records": [{"eventType": "grabbed", "data": {"releaseSource": "Search" if q["downloadId"] == "DD" else "InteractiveSearch"}}]}
            return 200, {"records": [{"eventType": "downloadFolderImported", **x} for x in s.veio.get(q["downloadId"], [])]}
        if r == "history": return 200, {"records": [{"eventType": "grabbed", "downloadId": h, "movieId" if nome == "radarr" else "seriesId": i} for h, i in s.historia[nome]]}
        if r.startswith("movie/"): return 200, s.guardados[int(r[6:])]
        if r == "movie": return 200, [] if s.sem_titulos else FILMES + list(s.guardados.values())
        if r == "series": return 200, [] if s.sem_titulos else [SERIE]
        if r == "episode": return 200, [{"id": 51, "episodeFileId": 0}, {"id": 52, "episodeFileId": 7}]
        if r == "episodefile": return 200, [{"id": 7, "path": "/dados/biblioteca/series/P/2.mkv", "size": 2e9}]
        if r == "filesystem": return 200, {"files": s.pastas.get(q["path"], [])}
        if r.startswith("config/mediamanagement"):
            if metodo == "PUT": s.midia[nome] = corpo; s.mudou.append(nome)
            return 200, s.midia[nome]
        if r == "rootfolder": return 200, [{"path": "/dados/biblioteca/filmes", "freeSpace": 812e9, "accessible": s.acesso}]
        if r == "diskspace": return 200, [{"path": "/", "freeSpace": 9e9, "totalSpace": 50e9}, {"path": "/dados", "freeSpace": 812e9, "totalSpace": 2e12}, {"path": "/dados/bib", "freeSpace": 1, "totalSpace": 2}]
        if r == "indexer": return 200, [{}] * s.fontes
        if r == "manualimport" and metodo == "GET" and q.get("downloadId") != "D9": return 200, s.arqs.get(q.get("downloadId"), [])
        if r == "manualimport" and metodo == "GET" and q.get("downloadId") == "D9": return 500, None
        if r == "manualimport" and corpo[0]["path"].endswith(("semano.mkv", "tem.mkv")): return 500, None  # como o real, com nome que ele nao entende
        if r == "manualimport":
            return 200, [{**x, "rejections": [y for y in next(a for a in s.arqs[x["downloadId"]] if a["path"] == x["path"])["rejections"] if y["reason"] != "Unknown Movie"]} for x in corpo]
        if r == "command" and corpo["name"] != "ManualImport": s.ordens.append((nome, corpo, 0)); return 201, {"id": len(s.ordens)}
        if r == "command": s.ordens.append((nome, corpo, time.time())); return 201, {"id": len(s.ordens)}
        prog, ordem, quando = s.ordens[int(r.split("/")[1]) - 1]
        if time.time() - quando < float(os.environ.get("DS_LENTO", "3")): return 200, {"status": "started"}
        did = ordem["files"][0]["downloadId"]
        if did != "D7": s.fila[prog] = [x for x in s.fila[prog] if x["downloadId"] != did]  # D7: termina "bem" sem importar
        return 200, {"status": "completed"}

    def liga(s):
        """Abre os programas de mentira e devolve o ambiente para a página."""
        env = {"DS_CONFIG": s.config, "DS_PAGINA": RAIZ + "/pagina/inicio.html", "DS_ESCUTA": "127.0.0.1", "DS_FONTE": "http://127.0.0.1:1"}; s.servidores = []
        for n in ("jellyfin", "radarr", "sonarr", "prowlarr", "bazarr", "qbittorrent", "seerr"):
            class H(http.server.BaseHTTPRequestHandler):
                nome = n
                def log_message(h, *a): pass
                def do_GET(h):
                    p = urllib.parse.urlsplit(h.path); t = int(h.headers.get("Content-Length") or 0); b = h.rfile.read(t)
                    cod, r = s.responde(h.nome, h.command, p.path, dict(urllib.parse.parse_qsl(p.query)), (urllib.parse.parse_qsl(b.decode(), True) if "urlencoded" in h.headers.get("Content-Type", "") else json.loads(b)) if b else None, h.headers)
                    b = b"" if r is None else json.dumps(r).encode()
                    h.send_response(cod); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)
                do_POST = do_PATCH = do_PUT = do_DELETE = do_GET
            x = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.servidores.append(x)
            threading.Thread(target=x.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
            if n == "seerr": env["DS_FONTE"] = f"http://127.0.0.1:{x.server_port}"
            env[f"DS_URL_{n.upper()}"] = f"http://127.0.0.1:{x.server_port}"
        return env


def prepara_config(pasta):
    subprocess.run([sys.executable, "-B", RAIZ + "/nucleo/prepara.py"], env=os.environ | {"DS_CONFIG": pasta + "/config", "DS_DADOS": pasta + "/dados"}, check=True, stdout=subprocess.DEVNULL)
    return pasta + "/config"


if __name__ == "__main__":
    porta = (sys.argv[1:] or ["7777"])[0]
    with tempfile.TemporaryDirectory() as t:
        env = Mundo(prepara_config(t), "--vazio" not in sys.argv).liga()
        if tela := os.environ.get("DS_TELA"):   # o que legendas.py contaria
            os.makedirs(t + "/config/legendas", exist_ok=True); open(t + "/config/legendas/tela.json", "w").write(tela)
        if placa := os.environ.get("DS_PLACA_TELA"):   # o que o instalador contaria da placa
            os.makedirs(t + "/config/inicio", exist_ok=True); open(t + "/config/inicio/placa.json", "w").write(placa)
        try:
            import acervo_falso; acervo_falso.liga()
        except OSError:
            print("A porta 8096 está ocupada: a página fica sem o catálogo.")
        print(f"http://localhost:{porta}  usuário: pessoa  senha: demonstra123", flush=True)
        subprocess.run([sys.executable, "-B", RAIZ + "/nucleo/inicio.py"], env=os.environ | env | {"DS_PORTA_INICIO": porta})
