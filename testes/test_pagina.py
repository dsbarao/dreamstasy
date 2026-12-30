import http.client, json, os, socket, subprocess, sys, time, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COD, U, S = "ABCD2345", "pessoa", 'Senha de "teste" $1 ção'


class Pagina(unittest.TestCase):
    def setUp(self, *args):
        with socket.socket() as x:
            x.bind(("127.0.0.1", 0)); self.porta = x.getsockname()[1]
        self.p = subprocess.Popen([sys.executable, "-B", RAIZ + "/pagina/pagina.py", str(self.porta), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, bufsize=1, env=os.environ | {"DS_ESCUTA": "127.0.0.1", "DS_ESPERA_FINAL": "0"})
        self.p.stdin.write(COD + "\n"); self.assertEqual(self.p.stdout.readline(), "pronta\n")

    def tearDown(self):
        self.p.kill(); self.p.communicate()

    def pede(self, caminho, corpo=None, cod=COD, metodo=None, cab={}):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        c.request(metodo or ("POST" if corpo is not None else "GET"), caminho, corpo if isinstance(corpo, (str, bytes, type(None))) else json.dumps(corpo),
                  {"Content-Type": "application/json"} | ({"X-Codigo": cod} if cod else {}) | cab)
        r = c.getresponse(); b = r.read(); c.close()
        return r.status, (json.loads(b) if "json" in r.getheader("Content-Type", "") else b.decode()), r

    def diz(self, *linhas):
        for t in linhas: self.p.stdin.write(t + "\n")
        time.sleep(.15); return self.pede("/situacao")[1]

    def test_sem_codigo_nada_acontece(self):
        for cod in (None, "", "ABCD2346", "çççç"):
            self.assertEqual(self.pede("/situacao", cod=cod and cod.encode("latin-1"))[0], 403)
            self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S}, cod=cod and cod.encode("latin-1"))[0], 403)
        self.assertEqual(self.pede("/situacao")[1]["fase"], "formulario")

    def test_caminho_feliz_e_segredos(self):
        self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S})[0], 200)
        self.assertEqual([self.p.stdout.readline() for _ in range(3)], [U + "\n", S + "\n", "nao\n"])
        self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S})[0], 409)
        e = self.diz("1/5 Conferindo a máquina", "4/5 Baixando", "  [ok] Radarr baixado", "linha estranha chave=0123456789abcdef", S)
        self.assertEqual((e["fase"], e["etapa"], e["avanco"], e["programas"]), ("instalando", "4", 3, {"Radarr": "baixado"}))
        self.assertNotIn("0123456789abcdef", json.dumps(e)); self.assertNotIn(S, json.dumps(e, ensure_ascii=False))
        e = self.diz("  [ok] Radarr: senha certa entra, errada não", "   Assistir        http://192.0.2.5:8096", "fim 0")
        self.assertEqual((e["fase"], e["programas"], e["endereco"]), ("pronto", {"Radarr": "login pronto"}, "192.0.2.5"))
        self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S})[0], 409)
        self.p.stdin.close(); self.assertEqual(self.p.wait(5), 0); self.assertEqual(self.p.stderr.read(), "")
        self.p = subprocess.Popen(["true"])

    def test_falha_mostra_motivo_e_deixa_repetir(self):
        self.pede("/instalar", {"usuario": U, "senha": S})
        e = self.diz("  [falhou] Radarr fala com o qBittorrent: sem resposta", "Parou: o que deu certo ficou guardado.", "fim 1")
        self.assertEqual((e["fase"], e["erro"]), ("erro", "Radarr fala com o qBittorrent: sem resposta"))
        self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S})[0], 200)
        self.assertEqual(self.pede("/situacao")[1]["erro"], "")

    def test_pedidos_ruins(self):
        for corpo in ("", "x", "[]", "{}", '{"usuario":1,"senha":2}', "[" * 3000, json.dumps({"usuario": U, "senha": "x" * 5000}),
                      {"usuario": "a b", "senha": S}, {"usuario": U, "senha": "curta"}, {"usuario": U, "senha": "linha\nquebrada123"}, {"usuario": U + "\nx", "senha": S}):
            self.assertEqual(self.pede("/instalar", corpo)[0], 400, corpo)
        self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S}, cab={"Content-Type": "text/plain"})[0], 400)
        for c in ("/../nucleo/configura.py", "/pagina.py", "/index.html"): self.assertEqual(self.pede(c)[0], 404)
        self.assertEqual(self.pede("/situacao")[1]["fase"], "formulario")

    def test_escolha_da_ia(self):
        self.assertEqual(self.pede("/situacao")[1]["placa"]["tipo"], "nao")
        self.pede("/instalar", {"usuario": U, "senha": S, "ia": True})                 # sem placa, pedir nao adianta
        self.assertEqual([self.p.stdout.readline() for _ in range(3)][2], "nao\n")
        for quer, sai in ((True, "sim\n"), (False, "nao\n")):
            self.tearDown(); os.environ.update(DS_PLACA="nvidia", DS_PLACA_NOME="RTX 3060")
            try: self.setUp()
            finally: del os.environ["DS_PLACA"], os.environ["DS_PLACA_NOME"]
            self.assertEqual(self.pede("/situacao")[1]["placa"], {"tipo": "nvidia", "nome": "RTX 3060", "motivo": ""})
            self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S, "ia": "sim"})[0], 400)
            self.assertEqual(self.pede("/instalar", {"usuario": U, "senha": S, "ia": quer})[0], 200)
            self.assertEqual([self.p.stdout.readline() for _ in range(3)][2], sai)
        e = self.diz("   Ligando a IA das legendas. Baixando os programas dela; pode demorar.")
        self.assertEqual((e["fase"], e["etapa"]), ("instalando", "6"))
        e = self.diz("   A IA não foi ligada: a placa NVIDIA não respondeu.", "fim 0"); self.assertEqual((e["fase"], e["ia"], e["erro"]), ("pronto", "a placa NVIDIA não respondeu.", ""))

    def test_modo_senha_entrega_so_a_senha(self):
        self.tearDown(); self.setUp("--senha")
        self.assertEqual(self.pede("/situacao")[1]["modo"], "senha")
        self.assertEqual(self.pede("/instalar", {"usuario": "", "senha": "curta"})[0], 400)
        self.assertEqual(self.pede("/instalar", {"usuario": "x\ny", "senha": S})[0], 200); self.assertEqual(self.p.stdout.readline(), S + "\n")
        e = self.diz("2/2 Trocando a senha", "  [ok] Radarr: senha certa entra, errada não", "fim 0")
        self.assertEqual((e["fase"], e["etapa"], e["programas"]), ("pronto", "2", {"Radarr": "login pronto"}))

    def test_pagina_fechada_para_fora(self):
        cod, html, r = self.pede("/", cod=None)
        self.assertEqual(cod, 200); self.assertNotIn(COD, html)
        regra = r.getheader("Content-Security-Policy"); self.assertIn("default-src 'none'", regra); self.assertNotIn("unsafe", regra)
        self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")
        for x in ("https://", "cdn", " style=", " onclick="): self.assertNotIn(x, html)


if __name__ == "__main__":
    unittest.main()
