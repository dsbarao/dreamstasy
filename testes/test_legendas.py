"""Conferir, corrigir, devolver, traduzir e ouvir, com videos gerados aqui e um Bazarr e duas IAs de mentira. Precisa de ffmpeg e numpy."""
import hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time, unittest, urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ + "/nucleo")
try:
    import numpy as np
except ImportError:
    np = None
h = lambda s: "%02d:%02d:%02d,%03d" % (s // 3600, s // 60 % 60, s % 60, round(s * 1000) % 1000)
BR = ["Você não vai acreditar no que está acontecendo aqui, cara.", "A gente precisa de uma equipe, tá? Isso não é para mim.", "Eu não sei o que você quer, mas estou fazendo tudo."]
EN = ["I do not know what you want from me.", "We have to go now, my friend.", "That is not the way it is."]
DUR = 900


def tempos(semente=1):
    r, t = [], 5.0; x = np.random.default_rng(semente)
    while t < DUR - 20:
        d = float(x.uniform(1, 4)); r.append((t, t + d)); t += d + float(x.uniform(.5, 9))
    return r


def srt(ts, falas, desvio=0.0, escala=1.0):
    return "\n".join(f"{i+1}\n{h(max(0, a*escala+desvio))} --> {h(max(.1, b*escala+desvio))}\n{falas[i % len(falas)]}\n" for i, (a, b) in enumerate(ts))


@unittest.skipUnless(np and shutil.which("ffmpeg"), "sem ffmpeg ou numpy")
class Legendas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(); d = cls.t.name; cls.ts = tempos()
        for n, f in (("en", EN), ("br", BR)): open(f"{d}/{n}.srt", "w").write(srt(cls.ts, f))
        base = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=64x64:r=2:d={DUR}", "-f", "lavfi", "-i", f"sine=d={DUR}:r=16000"]
        fim = ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "16k", "-c:s", "srt", "-metadata:s:a:0", "language=eng"]
        for n, x in (("mudo", []), ("eng", [f"{d}/en.srt"]), ("dentro", [f"{d}/br.srt"])):
            subprocess.run([*base, *(y for s in x for y in ("-i", s)), "-map", "0:v", "-map", "1:a", *(y for i in range(len(x)) for y in ("-map", str(i + 2))), *fim,
                            *(["-metadata:s:s:0", "language=" + ("por" if n == "dentro" else "eng")] if x else []), f"{d}/{n}.mkv"], check=True)

    @classmethod
    def tearDownClass(cls): cls.t.cleanup()

    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = t.name; teste = self
        for x in ("/config/legendas", "/config/inicio", "/som", "/ia/ouvir", "/m/filmes", "/m/series"): os.makedirs(self.d + x)
        self.filmes, self.pedidos, self.historia, self.outra = [], [], {}, None

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(s, *a): pass
            def do_GET(s):
                p = urllib.parse.urlsplit(s.path); q = dict(urllib.parse.parse_qsl(p.query)); b = s.rfile.read(int(s.headers.get("Content-Length") or 0)).decode()
                r = teste.responde(s.command, p.path, q, b); r = json.dumps(r).encode()
                s.send_response(200); s.send_header("Content-Length", str(len(r))); s.end_headers(); s.wfile.write(r)
            do_POST = do_GET
        x = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=x.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        self.addCleanup(x.server_close); self.addCleanup(x.shutdown); u = f"http://127.0.0.1:{x.server_port}"
        os.environ.update(DS_CONFIG=self.d + "/config", DS_SOM=self.d + "/som", DS_IA=self.d + "/ia", DS_BIBLIOTECA=self.d + "/m", DS_ESPERA="0", DS_SITES="0", DS_PASSO="0.02", DS_VOLTA="0",
                          DS_GRANDE="1000000000000", DS_URL_BAZARR=u, DS_TRADUTOR=u)
        for m in ("legendas", "tradutor", "sincronia", "configura", "prepara"): sys.modules.pop(m, None)
        import legendas; self.l = legendas; legendas.c.BASES["bazarr"] = u; legendas.conta = lambda t: None; self.l.T.print = lambda *a, **k: None

    def responde(self, metodo, rota, q, corpo):
        self.pedidos.append((metodo, rota, q, corpo)); r = rota.removeprefix("/api/")
        if r == "movies": return {"data": [x for x in self.filmes if q.get("radarrid[]") in (None, str(x["radarrId"]))]}
        if r == "movies/wanted": return {"data": [dict(x, missing_subtitles=[{"code2": "pb"}]) for x in self.filmes if not self.brasileira(x["path"])]}
        if r == "movies/history": return {"data": self.historia.get(int(q["radarrid"]), [])}
        if r == "movies/blacklist":
            d = dict(urllib.parse.parse_qsl(corpo)); os.unlink(d["subtitles_path"])
            if self.outra: open(d["subtitles_path"], "w").write(self.outra); self.outra = None
            return ""
        if rota == "/v1/chat/completions":
            t = json.loads(corpo)["messages"][1]["content"].split("Traduza:\n")[1]
            return {"choices": [{"message": {"content": json.dumps({n: BR[int(n) % 3] for n in re.findall(r"^(\d+): ", t, re.M)})}}]}
        return {"data": []}

    def brasileira(self, v): return any(self.l.T.BRASILEIRA.search(n) and "IA" not in n for n in os.listdir(os.path.dirname(v)))

    def poe(self, video, texto=None, voz=True, nome="Filme"):
        p = f"{self.d}/m/filmes/{nome}"; os.makedirs(p, exist_ok=True); v = f"{p}/{nome}.mkv"; shutil.copy(f"{self.t.name}/{video}.mkv", v)
        self.filmes.append({"radarrId": len(self.filmes) + 1, "title": nome, "path": v}); s = f"{p}/{nome}.pt-BR.srt"
        if texto: open(s, "w").write(texto)
        if voz:                                              # o que a deteccao de fala diria deste som
            x = np.zeros(DUR * 20, np.uint8)
            for a, b in self.ts: x[int(a * 20):int(b * 20)] = 255
            st = os.stat(v); np.save(f"{self.d}/som/{hashlib.sha256(f'{v}|{st.st_ino}|{st.st_size}'.encode()).hexdigest()[:24]}.npy", x)
        self.historia[len(self.filmes)] = [{"provider": "site", "subs_id": "1", "subtitles_path": s, "language": {"code2": "pb"}, "blacklisted": False}]
        return v, s

    def inicio(self, s): return self.l.S.tempos(open(s, encoding="utf-8").read())[:, 0]
    def tela(self): return json.load(open(self.d + "/config/legendas/tela.json"))
    def certo(self, s): self.assertLess(float(np.abs(self.inicio(s) - np.array([a for a, _ in self.ts])).max()), .3)
    def devolvidas(self): return [p for p in self.pedidos if p[1] == "/api/movies/blacklist"]

    def test_corrige_pelo_som_e_pela_legenda_de_dentro(self):
        for nome, video, voz, d, e in (("Atrasada", "mudo", True, 7.4, 1), ("Adiantada", "eng", False, -3.1, 1), ("Lenta", "mudo", True, 2, 25 / (24000 / 1001))):
            with self.subTest(nome):
                _, s = self.poe(video, srt(self.ts, BR, d, e), voz, nome); self.l.volta_do_som(); self.certo(s)
        self.assertEqual((self.tela()["certas"], self.tela()["corrigidas"]), (3, 3)); self.assertEqual(self.devolvidas(), [])
        n = len(self.pedidos); antes = [os.stat(f["path"][:-4] + ".pt-BR.srt").st_mtime_ns for f in self.filmes]; self.l.volta_do_som()
        self.assertEqual([os.stat(f["path"][:-4] + ".pt-BR.srt").st_mtime_ns for f in self.filmes], antes); self.assertEqual(len(self.pedidos), n)
        self.assertEqual(sum(len(f) for _, _, f in os.walk(self.d + "/config/legendas/guardadas")), 3)

    def test_a_certa_fica_intacta(self):
        _, s = self.poe("mudo", srt(self.ts, BR, .1)); a = open(s).read(); self.l.volta_do_som(); self.assertEqual(open(s).read(), a); self.assertEqual(self.tela()["certas"], 1)

    def test_de_outra_versao_e_trocada(self):
        _, s = self.poe("mudo", srt(tempos(7), BR)); self.outra = srt(self.ts, BR, 4); self.l.volta_do_som(); self.assertEqual(len(self.devolvidas()), 1)
        self.assertEqual(dict(urllib.parse.parse_qsl(self.devolvidas()[0][3]))["language"], "pb"); self.l.volta_do_som(); self.certo(s)

    def test_sem_outra_a_melhor_volta_e_fica(self):
        _, s = self.poe("mudo", a := srt(tempos(7), BR)); self.l.volta_do_som(); self.assertFalse(os.path.exists(s)); self.l.volta_do_som()
        self.assertEqual(open(s).read().split(), a.split())
        for _ in range(3): self.l.volta_do_som()
        self.assertTrue(os.path.exists(s)); self.assertEqual(len(self.devolvidas()), 1); self.assertEqual(self.tela()["certas"], 0)

    def test_de_portugal_sai_mas_volta_no_tempo_certo_se_for_a_unica(self):
        pt = ["Tu estás a ver o telemóvel, pá, e não percebes nada.", "Eu não sei o que tens, mas estou a tentar perceber.", "Vou para o autocarro contigo, não te preocupes."]
        _, s = self.poe("mudo", srt(self.ts, pt, 5)); self.l.volta_do_som(); self.assertFalse(os.path.exists(s)); self.assertEqual(len(self.devolvidas()), 1)
        for _ in range(3): self.l.volta_do_som()
        self.certo(s); self.assertEqual(len(self.devolvidas()), 1)

    def test_posta_pela_pessoa_nunca_sai(self):
        _, s = self.poe("mudo", srt(tempos(7), BR)); self.historia.clear(); self.l.volta_do_som(); self.l.volta_do_som(); self.assertTrue(os.path.exists(s))

    def test_na_duvida_acerta_o_tempo_mas_nao_diz_que_conferiu(self):
        x = [(a + (25 if a > .85 * DUR else 0), b + (25 if a > .85 * DUR else 0)) for a, b in self.ts]; _, s = self.poe("mudo", srt(x, BR, 6)); self.historia.clear()
        for _ in range(3): self.l.volta_do_som()
        self.assertLess(float(np.median(np.abs(self.inicio(s) - np.array([a for a, _ in self.ts])))), .3); self.assertEqual(self.tela()["certas"], 0); self.assertEqual(os.stat(s).st_mode & 0o777, 0o664)

    def test_em_ingles_com_nome_de_brasileira(self):
        _, s = self.poe("mudo", srt(self.ts, EN)); self.l.volta_do_som(); self.l.volta_do_som(); self.assertFalse(os.path.exists(s)); self.assertEqual(len(self.devolvidas()), 1)

    def test_sem_voz_ou_curta_nao_julga(self):
        _, a = self.poe("mudo", srt(tempos(7), BR), False, "SemVoz"); _, b = self.poe("mudo", srt(self.ts[:35], ["Oi."]), True, "Curta"); self.l.volta_do_som()
        self.assertTrue(os.path.exists(a) and os.path.exists(b)); self.assertEqual(self.devolvidas(), [])

    def test_de_dentro_do_video_grande(self):
        v, s = self.poe("dentro"); self.l.volta_do_som(); self.assertFalse(os.path.exists(s)); self.l.S.GRANDE = 1000; self.l.volta_do_som(); self.assertTrue(os.path.exists(s))
        os.unlink(s); self.l.volta_do_som(); self.assertFalse(os.path.exists(s))      # a pessoa apagou: nao refaz

    def liga_ia(self): open(self.d + "/ia/ligada", "w").close()

    def test_traduz_a_original(self):
        v, s = self.poe("eng"); est = {}; self.liga_ia(); self.assertTrue(self.l.volta_da_ia(est)); ia = v[:-4] + ".TRADUZIDA POR IA.por.srt"
        self.assertEqual(self.l.S.lingua(open(ia).read()), "pt-BR"); self.certo(ia); self.assertFalse(self.l.volta_da_ia(est)); self.assertEqual(self.tela()["filmes"], [1])
        open(s, "w").write(srt(self.ts, BR, 3)); self.l.volta_do_som(); self.assertFalse(os.path.exists(ia)); self.certo(s)      # chegou uma feita por gente
        os.unlink(s); self.assertFalse(self.l.volta_da_ia(est))                                                                    # a da IA ja foi feita uma vez

    def test_dispensado_nao_gasta_a_ia(self):
        self.poe("eng"); self.liga_ia(); json.dump({"filme-1": "Filme"}, open(self.d + "/config/inicio/dispensados.json", "w")); self.assertFalse(self.l.volta_da_ia({}))

    def test_ouve_quando_nao_ha_texto(self):
        v, _ = self.poe("mudo"); self.liga_ia(); fim = threading.Event(); self.addCleanup(fim.set); o = self.d + "/ia/ouvir"

        def ouvinte():
            while not fim.is_set():
                if os.path.exists(o + "/pedido"):
                    a = open(o + "/pedido").read().split("\n"); os.unlink(o + "/pedido"); r = "progress = 100%\n"
                    if "auto" in a: r += "auto-detected language: en (p = 0.9)\n" * 4
                    else:
                        d = [{"text": EN[i % 3], "offsets": {"from": int(x * 1000) + 3000, "to": int(y * 1000) + 3000}, "tokens": [{"t_dtw": int(k * 100), "text": " me"} for k in np.arange(x + .15, y - .3, .5)]} for i, (x, y) in enumerate(self.ts)]
                        json.dump({"transcription": d}, open(a[a.index("-of") + 1] + ".json", "w"))
                    open(o + "/conta", "w").write(r); open(o + "/fim", "w").write("0\n")
                time.sleep(.01)
        threading.Thread(target=ouvinte, daemon=True).start(); est = {}; self.assertTrue(self.l.volta_da_ia(est)); self.assertEqual(est[v]["feita"], "ouvida")
        t = self.inicio(v[:-4] + ".TRADUZIDA POR IA.por.srt"); self.assertLess(float(np.median([np.abs(t - a).min() for a, _ in self.ts])), .3)   # a frase veio 3 s fora; a palavra acertou
        self.assertEqual([x for x in os.listdir(o) if x.startswith("tmp")], [])

    def test_ao_ligar_limpa_o_que_ficou_de_antes(self):
        os.makedirs(self.d + "/ia/ouvir/tmpx"); open(self.d + "/ia/ouvir/tmpx/tudo.wav", "w").close(); json.dump({"ia": {"fase": "ligada", "fila": 2}}, open(self.d + "/config/legendas/tela.json", "w"))
        p = subprocess.Popen([sys.executable, "-B", RAIZ + "/nucleo/legendas.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(1.5); p.kill(); self.assertNotIn("Traceback", p.communicate()[0]); self.assertIsNone(self.tela()["ia"]); self.assertEqual(os.listdir(self.d + "/ia/ouvir"), [])

    def test_erro_da_ia_tenta_tres_vezes(self):
        v, _ = self.poe("eng"); self.liga_ia(); est = {}; self.l.T.TRADUTOR = "http://127.0.0.1:1"
        for n in (1, 2, 3): self.assertTrue(self.l.volta_da_ia(est)); self.assertEqual(est[v]["erros"], n); est[v]["depois"] = 0
        self.assertFalse(self.l.volta_da_ia(est))

    def test_baixa_e_confere_o_modelo(self):
        b = os.urandom(3 << 20); open(self.d + "/web.bin", "wb").write(b); self.liga_ia()
        class H(http.server.SimpleHTTPRequestHandler):
            def log_message(s, *a): pass
            def do_GET(s):
                i = int((s.headers.get("Range") or "bytes=0-")[6:-1]); s.send_response(206 if i else 200); s.send_header("Content-Length", str(len(b) - i)); s.end_headers(); s.wfile.write(b[i:])
        x = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=x.serve_forever, daemon=True).start(); self.addCleanup(x.server_close); self.addCleanup(x.shutdown)
        self.l.MODELOS = [("m.bin", f"http://127.0.0.1:{x.server_port}/", "sha256:" + hashlib.sha256(b).hexdigest())]; open(self.d + "/ia/m.bin.parte", "wb").write(b[:1000])
        self.assertTrue(self.l.baixa_modelos()); self.assertEqual(open(self.d + "/ia/m.bin", "rb").read(), b)
        self.l.MODELOS = [("n.bin", f"http://127.0.0.1:{x.server_port}/", "sha256:" + "0" * 64)]; self.assertRaises(OSError, self.l.baixa_modelos); self.assertEqual([n for n in os.listdir(self.d + "/ia") if n.startswith("n.")], [])


if __name__ == "__main__":
    unittest.main()
