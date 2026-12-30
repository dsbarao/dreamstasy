"""O que a pessoa apaga no Radarr ou no Sonarr sai do qBittorrent; o resto fica. Depois de pedido.py."""
import json, os, sys, time, urllib.request
sys.path[:0] = ["/opt/dreamstasy/nucleo", os.path.dirname(os.path.abspath(__file__))]
import prepara, pedido_torrent as pt
C, D = "/opt/dreamstasy/config", "/srv/dreamstasy"


def api(n, c, d=None, metodo=None):
    porta = {"radarr": 7878, "sonarr": 8989}[n]
    r = urllib.request.Request(f"http://127.0.0.1:{porta}/api/v3/{c}", json.dumps(d).encode() if d is not None else None,
                               {"X-Api-Key": prepara.le_chave(n, C), "Content-Type": "application/json"}, method=metodo)
    b = urllib.request.urlopen(r, timeout=60).read()
    return json.loads(b) if b.strip() else None


def espera(f, seg):
    ini = time.time()
    while time.time() - ini < seg:
        if f(): return f"{time.time() - ini:.0f}s"
        time.sleep(2)
    return None


tem = lambda: {(t["category"], t["name"]) for t in pt.q("torrents/info")}
ruim = 0
def prova(t, r):
    global ruim
    ruim |= not r; print(("ok   " if r else "RUIM ") + t, r if isinstance(r, str) else "", flush=True)


os.umask(2); p = f"{D}/downloads/minha/meu"; os.makedirs(p, exist_ok=True); open(p + "/meu.mkv", "wb").write(os.urandom(200000))
os.system(f"chown -R dreamstasy:dreamstasy {D}/downloads/minha")
if ("minha", "meu") not in tem(): pt.poe("minha", "meu")
conhece = lambda: len(json.load(open(C + "/inicio/conhecidos.json"))) if os.path.exists(C + "/inicio/conhecidos.json") else 0
prova("a página inicial aprendeu de que título é cada download", espera(lambda: conhece() >= 2, 130))
prova("o que for apagado não será procurado de novo", api("radarr", "config/mediamanagement")["autoUnmonitorPreviouslyDownloadedMovies"] and api("sonarr", "config/mediamanagement")["autoUnmonitorPreviouslyDownloadedEpisodes"])
antes = tem(); time.sleep(130)
prova("sem apagar nada, nada sai", tem() == antes and {c for c, _ in antes} == {"radarr", "sonarr", "minha"})
api("radarr", f"movie/{api('radarr', 'movie')[0]['id']}?deleteFiles=true", metodo="DELETE")                       # o filme inteiro
s = api("sonarr", "series")[0]["id"]; api("sonarr", f"episodefile/{api('sonarr', f'episodefile?seriesId={s}')[0]['id']}", metodo="DELETE")  # so o video do episodio
prova("filme e episódio apagados saíram do qBittorrent", espera(lambda: not {"radarr", "sonarr"} & {c for c, _ in tem()}, 200))
prova("os arquivos deles também saíram do disco", not [n for c in ("radarr", "sonarr") for _, _, ns in os.walk(f"{D}/downloads/{c}") for n in ns if n.endswith(".mkv")])
prova("o que a pessoa pôs à mão ficou", ("minha", "meu") in tem() and os.path.exists(p + "/meu.mkv"))
sys.exit(ruim)
