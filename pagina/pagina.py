"""Pagina de instalacao. Roda sem poder de administrador e so sabe fazer uma coisa: entregar usuario e senha ao instalador.

Entrada: a 1a linha e o codigo de uso unico; depois, o que o instalador escreve; "fim 0" ou "fim 1" encerra cada tentativa.
Saida: "pronta" ao abrir; depois, tres linhas (usuario, senha e "sim" ou "nao" para a IA) a cada pedido. No modo --senha, so a senha nova."""
import base64, hashlib, hmac, json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

aqui = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(aqui, "..", "nucleo"))
from configura import NOME, confere_entrada  # noqa: E402

ESPERA_FINAL = float(os.environ.get("DS_ESPERA_FINAL", "30"))
trava = threading.Lock()
visto = threading.Event()
modo = "senha" if sys.argv[2:] == ["--senha"] else "instalar"
estado = {"modo": modo, "fase": "formulario", "etapa": "", "avanco": 0, "agora": "", "programas": {}, "erro": "", "endereco": "", "ia": "",
          "placa": {"tipo": os.environ.get("DS_PLACA") or "nao", "nome": os.environ.get("DS_PLACA_NOME", ""), "motivo": os.environ.get("DS_PLACA_MOTIVO", "")}}
codigo = ""


def recomeca(fase):
    estado.update(fase=fase, etapa="", avanco=0, agora="", programas={}, erro="", endereco="", ia="")


def le_linha(t):
    """So passam para a tela as frases conhecidas do instalador."""
    if m := re.fullmatch(r"fim (\d+)", t):
        estado["fase"] = "pronto" if m[1] == "0" else "erro"
        if m[1] != "0" and not estado["erro"]:
            estado["erro"] = "Parou sem dizer o motivo. Veja o terminal."
    elif m := re.fullmatch(r"([1-5])/[25] (.+)", t):
        estado["etapa"], estado["agora"] = m[1], m[2]
        estado["avanco"] += 1
    elif m := re.fullmatch(r"   (Instalando o Docker .+|Esperando .+)", t):
        estado["agora"] = m[1]
    elif m := re.fullmatch(r"   (Ligando a IA das legendas\. .+)", t):
        estado["etapa"], estado["agora"] = "6", m[1]
    elif t == "   IA das legendas ligada na sua placa de vídeo.":
        estado["ia"] = "ligada"
    elif m := re.fullmatch(r"   A IA não foi ligada: (.+)", t):
        estado["ia"] = m[1]
    elif m := re.fullmatch(r"  \[ok\] (.+)", t):
        estado["agora"] = m[1]
        estado["avanco"] += 1
        for nome in NOME.values():
            if m[1] == f"{nome} baixado":
                estado["programas"][nome] = "baixado"
            elif m[1].startswith(f"{nome}: senha certa"):
                estado["programas"][nome] = "login pronto"
    elif m := re.fullmatch(r"  \[falhou\] (.+)", t):
        estado["erro"] = m[1]
    elif m := re.fullmatch(r"Parou: (.+)", t):
        estado["erro"] = estado["erro"] or m[1][:1].upper() + m[1][1:]
    elif m := re.fullmatch(r" +Assistir +http://([0-9.]+):\d+", t):
        estado["endereco"] = m[1]


def carrega():
    with open(os.path.join(aqui, "index.html"), encoding="utf-8") as f:
        html = f.read()
    marca = lambda tag: " ".join("'sha256-" + base64.b64encode(hashlib.sha256(x.encode()).digest()).decode() + "'"
                                 for x in re.findall(rf"<{tag}>(.*?)</{tag}>", html, re.S))
    regra = (f"default-src 'none'; script-src {marca('script')}; style-src {marca('style')}; img-src data:; connect-src 'self'; "
             "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return html.encode(), regra


class Pagina(BaseHTTPRequestHandler):
    timeout = 15
    server_version, sys_version = "Dreamstasy", ""

    def log_message(self, *a):
        pass

    def fala(self, cod, corpo, tipo="application/json"):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        self.send_response(cod)
        for k, v in {"Content-Type": tipo + "; charset=utf-8", "Content-Length": str(len(b)), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                     "X-Content-Type-Options": "nosniff", "Content-Security-Policy": REGRA}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(b)

    def liberado(self):
        if hmac.compare_digest(self.headers.get("X-Codigo", "").encode("latin-1", "replace"), codigo.encode()):
            return True
        time.sleep(0.5)
        self.fala(403, {"erro": "O código não confere."})
        return False

    def do_GET(self):
        if self.path == "/":
            return self.fala(200, HTML, "text/html")
        if self.path != "/situacao":
            return self.fala(404, {})
        if self.liberado():
            with trava:
                e = dict(estado, programas=dict(estado["programas"]))
            self.fala(200, e)
            if e["fase"] == "pronto":
                visto.set()

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != "/instalar":
            return self.fala(404, {})
        if not self.liberado():
            return
        try:
            n = int(self.headers.get("Content-Length", ""))
            if not 0 < n <= 4096 or self.headers.get("Content-Type") != "application/json":
                raise ValueError
            d = json.loads(self.rfile.read(n))
            u, s = d["usuario"] if modo == "instalar" else "pessoa", d["senha"]
            ia = d.get("ia", False)
            if not isinstance(u, str) or not isinstance(s, str) or type(ia) is not bool:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.fala(400, {"erro": "O pedido chegou incompleto."})
        if erro := confere_entrada(u, s):
            return self.fala(400, {"erro": erro})
        with trava:
            if estado["fase"] not in ("formulario", "erro"):
                return self.fala(409, {"erro": "Já começou."})
            recomeca("instalando")
            ia = "sim" if ia and estado["placa"]["tipo"] != "nao" else "nao"
            print(*([u, s, ia] if modo == "instalar" else [s]), sep="\n", flush=True)
        self.fala(200, {})


if __name__ == "__main__":
    sys.stdin.reconfigure(errors="replace")
    codigo = sys.stdin.readline().strip()
    if len(codigo) < 8:
        sys.exit("faltou o codigo")
    HTML, REGRA = carrega()
    ThreadingHTTPServer.daemon_threads = True
    servidor = ThreadingHTTPServer((os.environ.get("DS_ESCUTA", "0.0.0.0"), int(sys.argv[1])), Pagina)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    print("pronta", flush=True)
    for linha in sys.stdin:
        with trava:
            le_linha(linha.rstrip("\n"))
    if estado["fase"] == "pronto":  # da tempo de a tela final chegar e de alguem recarregar
        visto.wait(600)
        time.sleep(ESPERA_FINAL)
