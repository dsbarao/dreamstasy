"""Caminho completo com videos gerados aqui: pedido na Seerr -> Radarr/Sonarr -> qBittorrent -> biblioteca -> Jellyfin -> Seerr.
As obras sao livres (Creative Commons): Big Buck Bunny e a serie Pioneer One."""
import json, os, re, shutil, sqlite3, subprocess, sys, time, urllib.parse, urllib.request
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
C, D = "/opt/dreamstasy/config", "/srv/dreamstasy"
OBRAS = (("radarr", 7878, "movie", "Big Buck Bunny", "Big.Buck.Bunny.2008.1080p.BluRay.x264-TESTE", "filmes"),
         ("sonarr", 8989, "tv", "Pioneer One", "Pioneer.One.S01E01.1080p.WEB-DL.x264-TESTE", "series"))
K = {n: prepara.le_chave(n, C) for n in ("radarr", "sonarr", "qbittorrent", "seerr", "bazarr")}
K["jellyfin"] = sqlite3.connect(f"file:{C}/jellyfin/data/jellyfin.db?mode=ro", uri=True).execute("select AccessToken from ApiKeys").fetchone()[0]


def pede(u, corpo=None, h={}, cru=False):
    b = urllib.request.urlopen(urllib.request.Request(u, corpo, h), timeout=60).read()
    return b if cru else (json.loads(b) if b.strip() else None)


def q(c, d=None, cru=False):
    return pede("http://127.0.0.1:8080/api/v2/" + c, urllib.parse.urlencode(d).encode() if d else None, {"Authorization": "Bearer " + K["qbittorrent"]}, cru)


def api(n, porta, c, d=None, v="v3"):
    return pede(f"http://127.0.0.1:{porta}/api/{v}/{c}", json.dumps(d).encode() if d is not None else None, {"X-Api-Key": K[n], "Content-Type": "application/json"})


def espera(f, seg=90):
    for i in range(seg):
        r = f()
        if r: return r, i
        time.sleep(1)
    return None, seg


def arquivo(pasta):
    return [os.path.join(d, n) for d, _, ns in os.walk(f"{D}/biblioteca/{pasta}") for n in ns if n.endswith(".mkv")]


os.umask(2); ruim = 0
img = re.search(r"jellyfin/jellyfin:\S+", open("/opt/dreamstasy/compose.yaml").read())[0]
os.makedirs(f"{D}/downloads/radarr", exist_ok=True); base = f"{D}/downloads/radarr/base"; os.makedirs(base, exist_ok=True)
subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{base}:/s", "--entrypoint", "/usr/lib/jellyfin-ffmpeg/ffmpeg", img, "-v", "error", "-y",
                "-f", "lavfi", "-i", "testsrc=s=1920x1080:r=1:d=1500", "-f", "lavfi", "-i", "sine=f=220:d=1500", "-c:a", "aac", "-c:v", "libx264", "-preset", "ultrafast", "/s/v.mkv"], check=True)
for z in q("torrents/info"): q("torrents/delete", {"hashes": z["hash"], "deleteFiles": "false"}, True)
for n, porta, tipo, titulo, nome, pasta in OBRAS:
    p = f"{D}/downloads/{n}/{nome}"; os.makedirs(p, exist_ok=True); shutil.copy(base + "/v.mkv", f"{p}/{nome}.mkv")
    subprocess.run(["chown", "-R", "dreamstasy:dreamstasy", f"{D}/downloads/{n}"], check=True)
    a = [x for x in api("seerr", 5055, "search?query=" + urllib.parse.quote(titulo), v="v1")["results"] if x["mediaType"] == tipo and titulo in (x.get("title"), x.get("name"))][0]
    if not a.get("mediaInfo"):
        api("seerr", 5055, "request", {"mediaType": tipo, "mediaId": a["id"]} | ({"seasons": [1]} if tipo == "tv" else {}), v="v1")
    r, i = espera(lambda: api(n, porta, {"radarr": "movie", "sonarr": "series"}[n]), 40)
    print(f"{titulo}: pedido na Seerr chegou ao {n}:", bool(r), f"{i}s")
    if n == "sonarr": espera(lambda: api(n, porta, f"episode?seriesId={r[0]['id']}"), 40)
    t = q("torrentcreator/addTask", {"sourcePath": f"/dados/downloads/{n}/{nome}", "format": "v1", "private": "true", "startSeeding": "false"})["taskID"]
    espera(lambda: q("torrentcreator/status?taskID=" + t)[0]["status"] == "Finished")
    b = q("torrentcreator/torrentFile?taskID=" + t, cru=True); x = "xXlimiteXx"
    corpo = b"".join(f'--{x}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{w}\r\n'.encode() for k, w in (("category", n), ("savepath", f"/dados/downloads/{n}")))
    corpo += f'--{x}\r\nContent-Disposition: form-data; name="torrents"; filename="a.torrent"\r\nContent-Type: application/x-bittorrent\r\n\r\n'.encode() + b + f"\r\n--{x}--\r\n".encode()
    pede("http://127.0.0.1:8080/api/v2/torrents/add", corpo, {"Authorization": "Bearer " + K["qbittorrent"], "Content-Type": "multipart/form-data; boundary=" + x}, True)
shutil.rmtree(base)
for n, porta, tipo, titulo, nome, pasta in OBRAS:
    api(n, porta, "command", {"name": "RefreshMonitoredDownloads"})
    g, i = espera(lambda: arquivo(pasta))
    if not g:
        ruim = 1; print(titulo, "NAO IMPORTOU", [(z["trackedDownloadState"], z["statusMessages"]) for z in api(n, porta, "queue")["records"]]); continue
    s = os.stat(g[0]); print(f"{titulo}: na biblioteca em {i}s; mesmo arquivo do download:", s.st_ino == os.stat(f"{D}/downloads/{n}/{nome}/{nome}.mkv").st_ino)
for tipo, titulo in (("Movie", OBRAS[0][3]), ("Series", OBRAS[1][3])):
    j, i = espera(lambda: pede(f"http://127.0.0.1:8096/Items?recursive=true&includeItemTypes={tipo}", h={"Authorization": f'MediaBrowser Token="{K["jellyfin"]}"'})["Items"], 100)
    ruim |= not j; print(f"{titulo}: no Jellyfin:", [z["Name"] for z in j or []], f"{i}s")
time.sleep(5); api("seerr", 5055, "settings/jellyfin/sync", {"start": True}, v="v1")
r, i = espera(lambda: (lambda m: m if len(m) == 2 and all(x["status"] in (4, 5) for x in m) else None)([x["media"] for x in api("seerr", 5055, "request", v="v1")["results"]]), 40)
ruim |= not r; print("Seerr mostra os dois como disponiveis:", bool(r), f"{i}s")
for c, chave in (("movies", "Big Buck Bunny"), ("series", "Pioneer One")):
    r, i = espera(lambda: pede(f"http://127.0.0.1:6767/api/{c}", h={"X-API-KEY": K["bazarr"]})["data"], 30)
    ruim |= not r; print(f"Bazarr ve {chave}:", [(z["title"], "perfil", z["profileId"]) for z in r or []], f"{i}s")
sys.exit(ruim)
