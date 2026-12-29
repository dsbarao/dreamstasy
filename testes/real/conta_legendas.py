"""sudo python3 conta_legendas.py: a conta opcional do OpenSubtitles, pela página inicial e com o Bazarr de verdade (depois de pedido.py).
Usa uma conta inventada, que o site precisa recusar."""
import json, secrets, subprocess, sys, time, urllib.error, urllib.request
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
B, S = "http://127.0.0.1:7777", 'Senha de "teste" $1'
cookie = ""; ruim = 0


def pag(c, d=None):
    global cookie
    r = urllib.request.Request(B + c, None if d is None else json.dumps(d).encode(), {"Content-Type": "application/json", "X-Dreamstasy": "1", "Cookie": cookie})
    try: x = urllib.request.urlopen(r, timeout=60)
    except urllib.error.HTTPError as e: x = e
    if x.headers.get("Set-Cookie"): cookie = x.headers["Set-Cookie"].split(";")[0]
    return x.status, json.loads(x.read())


def ajustes():
    r = urllib.request.Request("http://127.0.0.1:6767/api/system/settings", headers={"X-API-KEY": prepara.le_chave("bazarr", "/opt/dreamstasy/config")})
    d = json.loads(urllib.request.urlopen(r, timeout=30).read()); return d["general"]["enabled_providers"], d["opensubtitlescom"]["username"], d["opensubtitlescom"]["password"]


def espera(quais, seg=100):
    v = "?"
    for i in range(seg):
        v = (pag("/situacao")[1]["legendas"] or {}).get("conta", "?")
        if v in quais: break
        time.sleep(1)
    return v, i


def diz(t, ok, *mais):
    global ruim; ruim |= not ok; print(("ok   " if ok else "RUIM ") + t, *mais, flush=True)


pag("/entrar", {"usuario": "pessoa", "senha": S}); antes = ajustes()[0]; diz("começa sem conta", espera([None])[0] is None, antes)
u, p = "nao-existe-" + secrets.token_hex(6), 'aç "' + secrets.token_hex(8)
diz("aceita guardar", pag("/conta", {"usuario": u, "senha": p})[0] == 200); diz("mostra que está conferindo", espera(["conferindo"], 3)[0] == "conferindo")
v, i = espera(["recusada", "ligada", "fora", "limite"]); diz("o site recusou a conta inventada", v == "recusada", v, f"{i}s")
diz("guardada certa e os outros sites ficaram", ajustes() == (antes + ["opensubtitlescom"], u, p)); diz("nada da conta na tela", not any(x in json.dumps(pag("/situacao")[1], ensure_ascii=False) for x in (u, p)))
c, r = pag("/conta", {"usuario": u, "senha": "01234567"}); diz("senha só de números: guarda certa ou avisa", (c == 200 and ajustes()[2] == "01234567") or (c == 400 and ajustes()[1] == ""), c, r)
if c == 200: espera(["recusada", "ligada", "fora", "limite"])
diz("desliga", pag("/conta", {"desligar": True})[0] == 200 and ajustes() == (antes, "", "")); diz("volta a ficar sem conta", espera([None], 40)[0] is None)
logs = subprocess.run("docker logs dreamstasy-bazarr-1 2>&1; docker logs dreamstasy-inicio-1 2>&1; cat /opt/dreamstasy/config/bazarr/log/*", shell=True, capture_output=True, text=True, errors="replace").stdout
diz("senha fora dos registros", p not in logs and p[4:] not in logs, len(logs)); print(*[l[:220] for l in logs.splitlines() if "opensub" in l.lower()][-4:], sep="\n")
sys.exit(ruim)
