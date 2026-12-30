"""sudo python3 novidade.py: aviso de versão nova, download dela e o que foi dispensado (depois de pedido.py, com a 0.6 ou mais nova instalada).
Uma versão 0.99 de mentira é servida aqui mesmo; nada sai desta máquina."""
import http.server, io, json, os, shutil, subprocess, sys, tarfile, threading, time, urllib.error, urllib.request
CASA, B, S = "/opt/dreamstasy", "http://127.0.0.1:7777", 'Senha de "teste" $1'
cookie = ""; ruim = 0; onde = "http://%s:8123" % subprocess.run("hostname -I", shell=True, capture_output=True, text=True).stdout.split()[0]
serve = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        b = serve.get(s.path); s.send_response(200 if b else 404); s.send_header("Content-Length", str(len(b or b""))); s.end_headers(); s.wfile.write(b or b"")
    def log_message(s, *a): pass


def pag(c, d=None):
    global cookie
    r = urllib.request.Request(B + c, None if d is None else json.dumps(d).encode(), {"Content-Type": "application/json", "X-Dreamstasy": "1", "Cookie": cookie})
    try: x = urllib.request.urlopen(r, timeout=60)
    except urllib.error.HTTPError as e: x = e
    if x.headers.get("Set-Cookie"): cookie = x.headers["Set-Cookie"].split(";")[0]
    return x.status, json.loads(x.read())


def espera(f, seg=90):
    for i in range(seg):
        try:
            if r := f(): return r
        except (OSError, KeyError, TypeError, AttributeError): pass
        time.sleep(1)


def diz(t, ok, *mais):
    global ruim; ruim |= not ok; print(("ok   " if ok else "RUIM ") + t, *mais, flush=True)


def atualiza(fonte=True):
    r = subprocess.run(["bash", CASA + "/instalar.sh", "--atualizar"], env=os.environ | ({"DREAMSTASY_FONTE": onde} if fonte else {}), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def pacote(versao):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for n in ("instalar.sh", "compose.yaml", "nucleo", "pagina", "versao"): t.add(f"{CASA}/{n}", f"dreamstasy-{versao}/{n}", filter=lambda i: None if "__pycache__" in i.name or i.name.endswith(("/versao", "novidades.json")) else i)
        for n, x in (("versao", versao + "\n"), ("pagina/novidades.json", novo)):
            i = tarfile.TarInfo(f"dreamstasy-{versao}/{n}"); i.size = len(x.encode()); i.mode = 0o644; t.addfile(i, io.BytesIO(x.encode()))
    return b.getvalue()


novo = json.dumps({"projeto": "", "versao": "0.99", "novidades": ["Novidade de teste"]}, indent=2)
threading.Thread(target=http.server.ThreadingHTTPServer(("0.0.0.0", 8123), H).serve_forever, daemon=True).start()
tem = open(CASA + "/versao").read().strip(); entra = lambda: pag("/entrar", {"usuario": "pessoa", "senha": S})[0] == 200
entra(); l = espera(lambda: pag("/situacao")[1]["legendas"]); serie = next((x for x in l["lista"] if x.get("de")), l["lista"][0]); diz("progresso por série", serie.get("de", 1) >= 1, serie)  # se o Bazarr ja achou a da serie, vale o filme
diz("dispensa", pag("/dispensar", {"id": serie["id"], "sim": True})[0] == 200 and pag("/situacao")[1]["legendas"]["dispensados"] == [{"id": serie["id"], "nome": serie["nome"]}])
t = atualiza(False)[1]; diz("sem endereço, explica; com ele, olha no projeto", "não sabe onde buscar" in t or "mais nova" in t, t[-90:]); c, t = atualiza(); diz("sem arquivo no site, explica", c == 1 and "não consegui ver" in t, t[-90:])
serve["/novidades.json"] = json.dumps({"projeto": "", "versao": tem, "novidades": []}, indent=2).encode(); c, t = atualiza(); diz("já na mais nova", c == 0 and "mais nova" in t, t)
serve["/novidades.json"] = novo.encode(); bom = pacote("0.99")
for nome, b in (("sem pacote", None), ("pacote cortado", bom[:5000]), ("pacote de outra versão", pacote("0.98"))):
    serve["/v0.99.tar.gz"] = b; c, t = atualiza(); diz(nome + ": recusa sem alterar", c == 1 and "Nada foi alterado" in t and open(CASA + "/versao").read().strip() == tem and not os.path.exists(CASA + "/nova"), t[-70:])
serve["/v0.99.tar.gz"] = bom
f = open(CASA + "/compose.yaml").read(); open(CASA + "/compose.yaml", "w").write(f.replace("    command: [python, /nucleo/inicio.py]\n", f"    command: [python, /nucleo/inicio.py]\n    environment: {{DS_CONFIG: /config, DS_FONTE: '{onde}'}}\n", 1))
subprocess.run(["docker", "compose", "--project-directory", CASA, "--env-file", CASA + "/ajustes.env", "-f", CASA + "/compose.yaml", "up", "-d", "inicio"], capture_output=True, check=True)
espera(entra); v = espera(lambda: pag("/situacao")[1]["versao"]["nova"]); diz("a página avisa", v == {"versao": "0.99", "novidades": ["Novidade de teste"]}, v)
i = time.time(); c, t = atualiza(); diz("baixa e atualiza sozinho", c == 0 and open(CASA + "/versao").read().strip() == "0.99" and not os.path.exists(CASA + "/nova"), f"{time.time() - i:.0f}s", t.splitlines()[0], "|", t.splitlines()[-1])
espera(entra); s = espera(lambda: (lambda e: e if e["legendas"] and e["versao"] else None)(pag("/situacao")[1])); diz("dispensado continua dispensado", [x["id"] for x in s["legendas"]["dispensados"]] == [serie["id"]]); diz("aviso some", s["versao"] == {"atual": "0.99", "nova": None}, s["versao"])
diz("volta para a lista", pag("/dispensar", {"id": serie["id"], "sim": False})[0] == 200 and not pag("/situacao")[1]["legendas"]["dispensados"])
sys.exit(ruim)
