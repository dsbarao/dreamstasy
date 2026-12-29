"""Uma fonte de mentira protegida como o Cloudflare faz: sem o cookie que so um navegador consegue, ela recusa. Nenhum site de verdade e usado.
Prova: o Prowlarr aceita a fonte, a etiqueta entra sozinha, a busca passa pelo FlareSolverr e, sem a etiqueta, nao passa."""
import json, re, subprocess, sys, time, urllib.error, urllib.request
sys.path.insert(0, "/opt/dreamstasy/nucleo"); import prepara
K, NOME = prepara.le_chave("prowlarr", "/opt/dreamstasy/config"), "Fonte de mentira"
SITE = r'''
import http.server
class H(http.server.BaseHTTPRequestHandler):
    def version_string(s): return "cloudflare"
    def do_GET(s):
        ua = s.headers.get("User-Agent", ""); ok = "cf_clearance=sim" in s.headers.get("Cookie", "") and "Chrome" in ua
        print("PASSOU" if ok else "BARROU", s.path.split("?")[0], "navegador" if "Chrome" in ua else "programa", flush=True)
        if not ok: b, t = b"<html><head><title>Just a moment...</title></head><body><script>setTimeout(()=>{document.cookie='cf_clearance=sim;path=/';location.reload()},2000)</script></body></html>", "text/html"
        elif "t=caps" in s.path: b, t = b'<?xml version="1.0"?><caps><server title="x"/><limits max="100" default="50"/><searching><search available="yes" supportedParams="q"/><tv-search available="yes" supportedParams="q"/><movie-search available="yes" supportedParams="q"/></searching><categories><category id="2000" name="Movies"/><category id="5000" name="TV"/></categories></caps>', "application/xml"
        else: b, t = b'<?xml version="1.0"?><rss version="2.0" xmlns:torznab="http://torznab.com/schemas/2015/feed"><channel><item><title>Big.Buck.Bunny.2008.1080p.TESTE</title><guid>http://site/1</guid><link>http://site/1.torrent</link><pubDate>Mon, 01 Dec 2025 10:00:00 +0000</pubDate><size>1000000</size><enclosure url="http://site/1.torrent" length="1000000" type="application/x-bittorrent"/><torznab:attr name="category" value="2000"/><torznab:attr name="seeders" value="5"/><torznab:attr name="peers" value="6"/></item></channel></rss>', "application/xml"
        if ok and "cat=5000" in s.path: b = b.replace(b"Big.Buck.Bunny.2008.1080p.TESTE", b"Pioneer.One.S01E01.1080p.TESTE").replace(b'"category" value="2000"', b'"category" value="5000"')
        s.send_response(200 if ok else 403); s.send_header("Content-Type", t); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a): pass
http.server.ThreadingHTTPServer(("", 80), H).serve_forever()
'''


def api(c, m="GET", d=None):
    r = urllib.request.Request("http://127.0.0.1:9696/api/v1/" + c, json.dumps(d).encode() if d is not None else None, {"X-Api-Key": K, "Content-Type": "application/json"}, method=m)
    try:
        b = urllib.request.urlopen(r, timeout=180).read()
    except urllib.error.HTTPError as e:
        return {"erro": e.code, "diz": e.read().decode()[:400]}
    return json.loads(b) if b.strip() else None


def docker(*a): return subprocess.run(["docker", *a], capture_output=True, text=True)
def site():
    l = docker("logs", "site-de-mentira").stdout.split("\n"); return {k: sum(x.startswith(k) for x in l) for k in ("BARROU", "PASSOU")}
def busca():
    r = api(f"search?query=bunny{time.time():.0f}&indexerIds={i}&type=search"); return [x["title"] for x in r] if isinstance(r, list) else r


img = re.search(r"python:\S+", open("/opt/dreamstasy/compose.yaml").read())[0]
docker("rm", "-f", "site-de-mentira"); print(docker("run", "-d", "--name", "site-de-mentira", "--network", "dreamstasy_busca", img, "python", "-c", SITE).stderr[:300], end="")
try:
    etiqueta = next(t["id"] for t in api("tag") if t["label"] == "flaresolverr"); print("ligado no Prowlarr:", [(x["name"], x["tags"] == [etiqueta]) for x in api("indexerProxy")])
    for x in api("indexer"):
        if x["name"] == NOME: api(f"indexer/{x['id']}", "DELETE")
    f = next(x for x in api("indexer/schema") if x["implementation"] == "Torznab" and x["name"] == "Generic Torznab")
    for c in f["fields"]:
        if c["name"] == "baseUrl": c["value"] = "http://site-de-mentira"
    f.update(name=NOME, enable=True, appProfileId=1, priority=25, tags=[]); t0 = time.time(); r = api("indexer", "POST", f); i = r.get("id")
    print("fonte aceita:", bool(i), "em %.0f s" % (time.time() - t0), "" if i else r, site())
    if i:
        for n in range(40):
            if etiqueta in api(f"indexer/{i}")["tags"]: break
            time.sleep(1)
        time.sleep(45); R = prepara.le_chave("radarr", "/opt/dreamstasy/config"); r = urllib.request.Request("http://127.0.0.1:7878/api/v3/indexer", headers={"X-Api-Key": R})
        S = urllib.request.Request("http://127.0.0.1:8989/api/v3/indexer", headers={"X-Api-Key": prepara.le_chave("sonarr", "/opt/dreamstasy/config")})
        print("chegou ao Sonarr:", [x["name"] for x in json.load(urllib.request.urlopen(S))])
        print("chegou ao Radarr:", [x["name"] for x in json.load(urllib.request.urlopen(r))], "| de castigo:", [x["indexerId"] for x in api("indexerstatus")])
        print("etiqueta entrou sozinha:", etiqueta in api(f"indexer/{i}")["tags"], f"{n} s"); print("busca:", busca(), site())
        docker("restart", "dreamstasy-prowlarr-1"); time.sleep(15); api("indexer/bulk", "PUT", {"ids": [i], "tags": [etiqueta], "applyTags": "remove"})
        time.sleep(20); print("tirei a etiqueta e ela ficou fora:", api(f"indexer/{i}")["tags"] == []); print("busca sem etiqueta (tem de falhar):", busca(), site()); api(f"indexer/{i}", "DELETE")
finally:
    docker("rm", "-f", "site-de-mentira")
print(docker("stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", "dreamstasy-flaresolverr-1").stdout, end="")
