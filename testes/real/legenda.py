"""Uma legenda real: filmes em domínio público, com vídeo gerado aqui (depois de pedido.py). O Bazarr procura e baixa sozinho."""
import glob, json, os, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
C, D = "/opt/dreamstasy/config", "/srv/dreamstasy/biblioteca/filmes"
K = {n: prepara.le_chave(n, C) for n in ("radarr", "bazarr")}
FILMES = ((10331, "Night.of.the.Living.Dead.1968.1080p.BluRay.x264-TESTE"), (4808, "Charade.1963.1080p.BluRay.x264-TESTE"), (653, "Nosferatu.1922.1080p.BluRay.x264-TESTE"))


def api(base, chave, metodo="GET", d=None):
    r = urllib.request.Request("http://127.0.0.1:" + base, json.dumps(d).encode() if d is not None else None, {"X-Api-Key": K[chave], "Content-Type": "application/json"}, method=metodo)
    b = urllib.request.urlopen(r, timeout=120).read()
    return json.loads(b) if b.strip() else None


def sites():
    """Uma versão antiga do Bazarr apaga os sites que não conhece: aqui voltam os da instalação."""
    d = [("settings-general-enabled_providers", p) for p in ("subvault", "tvsubtitles", "animetosho_net", "tsukihime", "subtitlecat")]
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:6767/api/system/settings", urllib.parse.urlencode(d).encode(), {"X-Api-Key": K["bazarr"]}), timeout=60).read()


sites()
video = glob.glob(D + "/Big Buck Bunny*/*.mkv")[0]
perfil = api("7878/api/v3/movie", "radarr")[0]["qualityProfileId"]
tem = {m["tmdbId"]: m for m in api("7878/api/v3/movie", "radarr")}
for t, nome in FILMES:
    if t in tem: continue
    m = api(f"7878/api/v3/movie/lookup/tmdb?tmdbId={t}", "radarr")
    m.update(qualityProfileId=perfil, rootFolderPath="/dados/biblioteca/filmes", monitored=False, addOptions={"searchForMovie": False})
    m = api("7878/api/v3/movie", "radarr", "POST", m); p = D + "/" + os.path.basename(m["path"])
    os.makedirs(p, exist_ok=True); shutil.copy(video, f"{p}/{nome}.mkv"); subprocess.run(["chown", "-R", "dreamstasy:dreamstasy", p], check=True)
    api("7878/api/v3/command", "radarr", "POST", {"name": "RescanMovie", "movieId": m["id"]}); tem[t] = m
ids = {tem[t]["id"] for t, _ in FILMES}
for i in range(40):
    b = [x for x in api("6767/api/movies?start=0&length=-1", "bazarr")["data"] if x["radarrId"] in ids]
    if len(b) == len(ids): break
    time.sleep(2)
print("no Bazarr:", [(x["title"], x["profileId"], [s["code2"] for s in x["missing_subtitles"]]) for x in b])
for x in b:
    try: api(f"6767/api/movies?radarrid={x['radarrId']}&action=search-missing", "bazarr", "PATCH")
    except urllib.error.HTTPError as e: print("procura:", e.code)
achou = []
for i in range(30):
    achou = glob.glob(D + "/*/*.srt") + glob.glob(D + "/*/*.ass")
    if any(".pt" in a.lower() for a in achou): break
    time.sleep(2)
for a in achou: print("legenda:", a[len(D) + 1:], os.path.getsize(a), "bytes")
print("sites:", [(p["name"], p["status"]) for p in api("6767/api/providers", "bazarr")["data"]])
sys.exit(not achou)
