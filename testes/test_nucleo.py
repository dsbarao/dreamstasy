"""Testa a preparacao e o configurador contra programas simulados.
Os simulados seguem as respostas lidas no codigo das versoes fixadas; o teste real e em maquina limpa."""
import copy, http.server, json, os, re, stat, subprocess, sys, tempfile, threading, unittest, urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "nucleo"))
import prepara

U, S = "pessoa", "senha bem 'longa' \"e\" $HOME ção"
CHAVE_JF = "f" * 8 + "0" * 24
CHAVE_SEERR = "S3err" * 8
CHAVE_JF_SEERR = "e" * 32
ARR = ("radarr", "sonarr", "prowlarr", "qbittorrent", "bazarr")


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
        if f'Token="{CHAVE_JF_SEERR}"' in cab:
            if k == ("GET", "/Users"): return self.fala(200, [{"Name": "outra", "Id": "o1"}, {"Name": (m["conta"] or [""])[0], "Id": "u1"}])
            if k == ("GET", "/Library/VirtualFolders"): return self.fala(200, m["bib"])
            if k == ("GET", "/Auth/Keys"): return self.fala(200, {"Items": m["chaves"]})
            if k == ("POST", "/Users/Password") and self.q["userId"] == "u1":
                m["conta"] = (m["conta"][0], self.d["NewPw"]); m["passe"].clear(); return self.fala(204)
            return self.fala(403)
        if not dentro: return self.fala(401)
        if c == "/System/Configuration":
            if self.command == "POST": m["ajustes"] = self.d; return self.fala(204)
            return self.fala(200, m["ajustes"])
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
        if c == "/config/host": return self.fala(200, {"id": 1, "username": (m["conta"] or [""])[0], "password": "", "apiKey": "x"})
        if c == "/config/host/1":
            if self.d["password"] != self.d["passwordConfirmation"]: return self.fala(400)
            m["conta"] = (self.d["username"], self.d["password"]); return self.fala(202, self.d)
        if c in ("/movie", "/series", "/indexer"): return self.fala(200, [{}] * m.get("tem", 0))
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

    def bazarr(self, m):
        c, d = self.c, self.d or {}
        if c == "/api/system/ping": return self.fala(200, {"status": "OK"})
        if c == "/api/system/account":  # como o real: a senha certa ja conhecida entra mesmo travado, e nao zera a conta
            if m["conta"] == (d["username"], d["password"]): return self.fala(204)
            m["erros"] += 1; return self.fala(429 if m["erros"] > 5 else 403)
        if self.headers.get("X-API-KEY") != prepara.le_chave("bazarr", m["config"]): return self.fala(401)
        if c == "/api/system/status": return self.fala(200, {"data": {"radarr_version": m["versao"], "sonarr_version": m["versao"]}})
        if c == "/api/system/languages/profiles": return self.fala(200, m["perfis"])
        if "settings-auth-username" in d: m["conta"] = (d["settings-auth-username"], d["settings-auth-password"])
        if "languages-profiles" in d: m["perfis"] = json.loads(d["languages-profiles"])
        self.fala(204)

    def inicio(self, m):
        if self.c == "/saude": return self.fala(200, {})
        if self.headers.get("X-Dreamstasy") != "1": return self.fala(404)
        self.fala(200 if (self.d["usuario"], self.d["senha"]) == m["jellyfin"]["conta"] else 403, {})

    def seerr(self, m):
        c, k, d = self.c[len("/api/v1"):], (self.command, self.c[len("/api/v1"):]), self.d
        if c == "/status": return self.fala(200, {})
        if c == "/settings/public": return self.fala(200, {"initialized": m["pronto"], "mediaServerType": 2 if m["conta"] else 4})
        if c == "/auth/jellyfin":
            if (d["username"], d["password"]) != m["jellyfin"]["conta"]: return self.fala(401)
            if m["conta"]: return self.fala(500 if d.get("hostname") else 200, {})
            if not d.get("hostname") or d.get("serverType") != 2: return self.fala(500)
            m["conta"] = m["jellyfin"]["conta"]; return self.fala(200, {})
        if self.headers.get("X-Api-Key") != CHAVE_SEERR or not m["conta"]: return self.fala(403)
        if c == "/settings/jellyfin/library/sync":
            m["libs"] = [{"id": str(i), "type": t, "enabled": False} for i, t in enumerate(("movie", "show"))]; return self.fala(200, m["libs"])
        if c.startswith("/settings/jellyfin/library/"): m["libs"][int(c[-1])]["enabled"] = d["enabled"]; return self.fala(200, {})
        if c == "/settings/initialize": m["pronto"] = True; return self.fala(200, {})
        if c == "/settings/main": return self.fala(200, {"apiKey": CHAVE_SEERR})
        if c == "/request": return self.fala(200, {"pageInfo": {"results": m.get("tem", 0)}})
        nome = c.split("/")[2]
        if c.endswith("/test"):
            if d["apiKey"] != prepara.le_chave(nome, m["config"]): return self.fala(500)
            return self.fala(200, {"profiles": [{"id": 1, "name": "Any"}, {"id": 6, "name": "HD - 720p/1080p"}],
                                   "rootFolders": [{"path": "/dados/biblioteca/" + {"radarr": "filmes", "sonarr": "series"}[nome]}]})
        if self.command == "POST": m[nome].append(d | {"id": len(m[nome])})
        if self.command == "PUT":
            if "id" in d: return self.fala(400)
            m[nome][int(c[-1])] = d | {"id": int(c[-1])}
        self.fala(200, m[nome])

    def qbit(self, m):
        if self.c == "/": return self.fala(200)
        if self.c == "/api/v2/auth/login": return self.fala(204 if m["conta"] == (self.d["username"], self.d["password"]) else 401)
        if self.headers.get("Authorization") != "Bearer " + prepara.le_chave("qbittorrent", m["config"]): return self.fala(403)
        if self.c == "/api/v2/torrents/info": return self.fala(200, [{}] * m.get("tem", 0))
        j = json.loads(self.d["json"]); m["conta"] = (j["web_ui_username"], j["web_ui_password"]); self.fala(200)


def modelo(tipo, *campos):
    return {"implementation": tipo, "name": "", "fields": [{"name": c} for c in campos]}


class Nucleo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.config, self.dados = os.path.join(t.name, "config"), os.path.join(t.name, "dados")
        self.env = os.environ | {"DS_CONFIG": self.config, "DS_DADOS": self.dados, "DS_ESPERA": "0.01", "DS_TENTATIVAS": "3"}
        self.assertEqual(self.roda("prepara.py").returncode, 0)
        k = {n: prepara.le_chave(n, self.config) for n in ARR}
        prepara.grava_novo(self.config + "/seerr/settings.json", json.dumps({"clientId": "x", "main": {"apiKey": CHAVE_SEERR}, "jellyfin": {"apiKey": CHAVE_JF_SEERR}}, indent=1))
        self.segredos = [*k.values(), CHAVE_JF, CHAVE_SEERR, CHAVE_JF_SEERR, S]
        base = {"pedidos": [], "conta": None, "config": self.config}
        host = ("host", "port", "apiKey")
        self.m = {
            "jellyfin": {"tipo": "jellyfin", "pronto": False, "existe": False, "bib": [], "chaves": [], "passe": {}, "ajustes": {"LibraryMonitorDelay": 60, "Outro": "fica"}},
            **{n: {"tipo": "arr", "nome": n, "itens": {"rootfolder": [], "downloadclient": [], "notification": []},
                   "modelos": {"downloadclient": [modelo("QBittorrent", *host, "username", "password", cat)],
                               "notification": [modelo("MediaBrowser", *host, "updateLibrary", "notify")]},
                   "confere": lambda v: v["apiKey"] in (k["qbittorrent"], CHAVE_JF)}
               for n, cat in (("radarr", "movieCategory"), ("sonarr", "tvCategory"))},
            "prowlarr": {"tipo": "arr", "nome": "prowlarr", "itens": {"applications": [], "indexerProxy": [modelo("FlareSolverr", "host", "requestTimeout") | {"id": 1}]},   # quem cria e a pagina inicial
                         "modelos": {"applications": [modelo(n, "prowlarrUrl", "baseUrl", "apiKey") for n in ("Radarr", "Sonarr")]},
                         "confere": lambda v: "host" in v or v["apiKey"] == k[v["baseUrl"][7:13]]},
            "bazarr": {"tipo": "bazarr", "versao": "4.0", "perfis": [], "erros": 0},
            "seerr": {"tipo": "seerr", "pronto": False, "radarr": [], "sonarr": [], "libs": []},
            "qbittorrent": {"tipo": "qbit"}, "inicio": {"tipo": "inicio"}}
        self.m["seerr"]["jellyfin"] = self.m["inicio"]["jellyfin"] = self.m["jellyfin"]
        for n, m in self.m.items():
            for a, b in base.items(): m.setdefault(a, copy.copy(b))
            s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Simulado); s.m = m
            threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
            self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
            self.env[f"DS_URL_{n.upper()}"] = f"http://127.0.0.1:{s.server_port}"

    def roda(self, arq, entrada="", args=()):
        r = subprocess.run([sys.executable, os.path.join(RAIZ, "nucleo", arq), *args], input=entrada, env=self.env, capture_output=True, text=True, timeout=30)
        for x in getattr(self, "segredos", []): self.assertNotIn(x, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def test_flaresolverr_espera_mas_nao_finge(self):
        self.m["prowlarr"]["itens"]["indexerProxy"].clear(); r = self.configura(); self.assertEqual(r.returncode, 1); self.assertIn("[falhou] Prowlarr usa o FlareSolverr", r.stdout)

    def configura(self, u=U, s=S): return self.roda("configura.py", f"{u}\n{s}\n")

    def test_prepara(self):
        antes = {n: prepara.le_chave(n, self.config) for n in ARR}
        self.assertEqual(len(set(antes.values())), 5)
        self.assertEqual(self.roda("prepara.py").returncode, 0)
        self.assertEqual(antes, {n: prepara.le_chave(n, self.config) for n in antes})
        for raiz, _, arqs in os.walk(self.config):
            self.assertEqual(stat.S_IMODE(os.stat(raiz).st_mode) & 0o077 if raiz != self.config else 0, 0, raiz)
            for a in arqs: self.assertEqual(stat.S_IMODE(os.stat(os.path.join(raiz, a)).st_mode), 0o600)

    def test_instala_e_repete(self):
        r = self.configura(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n, m in self.m.items():
            if n != "inicio": self.assertEqual(m["conta"], (U, S), n)
        self.assertEqual(self.m["jellyfin"]["ajustes"], {"LibraryMonitorDelay": 15, "Outro": "fica"})
        fotografa = lambda: json.dumps([[self.m[n]["itens"] for n in ("radarr", "sonarr", "prowlarr")], [self.m["jellyfin"][x] for x in ("bib", "chaves")],
                                        [self.m["seerr"][x] for x in ("radarr", "sonarr", "libs", "pronto")], self.m["bazarr"]["perfis"]])
        estado = fotografa()
        self.assertEqual([x["activeProfileId"] for n in ("radarr", "sonarr") for x in self.m["seerr"][n]], [6, 6])
        r = self.configura(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(estado, fotografa())
        self.assertEqual(sum(p == ("PUT", "/api/v3/config/host/1") for p in self.m["radarr"]["pedidos"]), 1)
        self.assertEqual(sorted(os.listdir(self.dados + "/biblioteca")), ["filmes", "series"])
        for p in ("filmes", "series"): self.assertEqual(os.listdir(f"{self.dados}/biblioteca/{p}"), ["LEIA-ME.txt"])
        self.assertIn(("POST", "/Library/Refresh"), self.m["jellyfin"]["pedidos"])

    def test_outra_senha_nao_troca_nada(self):
        self.configura(); r = self.configura(s="outra senha longa")
        self.assertEqual(r.returncode, 1); self.assertIn("já existe uma conta", r.stdout)
        self.assertEqual(self.m["radarr"]["conta"], (U, S))

    def test_retoma_depois_de_falhar(self):
        for n, fim in (("jellyfin", "/Startup/Complete"), ("jellyfin", "/Auth/Keys"), ("radarr", "/config/host/1"),
                       ("radarr", "/downloadclient/test"), ("prowlarr", "/applications"), ("qbittorrent", "/setPreferences"),
                       ("bazarr", "/system/settings"), ("seerr", "/auth/jellyfin"), ("seerr", "/library/sync"), ("seerr", "/sonarr/test"), ("seerr", "/initialize")):
            with self.subTest(fim):
                self.m[n]["cai"] = [fim, 3]
                r = self.configura(); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("[falhou]", r.stdout)
                self.m[n]["cai"] = None
                self.assertEqual(self.configura().returncode, 0)
                for x in ("radarr", "sonarr"):
                    self.assertEqual([len(y) for y in self.m[x]["itens"].values()], [1, 1, 1]); self.assertEqual(len(self.m["seerr"][x]), 1)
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

    def test_bazarr_desligado_reprova(self):
        self.m["bazarr"]["versao"] = "unknown"
        r = self.configura(); self.assertEqual(r.returncode, 1); self.assertIn("[falhou] Bazarr fala com o Radarr", r.stdout)

    def test_bazarr_travado_por_senhas_erradas(self):
        self.configura(); self.m["bazarr"]["erros"] = 9
        r = self.configura(); self.assertEqual(r.returncode, 0, r.stdout)

    def troca(self, s): return self.roda("configura.py", s + "\n", ["senha"])

    def contas(self): return {self.m[n]["conta"] for n in self.m if n not in ("seerr", "inicio")}

    def test_troca_senha(self):
        nova = 'Outra "senha" $2 é'
        self.assertEqual(self.troca(nova).returncode, 1)  # antes de instalar
        self.configura(); antes = [self.m[n]["itens"] for n in ("radarr", "sonarr", "prowlarr")]; antes = json.dumps(antes)
        r = self.troca(nova); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.contas(), {(U, nova)}); self.assertEqual(r.stdout.count("senha certa entra"), 8)
        for x in (*self.segredos, nova): self.assertNotIn(x, r.stdout + r.stderr)
        self.assertEqual(antes, json.dumps([self.m[n]["itens"] for n in ("radarr", "sonarr", "prowlarr")]))
        self.assertEqual(self.configura(s=nova).returncode, 0); self.assertEqual(self.configura().returncode, 1)
        self.assertEqual(self.troca("curta").returncode, 1); self.assertEqual(self.contas(), {(U, nova)})

    def test_troca_interrompida_se_completa(self):
        self.configura()
        for n, fim in (("jellyfin", "/Users/Password"), ("sonarr", "/config/host/1"), ("qbittorrent", "/setPreferences"), ("bazarr", "/system/settings")):
            with self.subTest(n):
                nova = f"nova senha do {n}"; self.m[n]["cai"] = [fim, 3]
                self.assertEqual(self.troca(nova).returncode, 1); self.m[n]["cai"] = None
                r = self.troca(nova); self.assertEqual(r.returncode, 0, r.stdout); self.assertEqual(self.contas(), {(U, nova)})

    def test_escolhas_da_pessoa_ficam(self):
        self.configura(); self.m["seerr"]["radarr"][0]["activeProfileId"] = 1; self.m["bazarr"]["perfis"][0]["name"] = "Meu"
        self.assertEqual(self.configura().returncode, 0)
        self.assertEqual((self.m["seerr"]["radarr"][0]["activeProfileId"], self.m["bazarr"]["perfis"][0]["name"]), (1, "Meu"))

    def test_confere_sem_alterar_nada(self):
        self.assertEqual(self.roda("configura.py", args=["conta"]).returncode, 1)  # antes de instalar
        self.configura()
        for n, q in (("radarr", 3), ("sonarr", 2), ("prowlarr", 1), ("qbittorrent", 4), ("seerr", 5)): self.m[n]["tem"] = q
        self.m["seerr"]["radarr"][0]["activeProfileId"] = 1; self.m["sonarr"]["itens"]["notification"].clear()  # escolhas da pessoa
        r = self.roda("configura.py", args=["conta"]); self.assertEqual(r.returncode, 0, r.stderr); antes = r.stdout
        self.assertEqual(json.loads(antes), {"filmes": 3, "séries": 2, "fontes de busca": 1, "downloads": 4, "contas": 2, "bibliotecas": 2, "pedidos": 5})
        for m in self.m.values(): m["pedidos"].clear()
        r = self.roda("configura.py", antes, ["confere"]); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("[ok] Nada sumiu", r.stdout)
        self.assertEqual([p for m in self.m.values() for p in m["pedidos"] if p[0] != "GET" and not p[1].endswith("/test")], [])
        self.assertEqual(self.roda("configura.py", args=["confere"]).returncode, 0)  # copia sem contagem
        self.m["radarr"]["tem"] = 1; r = self.roda("configura.py", antes, ["confere"]); self.assertEqual(r.returncode, 1); self.assertIn("sumiu: filmes (3 antes, 1 agora)", r.stdout)
        self.m["radarr"]["tem"] = 3; self.m["bazarr"]["versao"] = "unknown"; self.assertEqual(self.roda("configura.py", antes, ["confere"]).returncode, 1)

    def test_entrada_ruim(self):
        for u, s in ((U, "curta"), ("a", S), ("com espaco", S), (U, " " + S), ("", "")):
            with self.subTest(u): self.assertEqual(self.configura(u, s).returncode, 1)
        self.assertEqual(self.m["jellyfin"]["pedidos"], [])


if __name__ == "__main__":
    unittest.main()
