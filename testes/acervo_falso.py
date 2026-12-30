"""Um Jellyfin de mentira, com filmes livres, para ver o catálogo: python3 testes/acervo_falso.py [porta]
Usuário: pessoa. Senha: demonstra123. Responde como o Jellyfin 12: exige a chave em tudo, menos nas capas."""
import http.server, json, re, sys, threading, urllib.parse

MIN = 600_000_000
CORES = ("#7a2e4d", "#23627a", "#6b5a1e", "#2c6b45", "#54407f", "#8a4a22")
NOMES = ["Sprite Fright", "Big Buck Bunny", "Sintel", "Tears of Steel", "Cosmos Laundromat", "Agent 327", "Spring", "Elephants Dream", "Hero", "Glass Half", "Coffee Run", "Charge", "Wing It!",
         "Um nome de filme comprido demais para caber numa linha só do cartaz"] + [f"Curta livre {n:02}" for n in range(1, 61)]


def monta():
    it = {}
    for n, nome in enumerate(NOMES):
        i = f"{n + 1:032x}"
        it[i] = {"Id": i, "Name": nome, "Type": "Movie", "ProductionYear": 2006 + n % 18, "RunTimeTicks": (9 + n * 7 % 130) * MIN, "OfficialRating": "L", "CommunityRating": 6.4 + n % 4, "Genres": ["Animação", "Aventura"],
                 "Overview": "Uma história de exemplo, com <b>marcas</b> que devem aparecer como texto. " * 4, "ImageTags": {"Primary": "a"} if n != 9 else {}, "BackdropImageTags": ["b"] if n != 1 else [], "UserData": {"PlaybackPositionTicks": 0, "Played": n == 5}}
    list(it.values())[2]["UserData"]["PlaybackPositionTicks"] = 4 * MIN
    for k, (nome, temps) in enumerate((("Pioneer One", 2), ("Caminandes", 1))):
        s = f"{0xa00 + k:032x}"; it[s] = {"Id": s, "Name": nome, "Type": "Series", "ProductionYear": 2010 + k, "Overview": "Uma série livre.", "ImageTags": {"Primary": "a"}, "BackdropImageTags": ["b"], "Genres": ["Drama"], "UserData": {"UnplayedItemCount": 9 - k, "Played": False}}
        for t in range(1, temps + 1):
            ti = f"{0xb00 + k * 16 + t:032x}"; it[ti] = {"Id": ti, "Name": f"Temporada {t}", "Type": "Season", "IndexNumber": t, "SeriesId": s, "SeriesName": nome, "SeriesPrimaryImageTag": "a"}
            for e in range(1, 7):
                i = f"{0xc000 + k * 256 + t * 16 + e:032x}"
                it[i] = {"Id": i, "Name": f"Episódio número {e}", "Type": "Episode", "IndexNumber": e, "ParentIndexNumber": t, "SeriesId": s, "SeriesName": nome, "SeasonId": ti, "SeriesPrimaryImageTag": "a", "RunTimeTicks": 31 * MIN, "Overview": "O que acontece neste episódio. " * 6,
                         "ImageTags": {"Primary": "a"}, "LocationType": "Virtual" if t == 2 and e == 6 else "FileSystem", "UserData": {"Played": t == 1 and e < 3, "PlaybackPositionTicks": 12 * MIN if t == 1 and e == 3 and not k else 0}}
    return it


class Falso(http.server.BaseHTTPRequestHandler):
    itens, chaves, pedidos, defeito = monta(), set(), [], {"cod": 0}

    def log_message(self, *a): pass

    def fala(self, cod, d=None, tipo="application/json"):
        b = d if isinstance(d, bytes) else b"" if d is None else json.dumps(d).encode()
        self.send_response(cod)
        for k, v in {"Content-Type": tipo, "Content-Length": str(len(b)), "Access-Control-Allow-Origin": "*"}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization,content-type", "Access-Control-Allow-Methods": "GET,POST"}.items(): self.send_header(k, v)
        self.end_headers()

    def chave(self):
        m = re.search(r'Token="(\w+)"', self.headers.get("Authorization", "")); return m and m[1]

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}"); self.pedidos.append(("POST", self.path, self.chave()))
        if self.path == "/Users/AuthenticateByName":
            if (corpo.get("Username"), corpo.get("Pw")) != ("pessoa", "demonstra123"): return self.fala(401)
            k = f"chave{len(self.chaves)}"; self.chaves.add(k); return self.fala(200, {"AccessToken": k, "User": {"Id": "f" * 32, "Name": "pessoa"}})
        if self.chave() not in self.chaves: return self.fala(401)
        if self.path == "/Sessions/Logout": self.chaves.discard(self.chave())
        self.fala(204)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); p = u.path; I = list(self.itens.values()); self.pedidos.append(("GET", self.path, self.chave()))
        if p == "/System/Info/Public": return self.fala(200, {"Id": "e" * 32, "Version": "12.4.0"})
        if p == "/health": return self.fala(200, {})
        m = re.fullmatch(r"/Items/(\w+)/Images/(\w+)(?:/0)?", p)
        if m:
            x = self.itens[m[1]]; w, h = (300, 450) if m[2] == "Primary" and x["Type"] != "Episode" else (640, 360); n = int(m[1], 16)
            return self.fala(200, (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="{CORES[n % 6]}"/><circle cx="{w * .7}" cy="{h * .35}" r="{h * .22}" fill="{CORES[(n + 2) % 6]}"/>'
                                   f'<path d="M0 {h * .8}L{w * .4} {h * .5}L{w} {h * .9}V{h}H0z" fill="#0006"/></svg>').encode(), "image/svg+xml")
        if p.startswith("/web"): return self.fala(200, b"<h1>Jellyfin de mentira</h1>", "text/html")
        if self.chave() not in self.chaves or q.get("userId") != "f" * 32: return self.fala(401)
        if self.defeito["cod"]: return self.fala(self.defeito["cod"])
        ep = [x for x in I if x["Type"] == "Episode"]
        if p == "/UserItems/Resume": return self.fala(200, {"Items": [x for x in I if x.get("UserData", {}).get("PlaybackPositionTicks")]})
        if p == "/Shows/NextUp":
            r = [next(x for x in ep if x["SeriesId"] == s and not x["UserData"]["Played"]) for s in ({q["seriesId"]} if "seriesId" in q else {x["SeriesId"] for x in ep})]
            return self.fala(200, {"Items": [x for x in r if q.get("enableResumable") != "false" or not x["UserData"]["PlaybackPositionTicks"]]})
        if p == "/Items/Latest": return self.fala(200, [x for x in I if x["Type"] in ("Movie", "Series")][:9] + [x for x in I if x["Type"] == "Series"] + ep[:1])
        if p == "/Items":
            r = [x for x in I if x["Type"] in q["includeItemTypes"].split(",") and q.get("searchTerm", "").lower() in x["Name"].lower()]
            r.sort(key=lambda x: x["Name"] if q["sortBy"] == "SortName" else x["ProductionYear"], reverse=q["sortOrder"] == "Descending"); a = int(q["startIndex"])
            return self.fala(200, {"Items": r[a:a + int(q["limit"])], "TotalRecordCount": len(r)})
        m = re.fullmatch(r"/Shows/(\w+)/(Seasons|Episodes)", p)
        if m: return self.fala(200, {"Items": [x for x in I if x["Type"] == m[2][:-1] and x["SeriesId"] == m[1] and q.get("seasonId") in (None, x.get("SeasonId"))]})
        m = re.fullmatch(r"/Items/(\w+)", p); self.fala(200, self.itens[m[1]]) if m and m[1] in self.itens else self.fala(404)


class Servidor(http.server.ThreadingHTTPServer):
    request_queue_size = 128          # as capas chegam todas juntas


def liga(porta=8096):
    s = Servidor(("127.0.0.1", porta), Falso); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


if __name__ == "__main__":
    liga(int(sys.argv[1]) if len(sys.argv) > 1 else 8096); threading.Event().wait()
