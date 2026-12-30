import http.client, json, os, re, socket, subprocess, sys, tempfile, time, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ + "/testes")
import demo_inicio as demo
import prepara
from demo_inicio import parado

U, S = "pessoa", "demonstra123"


class Inicio(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.m = demo.Mundo(demo.prepara_config(t.name)); env = self.m.liga()
        for x in self.m.servidores: self.addCleanup(x.server_close); self.addCleanup(x.shutdown)
        os.environ["DS_LENTO"] = "0.3"
        with socket.socket() as x:
            x.bind(("127.0.0.1", 0)); self.porta = x.getsockname()[1]
        self.env = os.environ | env | {"DS_PORTA_INICIO": str(self.porta), "DS_RITMO": "0.03"}; self.cookie = ""; self.liga(); self.addCleanup(self.fecha)

    def liga(self):
        self.p = subprocess.Popen([sys.executable, "-B", RAIZ + "/nucleo/inicio.py"], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.espera(lambda: self.pede("/saude")[0] == 200)

    def religa(self): self.fecha(); self.liga()

    def fecha(self):
        self.p.kill(); saida = self.p.communicate()[0]; self.assertNotIn("Traceback", saida); self.assertNotIn(S, saida)

    def pede(self, c, corpo=None, metodo=None, **cab):
        x = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=8); cab = {k.replace("_", "-"): v for k, v in cab.items()}
        x.request(metodo or ("GET" if corpo is None else "POST"), c, corpo if isinstance(corpo, (str, type(None))) else json.dumps(corpo),
                  {"Content-Type": "application/json", "X-Dreamstasy": "1", "Cookie": self.cookie} | cab)
        r = x.getresponse(); b = r.read().decode(); x.close(); self.r = r
        return r.status, json.loads(b) if "json" in r.getheader("Content-Type") else b

    def entra(self, u=U, s=S):
        cod, r = self.pede("/entrar", {"usuario": u, "senha": s})
        if cod == 200: self.cookie = self.r.getheader("Set-Cookie").split(";")[0]
        return cod, r

    def espera(self, f, seg=15):
        fim = time.time() + seg
        while time.time() < fim:
            try:
                if r := f(): return r
            except (OSError, KeyError, TypeError): pass
            time.sleep(.05)
        self.fail("não aconteceu a tempo")

    def ve(self): return self.pede("/situacao")[1]
    def parados(self): return {x["id"][-2:].upper(): x for x in self.ve()["parados"]}

    def test_sem_entrar_nada_aparece(self):
        for c in ("", "dreamstasy=", "dreamstasy=errado", 'a=";;b', "dreamstasy=" + "0" * 64):
            self.cookie = c; self.assertEqual(self.pede("/situacao")[0], 401, c)
            for x in ("/importar", "/procurar", "/conta", "/dispensar", "/sair"): self.assertEqual(self.pede(x, {"a": 1})[0], 401)
        self.assertEqual([p for p in self.m.pedidos if p[0] not in ("jellyfin", "prowlarr")], [])

    def test_entrar_e_sair(self):
        self.assertEqual(self.entra(s="errada")[0], 403); self.assertEqual(self.entra("visita")[0], 403); self.assertFalse(self.cookie)
        self.assertEqual(self.entra()[0], 200); c = self.r.getheader("Set-Cookie")
        for x in ("HttpOnly", "SameSite=Strict"): self.assertIn(x, c)
        self.assertEqual(self.pede("/situacao")[0], 200); velho = self.cookie
        self.assertEqual(self.pede("/sair", {"a": 1})[0], 200); self.cookie = velho; self.assertEqual(self.pede("/situacao")[0], 401)

    def test_muitas_senhas_erradas(self):
        for _ in range(5): self.assertEqual(self.entra(s="errada")[0], 403)
        n = len(self.m.pedidos); self.assertEqual(self.entra()[0], 429); self.assertEqual(len(self.m.pedidos), n)

    def test_jellyfin_fora_nao_conta_como_erro(self):
        self.m.fora.add("jellyfin")
        for _ in range(7): self.assertEqual(self.entra()[0], 503)
        self.m.fora.clear(); self.assertEqual(self.entra()[0], 200)

    def test_pedidos_ruins(self):
        self.entra()
        for c in ("", "x", "[]", "1", "[" * 3000, json.dumps({"a": "x" * 5000})): self.assertEqual(self.pede("/procurar", c)[0], 400, c[:9])
        self.assertEqual(self.pede("/procurar", {"a": 1}, Content_Type="text/plain")[0], 400)
        self.assertEqual(self.pede("/procurar", {"a": 1}, X_Dreamstasy="0")[0], 404)
        for d in ({"usuario": 1, "senha": 2}, {"usuario": U}, {"usuario": "", "senha": ""}, {"usuario": U, "senha": "x" * 200}): self.assertEqual(self.pede("/entrar", d)[0], 400)
        for c in ("/inicio.html", "/../nucleo/prepara.py", "/config/radarr/config.xml"): self.assertEqual(self.pede(c)[0], 404)

    def test_mostra_tudo_sem_segredos(self):
        self.entra(); e = self.espera(lambda: (lambda e: e if e["downloads"] and e["legendas"] and e["disco"] and len(e["parados"]) == 10 else None)(self.ve()))
        self.assertEqual([x["situacao"] for x in e["downloads"]["lista"]], ["baixando", "parado", "fila", "baixado", "baixado"])
        self.assertEqual((e["legendas"]["total"], [x["nome"] for x in e["legendas"]["lista"]]), (4, ["Sintel", "Pioneer One"]))
        self.assertEqual((e["disco"], e["disco_total"], e["fontes"], set(e["programas"].values())), (812e9, 2e12, 4, {True}))
        t = json.dumps(e); self.assertNotIn("/dados", t)
        for n in ("radarr", "sonarr", "bazarr", "qbittorrent", "prowlarr"): self.assertNotIn(prepara.le_chave(n, self.m.config), t)

    def test_importa_so_o_que_ofereceu(self):
        self.entra(); d = self.espera(lambda: (lambda d: d if len(d) == 10 else None)(self.parados()))
        self.assertEqual({k: [o["nome"] for o in v["opcoes"] if o["tipo"] == "importa"] for k, v in d.items()},
                         {"D1": ["Sprite Fright (2021)"], "D2": ["Big Buck Bunny (2008)", "Big Buck Bunny Returns (2009)"], "D3": [], "D7": ["Agent 327 (2017)"], "D8": [], "D9": [], "DA": ["Big Buck Bunny (2008)"], "DB": [], "DC": [], "S1": ["Pioneer One (2010)"]})
        self.assertIn("amostra", d["D3"]["motivo"]); self.assertIn("mais de um", d["D8"]["motivo"]); self.assertEqual(d["S1"]["opcoes"][0]["detalhe"], "2 episódios; 1 arquivo fica de fora")
        self.assertIn("não conseguiu conferir", d["DA"]["opcoes"][0]["detalhe"]); self.assertIn("igual ou melhor", d["DB"]["motivo"]); self.assertIn("deu erro", d["D9"]["motivo"])
        imp = lambda i, n, nome: self.pede("/importar", {"id": i, "opcao": n, "nome": nome})[0]; bom = "Sprite Fright (2021)"
        for x in (("radarr-d1", 0, "Outro (1999)"), ("radarr-d1", 5, bom), ("radarr-d1", -1, bom), ("radarr-d1", True, bom), ("radarr-d3", 0, bom), ("radarr-dd", 0, "Usar a nova"), ("nada", 0, bom), ([], 0, bom)): self.assertEqual(imp(*x), 409, x)
        self.assertEqual(self.m.ordens, [])
        self.assertEqual([imp("radarr-d1", 0, bom), imp("radarr-d1", 0, bom)], [200, 409])  # clique duplo
        self.assertEqual([imp("sonarr-s1", 0, "Pioneer One (2010)"), imp("radarr-d7", 0, "Agent 327 (2017)")], [200, 200])
        self.espera(lambda: all(self.parados()[x]["situacao"] == "guardado" for x in ("D1", "S1"))); self.espera(lambda: self.parados()["D7"].get("aviso"))
        c = {o["files"][0]["downloadId"]: o for _, o, _ in self.m.ordens}
        self.assertEqual((len(self.m.ordens), c["D1"]["files"][0]["movieId"], [f["episodeIds"] for f in c["S1"]["files"]]), (3, 1, [[91], [92]]))

    def test_cada_parado_tem_uma_saida(self):
        self.entra(); d = self.espera(lambda: (lambda d: d if len(d) == 10 else None)(self.parados())); f = lambda k: [(o["tipo"], o["nome"]) for o in d[k]["opcoes"]]
        self.assertTrue(all(v["opcoes"] for v in d.values())); self.assertEqual(f("DC"), [("troca", "Usar a nova"), ("descarta", "Ficar com a que tenho")])
        self.assertEqual(d["DC"]["dica"], "Você tem: WEBDL-1080p, 2,0 GB, áudio em espanhol e japonês. Nova: 2,8 GB, áudio duplo")
        self.assertEqual(f("D3"), [("outra", "Procurar outra versão"), ("descarta", "Descartar")]); self.assertEqual(f("D9"), [("descarta", "Descartar")])
        self.espera(lambda: self.m.tirados); self.assertEqual([x[:2] for x in self.m.tirados], [("DD", "DELETE")])   # so o repetido que o programa buscou sai sozinho
        imp = lambda i, n, nome: self.pede("/importar", {"id": i, "opcao": n, "nome": nome})[0]
        self.assertEqual([imp("radarr-d3", 0, "Procurar outra versão"), imp("radarr-d9", 0, "Descartar"), imp("radarr-dc", 0, "Usar a nova"), imp("radarr-d8", 1, "Descartar")], [200] * 4)
        self.espera(lambda: {self.parados()[x]["situacao"] for x in ("D3", "D9", "DC")} == {"guardado"}); d = self.parados(); self.assertIn("procurando outra", d["D3"]["texto"]); self.assertEqual(d["D9"]["texto"], "Apagado.")
        self.espera(lambda: "Não deu certo" in self.parados()["D8"]["aviso"])
        self.assertEqual({x[0] for x in self.m.tirados}, {"DD", "D3", "D9", "D8"}); self.assertTrue(all(x[2] == {"removeFromClient": "true", "blocklist": "true", "skipRedownload": "true"} for x in self.m.tirados))
        self.assertIn({"name": "MoviesSearch", "movieIds": [4]}, [o for _, o, _ in self.m.ordens]); self.assertEqual([o["files"][0]["movieId"] for _, o, _ in self.m.ordens if o["name"] == "ManualImport"], [22])

    def test_apagado_da_biblioteca_sai_do_qbittorrent(self):
        m = self.m; t = lambda h, c="radarr", p=1: {"hash": h.lower(), "name": "sobra " + h, "category": c, "progress": p, "size": 1e9, "state": "stalledUP"}
        m.acesso = False; m.sobra = [t("W1"), t("W2"), t("W3"), t("W4"), t("T7", p=.5), t("E1", "sonarr"), t("E2", "sonarr"), t("G1", "sonarr", .5), t("W1x", "minha")]
        self.espera(lambda: m.mudou); time.sleep(5); self.assertEqual(m.apagados, [], "disco fora do ar")
        m.sem_titulos, m.acesso = True, True; time.sleep(5); self.assertFalse({h for h, _ in m.apagados}, "o programa perdeu tudo")
        m.sem_titulos = False; self.espera(lambda: {"w1", "t7", "e1", "g1"} <= {h for h, _ in m.apagados}, 20); time.sleep(4)
        self.assertEqual(sorted(m.apagados), [(h, "true") for h in ("e1", "g1", "t7", "w1")])
        self.assertEqual(m.mudou, ["radarr"]); m.midia["radarr"]["autoUnmonitorPreviouslyDownloadedMovies"] = False; time.sleep(3); self.assertEqual(m.mudou, ["radarr"])   # so uma vez: depois vale a escolha da pessoa
        self.entra(); m.fila["sonarr"] += [parado("E1", "Apagada.S01E01", "Unknown Series"), parado("G3", "Avulso.S01E01", "Unknown Series")]
        self.espera(lambda: "G3" in self.parados()); self.assertNotIn("E1", self.parados())

    def test_apagado_que_nunca_apareceu_na_fila(self):
        m = self.m; self.espera(lambda: [p for p in m.pedidos if p[0] == "radarr" and p[2].endswith("/history")]); time.sleep(1)
        m.historia["radarr"].append(("R1", 26)); m.veio["R1"] = [{"movieId": 26}]; m.guardados[26] = {"id": 26, "movieFile": {"size": 5e9, "path": "/dados/biblioteca/filmes/R1/R1.mkv"}}   # baixou e entrou entre duas olhadas
        m.pastas["/dados/biblioteca/filmes/R1/"] = [{"path": "/dados/biblioteca/filmes/R1/R1.mkv", "size": 5e9}]; m.sobra = [{"hash": "r1", "name": "R1", "category": "radarr", "progress": 1, "size": 5e9, "state": "stalledUP"}]
        time.sleep(5); self.assertEqual(m.apagados, []); del m.guardados[26]; self.espera(lambda: m.apagados == [("r1", "true")])

    def test_apagado_so_com_certeza(self):
        self.m.fora.add("qbittorrent"); self.m.sobra = [{"hash": "w1", "name": "x", "category": "radarr", "progress": 1, "size": 1}]; time.sleep(3)
        self.m.pastas["/dados/biblioteca/filmes/W1/"] = [{"path": "/dados/biblioteca/filmes/W1/W1.mkv", "size": 3e9}]; self.m.fora.clear(); time.sleep(5); self.assertEqual(self.m.apagados, [])

    def test_procura_legendas(self):
        self.entra(); self.m.fora.add("bazarr"); self.assertEqual(self.pede("/procurar", {"a": 1})[0], 503); self.m.fora.clear()
        self.assertEqual([self.pede("/procurar", {"a": 1})[0] for _ in range(2)], [200, 409])
        self.assertEqual([(p[2], p[3]) for p in self.m.pedidos if p[1] == "PATCH"],
                         [("/api/movies", {"radarrid": "5", "action": "search-missing"}), ("/api/series", {"seriesid": "9", "action": "search-missing"})])
        self.assertGreater(self.ve()["espera_procura"], 590)

    def test_dispensar(self):
        self.entra(); l = lambda: self.ve()["legendas"]; e = self.espera(l)
        self.assertEqual(e["lista"], [{"id": "filme-5", "nome": "Sintel"}, {"id": "serie-9", "nome": "Pioneer One", "com": 3, "de": 6}])
        d = lambda i, sim=True: self.pede("/dispensar", {"id": i, "sim": sim})[0]
        self.assertEqual([d("filme-6"), d("x"), d("filme-5", False), d(5), d("filme-5", 1)], [409, 409, 409, 400, 400])
        self.assertEqual([d("serie-9"), d("serie-9")], [200, 409]); e = l()
        self.assertEqual((e["total"], [x["id"] for x in e["lista"]], e["dispensados"]), (1, ["filme-5"], [{"id": "serie-9", "nome": "Pioneer One"}]))
        self.assertEqual(self.pede("/procurar", {"a": 1})[0], 200); self.assertEqual([p[2] for p in self.m.pedidos if p[1] == "PATCH"], ["/api/movies"])
        self.assertEqual(d("serie-9", False), 200); self.assertEqual((l()["total"], l()["dispensados"]), (4, []))
        self.m.fora.add("bazarr"); self.assertEqual(d("filme-5"), 200); self.m.fora.clear(); self.espera(lambda: l().get("dispensados"))

    def test_o_que_diz_da_placa(self):
        self.entra(); self.assertIsNone(self.ve()["placa"]); p = {"pode": True, "placa": "RTX 3060", "motivo": "", "windows": True}
        with open(self.m.config + "/inicio/placa.json", "w") as f: json.dump(p, f)
        self.assertEqual(self.ve()["placa"], p)
        with open(self.m.config + "/inicio/placa.json", "w") as f: f.write("{")
        self.assertIsNone(self.ve()["placa"])

    def test_ajudante_das_legendas(self):
        self.entra(); self.espera(lambda: self.ve()["legendas"]["total"] == 4); self.assertIsNone(self.ve()["ajudante"])
        d = self.m.config + "/legendas"; os.makedirs(d, exist_ok=True)
        with open(d + "/tela.json", "w") as f: json.dump({"ia": {"fase": "ligada", "fila": 1}, "agora": None, "conferindo": None, "certas": 3, "corrigidas": 1, "filmes": [5], "episodios": [2]}, f)
        self.assertEqual(self.ve()["ajudante"], {"ia": {"fase": "ligada", "fila": 1}, "agora": None, "conferindo": None, "certas": 3, "corrigidas": 1, "feitas": 2})
        e = self.espera(lambda: (lambda l: l if l["total"] == 2 else None)(self.ve()["legendas"])); self.assertEqual(e["lista"], [{"id": "serie-9", "nome": "Pioneer One", "com": 4, "de": 6}])

    def test_fontes_passam_pelo_flaresolverr_sozinhas(self):
        p = self.m.prowlarr; self.espera(lambda: p["indexer"][0]["tags"]); e = p["tag"][0]["id"]; self.assertEqual((p["tag"][0]["label"], len(p["indexerProxy"])), ("flaresolverr", 1))
        self.assertEqual(p["indexerProxy"][0]["tags"], [e]); self.assertEqual({x["name"]: x["value"] for x in p["indexerProxy"][0]["fields"]}["host"], "http://flaresolverr:8191/")
        self.assertEqual([x["tags"] for x in p["indexer"]], [[e], [7, e]]); time.sleep(1); p["indexer"][0]["tags"] = []      # a pessoa tirou: fica sem
        p["indexerstatus"] = [{"indexerId": 3}, {"indexerId": 2}]; p["indexer"].append({"id": 3, "tags": []}); self.espera(lambda: p["indexer"][2]["tags"] == [e]); time.sleep(1.2)
        self.assertEqual(p["indexerstatus"], [{"indexerId": 2}]); self.assertEqual({x["name"] for x in p["command"]}, {"ApplicationIndexerSync"}); n = len(p["command"]); time.sleep(1); self.assertEqual(len(p["command"]), n)   # so a nova sai do castigo, e depois fica quieto
        self.assertEqual([x["tags"] for x in p["indexer"]], [[], [7, e], [e]]); self.assertEqual(len(p["tag"]), 1); self.assertEqual(len(p["indexerProxy"]), 1)

    def test_avisa_versao_nova(self):
        self.entra(); v = self.espera(lambda: (lambda v: v if v and v["nova"] else None)(self.ve()["versao"]))
        n = json.load(open(RAIZ + "/pagina/novidades.json")); self.assertEqual(n["versao"], open(RAIZ + "/versao").read().strip())
        self.assertEqual((v["atual"], v["nova"]), (n["versao"], {"versao": "99.0", "novidades": ["Um exemplo de novidade", "Outro exemplo"]}))
        p = [x for x in self.m.pedidos if x[2] == "/novidades.json"]; self.assertEqual([x[1:] for x in p], [("GET", "/novidades.json", {})])

    def test_programa_que_cai_nao_apaga_o_que_foi_achado(self):
        self.entra(); self.espera(lambda: len(self.parados()) == 10); self.m.fora.add("radarr"); time.sleep(1.5)
        self.assertEqual(self.parados()["D1"]["opcoes"][0]["nome"], "Sprite Fright (2021)"); self.m.fora.clear()

    def test_conta_de_legendas(self):
        self.entra(); conta = lambda: self.ve()["legendas"]["conta"]; b = self.m.baz; mil = "Do site 9"
        self.espera(lambda: self.ve()["legendas"]); self.assertIsNone(conta())
        for d in ({}, {"usuario": "a"}, {"usuario": " ", "senha": "x"}, {"usuario": "ana@site", "senha": "x"}, {"usuario": "a", "senha": 1}, {"desligar": 1}): self.assertEqual(self.pede("/conta", d)[0], 400, d)
        self.assertEqual(self.pede("/conta", {"usuario": "ana", "senha": "0123"})[0], 400); self.assertEqual(b["opensubtitlescom"]["username"], "")
        self.m.fora.add("bazarr"); self.assertEqual(self.pede("/conta", {"usuario": "ana", "senha": mil})[0], 503); self.m.fora.clear()
        self.assertEqual([self.pede("/conta", {"usuario": "ana", "senha": "errada"})[0] for _ in range(2)], [200, 409])
        self.espera(lambda: conta() == "recusada"); self.assertFalse([p for p in self.m.pedidos if p[1] == "PATCH"])
        self.assertEqual(self.pede("/conta", {"usuario": " ana ", "senha": mil})[0], 200); self.espera(lambda: conta() == "ligada")
        self.assertEqual((b["general"]["enabled_providers"], b["opensubtitlescom"]), (["subvault", "opensubtitlescom"], {"username": "ana", "password": mil}))
        self.espera(lambda: [p for p in self.m.pedidos if p[1] == "PATCH"]); t = json.dumps(self.ve()); self.assertNotIn(mil, t); self.assertNotIn('"ana"', t)
        for s, v in (("DownloadLimitExceeded", "limite"), ("Timeout", "fora")): self.m.site = s; self.espera(lambda: conta() == v)
        self.assertEqual(self.pede("/conta", {"desligar": True})[0], 200); self.espera(lambda: conta() is None)
        self.assertEqual((b["general"]["enabled_providers"], b["opensubtitlescom"]["password"]), (["subvault"], ""))
        self.m.filmes, self.m.episodios = [], []  # sem nenhum video: guarda, e o site e conferido na primeira procura
        self.assertEqual(self.pede("/conta", {"usuario": "ana", "senha": mil})[0], 200); self.espera(lambda: conta() == "ligada")

    def test_programa_que_cai_e_volta(self):
        self.entra(); self.espera(lambda: self.ve()["downloads"]["lista"]); self.m.fora.update(("qbittorrent", "bazarr", "sonarr"))
        self.espera(lambda: (lambda e: e["downloads"].get("erro") and e["legendas"].get("erro") and not e["programas"]["Sonarr"])(self.ve()))
        self.m.fora.clear(); self.espera(lambda: (lambda e: e["downloads"].get("lista") and e["legendas"].get("lista") and e["programas"]["Sonarr"])(self.ve()))

    def test_so_pergunta_quando_alguem_olha(self):
        time.sleep(.5); self.assertEqual([p for p in self.m.pedidos if p[0] != "prowlarr"], [])  # a limpeza dos apagados comeca depois

    def test_onde_procurar_a_versao(self):
        funcao = re.search(r"^fonte_de\(\).*?^}", open(RAIZ + "/instalar.sh").read(), re.S | re.M)[0]
        for p, f, a in (("https://codeberg.org/alguem/dreamstasy", "https://codeberg.org/alguem/dreamstasy/raw/branch/principal/pagina", "https://codeberg.org/alguem/dreamstasy/archive"),
                        ("https://github.com/alguem/dreamstasy", "https://raw.githubusercontent.com/alguem/dreamstasy/principal/pagina", "https://github.com/alguem/dreamstasy/archive/refs/tags"),
                        ("", None, None), ("https://outro.example/a/b", None, None), ("https://github.com/a/b/../c", None, None), ("https://github.com/a/b;id", None, None)):
            r = subprocess.run(["bash", "-c", funcao + '; fonte_de "$1"', "x", p], capture_output=True, text=True).stdout.split()
            self.assertEqual(r, [f, a] if f else [])
            py = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import inicio; print(inicio.fonte(sys.argv[2]))", RAIZ + "/nucleo", p], capture_output=True, text=True)
            self.assertEqual((py.stdout.strip(), py.returncode), (str(f), 0), py.stderr[-300:])

    def test_sessao_sobrevive_ao_reinicio(self):
        self.entra(); f = self.m.config + "/inicio/sessoes.json"; valor = self.cookie.split("=", 1)[1]
        self.assertEqual(os.stat(f).st_mode & 0o77, 0); self.assertNotIn(valor, open(f).read()); self.religa(); self.assertEqual(self.pede("/situacao")[0], 200)
        velho = self.cookie; self.assertEqual(self.pede("/sair", {"a": 1})[0], 200); self.religa(); self.cookie = velho; self.assertEqual(self.pede("/situacao")[0], 401)
        self.assertEqual(self.entra()[0], 200); os.remove(f); self.religa(); self.assertEqual(self.pede("/situacao")[0], 401)   # e o que a troca de senha faz
        for ruim in ("{", "[1]", '{"x": 1}', json.dumps({"0" * 64: time.time() - 31 * 86400}), json.dumps({"0" * 64: "a"})):
            with open(f, "w") as x: x.write(ruim)
            self.religa(); self.assertEqual(self.pede("/situacao")[0], 401)

    def test_o_app_reconhece_o_servidor(self):
        self.assertEqual(self.pede("/saude"), (200, {"dreamstasy": True, "api": 1})); self.entra(); self.assertEqual(self.ve()["api"], 1)
        java = open(RAIZ + "/android/java/io/github/dsbarao/dreamstasy/Servidor.java").read(); self.assertIn("API = 1;", java)

    def test_aviso_do_app(self):
        a = json.load(open(RAIZ + "/pagina/app.json")); numero, nome = open(RAIZ + "/android/versao").read().split(); projeto = json.load(open(RAIZ + "/pagina/novidades.json"))["projeto"]
        self.assertEqual((a["versao"], a["nome"], a["arquivo"]), (int(numero), nome, f"{projeto}/releases/download/app-{nome}/dreamstasy.apk"))
        self.assertRegex(a["sha256"], r"^[0-9a-f]{64}$"); self.assertGreater(a["tamanho"], 20000); self.assertTrue(a["novidades"])

    def test_so_fala_com_o_jellyfin_do_mesmo_endereco(self):
        for host, sai in (("casa:7777", "http://casa:8096"), ("192.0.2.5", "http://192.0.2.5:8096"), ("[fe80::1]:7777", "http://[fe80::1]:8096"),
                          ("x; script-src *", None), ("a b", None), ("a,http://mau", None), ("a/b", None), ("u@mau", None), ("a'b", None)):
            with self.subTest(host):
                k = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5); k.putrequest("GET", "/", skip_host=True); k.putheader("Host", host); k.endheaders()
                r = k.getresponse(); r.read(); k.close(); regra = {x.split()[0]: x.split()[1:] for x in r.getheader("Content-Security-Policy").split("; ")}
                self.assertEqual((regra["connect-src"], regra["img-src"]), (["'self'"] + [sai] * bool(sai), ["data:"] + [sai] * bool(sai))); self.assertEqual(regra["script-src"], ["'self'"])

    def test_pagina_fechada_para_fora(self):
        cod, html = self.pede("/"); regra = self.r.getheader("Content-Security-Policy")
        self.assertEqual(cod, 200); self.assertIn("default-src 'none'", regra); self.assertNotIn("unsafe", regra)
        partes = re.findall(r'(?:src|href)="(app/[^"]+)"', html); self.assertEqual(sorted(partes), sorted("app/" + n for n in os.listdir(RAIZ + "/pagina/app")))
        for p in partes:
            cod, corpo = self.pede("/" + p); self.assertEqual((cod, self.r.getheader("Content-Type").split(";")[0]), (200, "text/css" if p.endswith("css") else "text/javascript")); html += corpo
        for c in ("/app/", "/app/../inicio.html", "/app/base.css.novo", "/app/%2e%2e/novidades.json", "/novidades.json"): self.assertEqual(self.pede(c)[0], 404)
        for x in ("https://www.opensubtitles.com/", "https://github.com/dsbarao/dreamstasy/releases/latest/download/dreamstasy.apk"): html = html.replace(f'href="{x}"', "", 1)  # unicos enderecos de fora, e so abrem no clique
        for x in ("https://", "cdn", " style=", " onclick=", "innerHTML =", "@import", "url(http"): self.assertNotIn(x, html)
        self.assertIsNone(re.search(r"http://(?!www\.w3\.org|\$\{)", html))


if __name__ == "__main__":
    unittest.main()
