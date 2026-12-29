"""Legendas conferidas com voz de verdade, IA e devolução ao Bazarr (depois de pedido.py). Uso: sudo python3 som.py PASSO [filme.mp4]
Precisa de um filme livre com falas em inglês e sem legenda por dentro; o usado é A Noite dos Mortos-Vivos (domínio público), do archive.org.
  poe FILME   corta 12 minutos e entrega ao Radarr, sem legenda
  outra       troca o vídeo do Pioneer One por esse: a legenda do site passa a ser "de outra versão" e tem de ser devolvida
  atrasa      faz da legenda da IA uma "brasileira" 6,5 s atrasada: tem de ser corrigida. A da IA sai se todos os trechos baterem
  ve          mostra como está"""
import glob, json, os, re, shutil, subprocess, sys, time, urllib.request
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
C, D = "/opt/dreamstasy/config", "/srv/dreamstasy/biblioteca"
K = {n: prepara.le_chave(n, C) for n in ("radarr", "bazarr")}


def api(base, chave, metodo="GET", d=None):
    r = urllib.request.Request("http://127.0.0.1:" + base, json.dumps(d).encode() if d is not None else None, {"X-Api-Key": K[chave], "Content-Type": "application/json"}, method=metodo)
    b = urllib.request.urlopen(r, timeout=120).read()
    return json.loads(b) if b.strip() else None


def ffmpeg(*a):
    img = re.search(r"linuxserver/bazarr:\S+", open("/opt/dreamstasy/compose.yaml").read())[0]
    subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", "/root/som:/s", "--entrypoint", "/usr/bin/ffmpeg", img, "-nostdin", "-v", "error", "-y", *a], check=True)


def entrega(de, para):
    shutil.copy(de, para + ".novo"); os.replace(para + ".novo", para); subprocess.run(["chown", "-R", "dreamstasy:dreamstasy", os.path.dirname(para)], check=True)


filme = lambda: glob.glob(D + "/filmes/Night of the Living Dead*")[0]
segundos = lambda s: [int(a) * 3600 + int(b) * 60 + int(c) + int(d) / 1000 for a, b, c, d in re.findall(r"(\d+):(\d+):(\d+),(\d+) -->", open(s, encoding="utf-8").read())]
passo = sys.argv[1]
if passo == "poe":
    os.makedirs("/root/som", exist_ok=True); shutil.copy(sys.argv[2], "/root/som/f.mp4")
    ffmpeg("-ss", "1500", "-t", "720", "-i", "/s/f.mp4", "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-metadata:s:a:0", "language=eng", "/s/v.mkv")
    m = api("7878/api/v3/movie/lookup/tmdb?tmdbId=10331", "radarr")
    m.update(qualityProfileId=api("7878/api/v3/movie", "radarr")[0]["qualityProfileId"], rootFolderPath="/dados/biblioteca/filmes", monitored=False, addOptions={"searchForMovie": False})
    m = api("7878/api/v3/movie", "radarr", "POST", m); p = D + "/filmes/" + os.path.basename(m["path"]); os.makedirs(p, exist_ok=True)
    entrega("/root/som/v.mkv", p + "/Night.of.the.Living.Dead.1968.1080p.BluRay.x264-TESTE.mkv"); api("7878/api/v3/command", "radarr", "POST", {"name": "RescanMovie", "movieId": m["id"]})
elif passo == "outra":
    entrega("/root/som/v.mkv", glob.glob(D + "/series/Pioneer One*/**/*.mkv", recursive=True)[0])
elif passo == "atrasa":
    ia = glob.glob(filme() + "/*TRADUZIDA*.srt")[0]; t = open(ia, encoding="utf-8").read(); certo = segundos(ia)
    f = lambda m: "%02d:%02d:%02d,%03d" % ((x := int(m[1]) * 3600000 + int(m[2]) * 60000 + int(m[3]) * 1000 + int(m[4]) + 6500) // 3600000, x // 60000 % 60, x // 1000 % 60, x % 1000)
    s = glob.glob(filme() + "/*.mkv")[0][:-4] + ".pt-BR.srt"; open(s, "w", encoding="utf-8").write(re.sub(r"(\d+):(\d+):(\d+),(\d+)", f, t)); subprocess.run(["chown", "dreamstasy:dreamstasy", s], check=True)
    print("atraso posto: %.2f s" % (segundos(s)[5] - certo[5]))
    for _ in range(45):
        time.sleep(3)
        if abs(segundos(s)[5] - certo[5]) < 3: time.sleep(4); break
    n = segundos(s); print("atraso depois: %.2f s" % (sorted(a - b for a, b in zip(n, certo))[len(n) // 2]), "| a da IA saiu:", not os.path.exists(ia))
print(open(C + "/legendas/tela.json").read())
for s in sorted(glob.glob(D + "/**/*.srt", recursive=True)): print(os.path.relpath(s, D), os.path.getsize(s))
