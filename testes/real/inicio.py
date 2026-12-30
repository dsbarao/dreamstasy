"""sudo python3 inicio.py [de-novo]: prova a página inicial com os programas de verdade. Rode depois de pedido.py.
Cria um download com nome errado, confirma o título pela página e confere que o filme entrou na biblioteca."""
import json, os, shutil, sys, time, urllib.error, urllib.request
sys.argv, args = sys.argv[:1], sys.argv[1:]
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
C, D, B = "/opt/dreamstasy/config", "/srv/dreamstasy", "http://127.0.0.1:7777"
S = 'Senha de "teste" $1'
K = {n: prepara.le_chave(n, C) for n in ("radarr", "sonarr", "qbittorrent", "bazarr", "prowlarr", "seerr")}
cookie = ""; ruim = 0


def pag(c, d=None):
    global cookie
    r = urllib.request.Request(B + c, None if d is None else json.dumps(d).encode(), {"Content-Type": "application/json", "X-Dreamstasy": "1", "Cookie": cookie})
    try: x = urllib.request.urlopen(r, timeout=30)
    except urllib.error.HTTPError as e: x = e
    if x.headers.get("Set-Cookie"): cookie = x.headers["Set-Cookie"].split(";")[0]
    return x.status, json.loads(x.read())


def rad(c, d=None, m=None):
    r = urllib.request.Request("http://127.0.0.1:7878/api/v3/" + c, None if d is None else json.dumps(d).encode(), {"X-Api-Key": K["radarr"], "Content-Type": "application/json"}, method=m)
    b = urllib.request.urlopen(r, timeout=60).read(); return json.loads(b) if b.strip() else None


def espera(f, seg=60):
    for i in range(seg):
        if r := f(): return r, i
        time.sleep(1)
    return None, seg


def diz(t, ok, *mais):
    global ruim; ruim |= not ok; print(("ok   " if ok else "RUIM ") + t, *mais, flush=True)


diz("sem entrar, nada", pag("/situacao")[0] == 401); diz("senha errada não entra", pag("/entrar", {"usuario": "pessoa", "senha": "errada"})[0] == 403)
diz("a mesma senha entra", pag("/entrar", {"usuario": "pessoa", "senha": S})[0] == 200)
e, i = espera(lambda: (lambda e: e if e["downloads"] and e["legendas"] and e["disco"] and e["programas"] else None)(pag("/situacao")[1]))
diz("todos os programas acesos", e and all(e["programas"].values()) and len(e["programas"]) == 7, f"{i}s"); diz("espaço livre", e and e["disco"] > 1e9, e["disco"]); diz("tamanho do disco", e and e["disco_total"] and e["disco_total"] > e["disco"], e["disco_total"]); diz("avisa que faltam fontes", e["fontes"] == 0)
diz("downloads", len(e["downloads"].get("lista", [])) >= 2, [(x["nome"][:20], x["situacao"], x["pct"]) for x in e["downloads"].get("lista", [])])
diz("legendas que faltam", e["legendas"].get("total", 0) >= 1, e["legendas"])
t = json.dumps(e); diz("nenhuma chave nem pasta na tela", not any(k in t for k in K.values()) and D not in t and "/dados" not in t)

# download com nome errado: some a ligação com o pedido e o Radarr não reconhece o título
import pedido_torrent
f = rad("movie")[0]; origem = f"{D}/downloads/radarr/Big.Buck.Bunny.2008.1080p.BluRay.x264-TESTE"
if f.get("movieFile"): rad(f"moviefile/{f['movieFile']['id']}", m="DELETE")
for nome, sugere in (("Untitled.Thing.1080p.WEB-DL.x264-TESTE", False), ("Big.Bunny.Buck.1080p.WEB-DL.x264-TESTE", True)):
    p = f"{D}/downloads/radarr/{nome}"; os.makedirs(p, exist_ok=True); shutil.copy(origem + "/" + os.path.basename(origem) + ".mkv", f"{p}/{nome}.mkv")
    with open(f"{p}/{nome}.mkv", "ab") as g: g.write(nome.encode())  # outro arquivo, outro torrent
    os.system(f"chown -R dreamstasy: {D}/downloads/radarr"); pedido_torrent.poe("radarr", nome)
rad("command", {"name": "RefreshMonitoredDownloads"})
r, i = espera(lambda: (lambda l: l if len(l) == 2 else None)({x["nome"][:3]: x for x in pag("/situacao")[1]["parados"]}), 130)
diz("os dois downloads parados aparecem", bool(r), f"{i}s", {k: (v["motivo"], v["opcoes"]) for k, v in (r or {}).items()})
if r:
    diz("só sugere quando o nome é parecido", [[o["nome"] for o in r[k]["opcoes"] if o["tipo"] == "importa"] for k in ("Unt", "Big")] == [[], ["Big Buck Bunny (2008)"]])
    x = r["Big"]; diz("confirma pela página", pag("/importar", {"id": x["id"], "opcao": 0, "nome": "Big Buck Bunny (2008)"})[0] == 200)
    _, i = espera(lambda: any(z["id"] == x["id"] and z["situacao"] == "guardado" for z in pag("/situacao")[1]["parados"]))
    diz("guardado na biblioteca", rad("movie")[0]["hasFile"], f"{i}s")
diz("procurar legendas agora", espera(lambda: pag("/situacao")[1]["legendas"].get("total")) and pag("/procurar", {"a": 1})[0] in ((200, 409) if "de-novo" in args else (200,))); diz("não repete em seguida", pag("/procurar", {"a": 1})[0] == 409)
j = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:6767/api/system/jobs", headers={"X-API-KEY": K["bazarr"]}), timeout=20).read())
diz("o Bazarr recebeu a procura", "missing subtitles" in json.dumps(j), [(z.get("job_name"), z.get("status")) for z in j.get("data", [])][-3:])
sys.exit(ruim)
