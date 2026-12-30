#!/usr/bin/env python3
"""Impede que dados pessoais ou segredos entrem no projeto.

barreira.py preparado        arquivos prontos para o commit e a autoria
barreira.py mensagem ARQ     texto do commit
barreira.py tudo             todo o historico: arquivos, nomes, mensagens e autoria
barreira.py apk ARQ          o que ha dentro do app montado

Mostra onde achou e o tipo, nunca o texto achado. A lista pessoal fica fora do
projeto; o caminho dela esta em: git config dreamstasy.listapessoal
Com --sem-lista usa so as regras publicas (para a verificacao automatica online)."""
import ipaddress, os, re, subprocess, sys, zipfile

AUTORES = ("dsbarao <133532279+dsbarao@users.noreply.github.com>", "Equipe Dreamstasy <equipe@dreamstasy.invalid>")  # so estes, com e-mail que nao e de ninguem
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
EMAIL_OK = re.compile(r"(^|\.)(invalid|example|example\.(com|org|net)|anthropic\.com|users\.noreply\.github\.com)$", re.I)
IP = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.]*\d)")
IP_OK = [ipaddress.ip_network(r) for r in ("0.0.0.0/32", "127.0.0.0/8", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24",
                                           "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16")]
REGRAS = [
    ("pasta pessoal", re.compile(r"(?!/Users/(?:AuthenticateByName|Password)(?![\w/.-]))(?:/(?:home|Users)/|[A-Z]:\\+Users\\+)[A-Za-z0-9]")),
    ("chave do qBittorrent", re.compile(r"qbt_[A-Za-z0-9]{28}")),
    ("chave", re.compile(r'(?<!sha256:)(?<!"sha256": ")(?<!"sha-1":")(?<!/resolve/)(?<![0-9A-Za-z])[0-9a-f]{32,}(?![0-9A-Za-z])')),
    ("chave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE" + " KEY-----")),
]
METADADOS = (b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"Exif\0", b"<x:xmpmeta", b"Photoshop 3.0")


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True).stdout


def lista_pessoal():
    r = subprocess.run(["git", "config", "dreamstasy.listapessoal"], capture_output=True, text=True).stdout.strip()
    if not r or not os.path.isfile(r):
        sys.exit("BARRADO: a lista pessoal nao foi encontrada. Nada foi liberado.")
    termos = [t.strip() for t in open(r, encoding="utf-8") if t.strip() and not t.startswith("#")]
    if not termos:
        sys.exit("BARRADO: a lista pessoal esta vazia. Nada foi liberado.")
    return [re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)" if len(t) < 5 else re.escape(t), re.I) for t in termos]


def olha_texto(onde, texto, termos):
    for n, linha in enumerate(texto.split("\n"), 1):
        achou = {tipo for tipo, r in REGRAS if r.search(linha)}
        if any(t.search(linha) for t in termos):
            achou.add("termo da lista pessoal")
        if any(not EMAIL_OK.search(m[1]) for m in EMAIL.finditer(linha)):
            achou.add("e-mail")
        for m in IP.finditer(linha):
            try:
                ip = ipaddress.ip_address(m[0])
            except ValueError:
                continue
            # faixas inteiras de rede sao regra tecnica; um aparelho dentro delas e dado de alguem
            resto = linha[m.end():]
            faixa = re.match(r"/\d", resto) and any(ip == f.network_address for f in IP_OK)
            livre = any(ip in f for f in IP_OK[:5])
            if not (faixa or livre):
                achou.add("endereco de rede")
        for tipo in sorted(achou):
            yield f"{onde}:{n}: {tipo}"


def olha_arquivo(nome, dados, termos):
    yield from olha_texto("nome de arquivo", nome, termos)
    if b"\0" in dados[:8192]:
        if any(m in dados for m in METADADOS):
            yield f"{nome}: dados escondidos na imagem"
        dados = b"\n".join(re.findall(rb"[\x20-\x7e]{5,}", dados))
        yield from (a.rsplit(":", 2)[0] + ":" + a.rsplit(":", 1)[1] for a in olha_texto(nome, dados.decode(), termos))
    else:
        yield from olha_texto(nome, dados.decode("utf-8", "replace"), termos)


def olha_autoria(texto):
    for linha in texto.splitlines():
        quando, *quem = linha.split("\t")
        if any(q not in AUTORES for q in quem) or not quando.endswith("+0000 +0000"):
            yield "autoria ou fuso horario diferente do neutro"


def main(a):
    termos = [] if "--sem-lista" in a else lista_pessoal()
    a = [x for x in a if x != "--sem-lista"]
    achados = []
    if a == ["preparado"]:
        for nome in filter(None, git("diff", "--cached", "--name-only", "--diff-filter=d", "-z").decode().split("\0")):
            achados += olha_arquivo(nome, git("show", f":{nome}"), termos)
        for v in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            if not re.fullmatch("(?:" + "|".join(map(re.escape, AUTORES)) + r") \d+ \+0000", git("var", v).decode().strip()):
                achados.append("autoria ou fuso horario diferente do neutro (use TZ=UTC)")
    elif a[:1] == ["mensagem"] and len(a) == 2:
        achados += olha_texto("mensagem", open(a[1], encoding="utf-8").read(), termos)
    elif a[:1] == ["apk"] and len(a) == 2:
        with zipfile.ZipFile(a[1]) as z:
            for nome in z.namelist():
                dados = z.read(nome)
                achados += olha_arquivo(nome, dados, termos)
                if b"\0" in dados[:8192]:                       # o Android guarda textos com um zero entre as letras
                    achados += olha_arquivo(nome, dados.replace(b"\0", b""), termos)
    elif a == ["tudo"]:
        vistos = set()
        for linha in git("rev-list", "--all", "--objects").decode().splitlines():
            h, _, nome = linha.partition(" ")
            if nome and h not in vistos and git("cat-file", "-t", h).strip() == b"blob":
                vistos.add(h)
                achados += olha_arquivo(nome, git("cat-file", "blob", h), termos)
        achados += olha_autoria(git("log", "--all", "--format=%ad %cd%x09%an <%ae>%x09%cn <%ce>", "--date=format:%z").decode())
        achados += olha_texto("mensagens", git("log", "--all", "--format=%B").decode(), termos)
        achados += olha_texto("nomes de versoes", git("for-each-ref", "--format=%(refname) %(contents)").decode(), termos)
    else:
        sys.exit(__doc__)
    if achados:
        print("BARRADO:\n  " + "\n  ".join(dict.fromkeys(achados)))
        return 1
    print("Barreira: nada pessoal encontrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
