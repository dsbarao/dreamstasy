"""Testa a preparacao e o configurador contra programas simulados.
Os simulados seguem as respostas lidas no codigo das versoes fixadas; o teste real e em maquina limpa."""
import copy, http.server, json, os, re, stat, subprocess, sys, tempfile, threading, unittest, urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "nucleo"))
import prepara

U, S = "pessoa", "senha bem 'longa' \"e\" $HOME ção"
CHAVE_JF = "f" * 8 + "0" * 24


class Simulado(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def fala(self, cod, d=None, **cab):
        b = b"" if d is None else json.dumps(d).encode()
        self.send_response(cod)
        for k, v in cab.items(): self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def faz(self):
        n = int(self.headers.get("Content-Length") or 0); b = self.rfile.read(n).decode()
        forma = "form" in (self.headers.get("Content-Type") or "")
        self.d = dict(urllib.parse.parse_qsl(b, keep_blank_values=True)) if forma else json.loads(b) if b else None
        p = urllib.parse.urlsplit(self.path); self.q = dict(urllib.parse.parse_qsl(p.query)); self.c = p.path
        m = self.server.m; m["pedidos"].append((self.command, self.c))
        if m.get("cai") and self.c.endswith(m["cai"][0]) and m["cai"][1] > 0:
            m["cai"][1] -= 1; return self.fala(503)
        getattr(self, m["tipo"])(m)
    do_GET = do_POST = do_PUT = faz

    def jellyfin(self, m):
        c, k = self.c, (self.command, self.c)
        cab = self.headers.get("Authorization") or ""
        assert cab.startswith("MediaBrowser ") or c == "/System/Info/Public"
        aparelho = (re.search(r'DeviceId="([^"]+)"', cab) or [0, ""])[1]
        dentro = m["passe"].get(aparelho) and f'Token="{m["passe"][aparelho]}"' in cab
        if c == "/System/Info/Public": return self.fala(200, {"StartupWizardCompleted": m["pronto"]})
        if c == "/Users/AuthenticateByName":
            if m["conta"] and m["conta"] == (self.d["Username"], self.d["Pw"]):
                m["passe"][aparelho] = f"tok{len(m['pedidos'])}"  # o login novo cancela o anterior do mesmo aparelho
                return self.fala(200, {"AccessToken": m["passe"][aparelho], "User": {"Policy": {"IsAdministrator": True}}})
            return self.fala(401)
        if c.startswith("/Startup/"):
            if m["pronto"]: return self.fala(401)
            if k == ("GET", "/Startup/User"): m["existe"] = True; return self.fala(200, {"Name": "root"})
            if k == ("POST", "/Startup/User"):
                if not m["existe"]: return self.fala(404)
                if m["conta"]: return self.fala(403)
                m["conta"] = (self.d["Name"], self.d["Password"])
            if c == "/Startup/Complete": m["pronto"] = True
            return self.fala(204)
        if not dentro: return self.fala(401)
        if k == ("GET", "/Library/VirtualFolders"): return self.fala(200, m["bib"])
        if k == ("POST", "/Library/VirtualFolders"): m["bib"].append({"Name": self.q["name"], "Locations": [self.q["paths"]]}); return self.fala(204)
        if k == ("GET", "/Auth/Keys"): return self.fala(200, {"Items": m["chaves"]})
        if k == ("POST", "/Auth/Keys"): m["chaves"].append({"AppName": self.q["app"], "AccessToken": CHAVE_JF}); return self.fala(204)
        self.fala(204 if c in ("/Sessions/Logout", "/Library/Refresh") else 404)

    def arr(self, m):
        if self.c == "/ping": return self.fala(200, {"status": "OK"})
        if self.c == "/login":
            if m["conta"] == (self.d["username"], self.d["password"]): return self.fala(302, Location="/", Set_Cookie="x=1")
            return self.fala(302, Location="/login?returnUrl=&loginFailed=true")
        if self.headers.get("X-Api-Key") != prepara.le_chave(m["nome"], m["config"]): return self.fala(401)
        c = re.sub(r"^/api/v\d", "", self.c)
        if c == "/config/host": return self.fala(200, {"id": 1, "username": "", "password": "", "apiKey": "x"})
        if c == "/config/host/1":
            if self.d["password"] != self.d["passwordConfirmation"]: return self.fala(400)
            m["conta"] = (self.d["username"], self.d["password"]); return self.fala(202, self.d)
        onde, _, resto = c[1:].partition("/")
        if onde not in m["itens"]: return self.fala(404)
        if resto == "schema": return self.fala(200, copy.deepcopy(m["modelos"][onde]))
        if self.command == "GET": return self.fala(200, m["itens"][onde])
        if resto == "test":
            v = {f["name"]: f.get("value") for f in self.d["fields"]}
            if not m["confere"](v): return self.fala(400, [{"propertyName": "ApiKey", "errorMessage": "Unable to connect with " + str(v.get("apiKey"))}])
            return self.fala(200, {})
        if resto: m["itens"][onde] = [self.d if x["id"] == int(resto) else x for x in m["itens"][onde]]
        else: m["itens"][onde].append(self.d | {"id": len(m["itens"][onde]) + 1})
        self.fala(201, self.d)

    def qbit(self, m):
        if self.c == "/": return self.fala(200)
        if self.c == "/api/v2/auth/login": return self.fala(204 if m["conta"] == (self.d["username"], self.d["password"]) else 401)
        if self.headers.get("Authorization") != "Bearer " + prepara.le_chave("qbittorrent", m["config"]): return self.fala(403)
        j = json.loads(self.d["json"]); m["conta"] = (j["web_ui_username"], j["web_ui_password"]); self.fala(200)


def modelo(tipo, *campos):
    return {"implementation": tipo, "name": "", "fields": [{"name": c} for c in campos]}


class Nucleo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.config, self.dados = os.path.join(t.name, "config"), os.path.join(t.name, "dados")
        self.env = os.environ | {"DS_CONFIG": self.config, "DS_DADOS": self.dados, "DS_ESPERA": "0.01", "DS_TENTATIVAS": "3"}
        self.assertEqual(self.roda("prepara.py").returncode, 0)
        k = {n: prepara.le_chave(n, self.config) for n in ("radarr", "prowlarr", "qbittorrent")}
        self.segredos = [*k.values(), CHAVE_JF, S]
        base = {"pedidos": [], "conta": None, "config": self.config}
        host = ("host", "port", "apiKey")
        self.m = {
            "jellyfin": {"tipo": "jellyfin", "pronto": False, "existe": False, "bib": [], "chaves": [], "passe": {}},
            "radarr": {"tipo": "arr", "nome": "radarr", "itens": {"rootfolder": [], "downloadclient": [], "notification": []},
                       "modelos": {"downloadclient": [modelo("QBittorrent", *host, "username", "password", "movieCategory")],
                                   "notification": [modelo("MediaBrowser", *host, "updateLibrary", "notify")]},
                       "confere": lambda v: v["apiKey"] in (k["qbittorrent"], CHAVE_JF)},
            "prowlarr": {"tipo": "arr", "nome": "prowlarr", "itens": {"applications": []},
                         "modelos": {"applications": [modelo("Radarr", "prowlarrUrl", "baseUrl", "apiKey")]},
                         "confere": lambda v: v["apiKey"] == k["radarr"]},
            "qbittorrent": {"tipo": "qbit"}}
        for n, m in self.m.items():
            for a, b in base.items(): m.setdefault(a, copy.copy(b))
            s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Simulado); s.m = m
            threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
            self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
            self.env[f"DS_URL_{n.upper()}"] = f"http://127.0.0.1:{s.server_port}"

    def roda(self, arq, entrada=""):
        r = subprocess.run([sys.executable, os.path.join(RAIZ, "nucleo", arq)], input=entrada, env=self.env, capture_output=True, text=True, timeout=30)
        for x in getattr(self, "segredos", []): self.assertNotIn(x, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def configura(self, u=U, s=S): return self.roda("configura.py", f"{u}\n{s}\n")

    def test_prepara(self):
        antes = {n: prepara.le_chave(n, self.config) for n in ("radarr", "prowlarr", "qbittorrent")}
        self.assertEqual(len(set(antes.values())), 3)
        self.assertEqual(self.roda("prepara.py").returncode, 0)
        self.assertEqual(antes, {n: prepara.le_chave(n, self.config) for n in antes})
        for raiz, _, arqs in os.walk(self.config):
            self.assertEqual(stat.S_IMODE(os.stat(raiz).st_mode) & 0o077 if raiz != self.config else 0, 0, raiz)
            for a in arqs: self.assertEqual(stat.S_IMODE(os.stat(os.path.join(raiz, a)).st_mode), 0o600)

    def test_instala_e_repete(self):
        r = self.configura(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n, m in self.m.items(): self.assertEqual(m["conta"], (U, S), n)
        estado = json.dumps([self.m["radarr"]["itens"], self.m["prowlarr"]["itens"], self.m["jellyfin"]["bib"], self.m["jellyfin"]["chaves"]])
        r = self.configura(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(estado, json.dumps([self.m["radarr"]["itens"], self.m["prowlarr"]["itens"], self.m["jellyfin"]["bib"], self.m["jellyfin"]["chaves"]]))
        self.assertEqual(sum(p == ("PUT", "/api/v3/config/host/1") for p in self.m["radarr"]["pedidos"]), 1)
        self.assertEqual(os.listdir(self.dados + "/biblioteca/filmes"), ["LEIA-ME.txt"])
        self.assertIn(("POST", "/Library/Refresh"), self.m["jellyfin"]["pedidos"])

    def test_outra_senha_nao_troca_nada(self):
        self.configura(); r = self.configura(s="outra senha longa")
        self.assertEqual(r.returncode, 1); self.assertIn("ja existe uma conta", r.stdout)
        self.assertEqual(self.m["radarr"]["conta"], (U, S))

    def test_retoma_depois_de_falhar(self):
        for n, fim in (("jellyfin", "/Startup/Complete"), ("jellyfin", "/Auth/Keys"), ("radarr", "/config/host/1"),
                       ("radarr", "/downloadclient/test"), ("prowlarr", "/applications"), ("qbittorrent", "/setPreferences")):
            with self.subTest(fim):
                self.m[n]["cai"] = [fim, 3]
                r = self.configura(); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("[falhou]", r.stdout)
                self.m[n]["cai"] = None
                self.assertEqual(self.configura().returncode, 0)
                self.assertEqual([len(x) for x in self.m["radarr"]["itens"].values()], [1, 1, 1])
                self.doCleanups(); self.setUp()

    def test_falha_curta_se_resolve(self):
        self.m["radarr"]["cai"] = ["/downloadclient", 2]
        self.assertEqual(self.configura().returncode, 0)

    def test_chave_recusada_nao_aparece(self):
        self.m["radarr"]["confere"] = lambda v: False
        r = self.configura(); self.assertEqual(r.returncode, 1); self.assertIn("Unable to connect", r.stdout); self.assertIn("***", r.stdout)

    def test_aceitar_qualquer_senha_reprova(self):
        class Tudo(tuple):
            __eq__ = lambda *a: True
        self.m["qbittorrent"]["conta"] = Tudo()
        r = self.configura(); self.assertEqual(r.returncode, 1); self.assertIn("aceitou uma senha errada", r.stdout)

    def test_entrada_ruim(self):
        for u, s in ((U, "curta"), ("a", S), ("com espaco", S), (U, " " + S), ("", "")):
            with self.subTest(u): self.assertEqual(self.configura(u, s).returncode, 1)
        self.assertEqual(self.m["jellyfin"]["pedidos"], [])


if __name__ == "__main__":
    unittest.main()
