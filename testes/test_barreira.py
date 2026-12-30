"""Planta dados falsos em um repositorio temporario e exige que a barreira os pare."""
import os, subprocess, sys, tempfile, unittest, zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BARREIRA = os.path.join(RAIZ, "ferramentas", "barreira.py")
AUTOR = {"GIT_AUTHOR_NAME": "Equipe Dreamstasy", "GIT_AUTHOR_EMAIL": "equipe@dreamstasy.invalid"}
AUTOR |= {k.replace("AUTHOR", "COMMITTER"): v for k, v in AUTOR.items()}


class Barreira(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.d = os.path.join(self.t.name, "r"); os.mkdir(self.d)
        self.lista = os.path.join(self.t.name, "lista.txt")
        with open(self.lista, "w") as f: f.write("# aviso\nFulanoFicticio\nzeca\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | AUTOR | {"TZ": "UTC", "GIT_CONFIG_GLOBAL": "/dev/null"}
        self.git("init", "-q"); self.git("config", "dreamstasy.listapessoal", self.lista)

    def git(self, *a, **env):
        subprocess.run(["git", *a], cwd=self.d, env=self.env | env, check=True, capture_output=True)

    def roda(self, *a, **env):
        return subprocess.run([sys.executable, BARREIRA, *a], cwd=self.d, env=self.env | env, capture_output=True, text=True)

    def poe(self, dados, nome="a.txt"):
        with open(os.path.join(self.d, nome), "wb") as f: f.write(dados if isinstance(dados, bytes) else dados.encode())
        self.git("add", "-A")

    def test_barra(self):
        casos = {"lista": "ola fulanoficticio", "curto": "oi Zeca!", "email": "a.b" + "@" + "provedor.com", "ip": "192.168." + "1.44",
                 "ip publico": "8.8." + "4.4", "pasta": "/ho" + "me/alguem/x", "mac": "/Us" + "ers/alguem", "mac 2": "/Us" + "ers/Password/x", "mac 3": "/Us" + "ers/Passwordo", "windows": "C:\\Us" + "ers\\alguem",
                 "qbt": "qbt" + "_" + "a1" * 14, "hex": "ab12" * 8, "privada": "-----BEGIN PRIVATE" + " KEY-----"}
        for nome, texto in casos.items():
            with self.subTest(nome):
                self.poe(texto)
                r = self.roda("preparado")
                self.assertEqual(r.returncode, 1, nome)
                self.assertNotIn(texto, r.stdout)

    def test_olha_dentro_do_app(self):
        f = os.path.join(self.t.name, "x.apk")
        for dados, cod in ((b"nada\0demais", 0), (b"\0\0 192.168." + b"1.44 ", 1), (b"\0" + "FulanoFicticio".encode("utf-16le"), 1), (b'\0"sha-1":"' + b"ab12" * 10 + b'"', 0), (b"\0 " + b"ab12" * 10, 1)):
            with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z: z.writestr("classes.dex", dados)
            with self.subTest(dados): self.assertEqual(self.roda("apk", f).returncode, cod)

    def test_barra_nome_imagem_e_mensagem(self):
        self.poe(b"\x89PNG\r\n\0\0\0\0tEXtAuthor\0x", "i.png")
        self.assertIn("escondidos", self.roda("preparado").stdout)
        self.git("rm", "-q", "--cached", "i.png"); os.remove(os.path.join(self.d, "i.png"))
        self.poe("nada", "zeca.txt")
        self.assertEqual(self.roda("preparado").returncode, 1)
        m = os.path.join(self.t.name, "m")
        with open(m, "w") as f: f.write("ajuste do zeca")
        self.assertEqual(self.roda("mensagem", m).returncode, 1)

    def test_libera(self):
        self.poe("porta 0.0.0.0 e 127.0.0.1, rede 10.0.0.0/8, versao 7.1.2.11103, sha256:" + "ab" * 32 + ", https://exemplo.invalid/resolve/" + "ab" * 20 + "/m.bin, x@exemplo.invalid, ezecaela, /Users/AuthenticateByName, /Users/Password?x=1\n")
        r = self.roda("preparado"); self.assertEqual(r.returncode, 0, r.stdout)

    def test_historico(self):
        self.poe("zeca"); self.git("commit", "-qm", "um"); self.poe("limpo"); self.git("commit", "-qm", "dois")
        self.assertEqual(self.roda("preparado").returncode, 0)
        self.assertEqual(self.roda("tudo").returncode, 1)

    def test_autoria(self):
        self.poe("limpo")
        self.assertEqual(self.roda("preparado", GIT_AUTHOR_NAME="Outro").returncode, 1)
        self.assertEqual(self.roda("preparado", TZ="America/Sao_Paulo").returncode, 1)
        self.git("commit", "-qm", "um"); self.assertEqual(self.roda("tudo").returncode, 0)
        self.git("commit", "-q", "--allow-empty", "-m", "dois", GIT_COMMITTER_EMAIL="b@exemplo.invalid")
        self.assertEqual(self.roda("tudo").returncode, 1)

    def test_sem_lista_para(self):
        os.remove(self.lista); self.poe("limpo")
        self.assertEqual(self.roda("preparado").returncode, 1)
        self.assertEqual(self.roda("preparado", "--sem-lista").returncode, 0)


if __name__ == "__main__":
    unittest.main()
