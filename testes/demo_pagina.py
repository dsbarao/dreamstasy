"""Mostra a página com um instalador de mentira: python3 testes/demo_pagina.py [porta] [codigo] [--senha]
Nada é instalado. Para ver a escolha da IA: DS_PLACA=nvidia DS_PLACA_NOME="RTX 3060" antes do comando. Com a senha "falha12345", a primeira tentativa para no meio."""
import os, re, subprocess, sys, time

raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOMES = "Radarr Sonarr Prowlarr qBittorrent Seerr Bazarr Jellyfin".split()
PROVAS = NOMES + ["Página inicial"]


def linhas(falha, troca, ia=False):
    if troca:
        yield 1, "1/2 Conferindo os programas"; yield 1, "2/2 Trocando a senha"; yield .5, "  [ok] Programas ligados"; yield .3, "  [ok] Usuário encontrado"
        for n in NOMES[:-1]: yield .6, f"  [ok] Senha nova no {n}"
        for n in PROVAS: yield .6, f"  [ok] {n}: senha certa entra, errada não"
        yield 0, "Senha trocada em todos."; yield 0, "fim 0"; return
    yield 1, "1/5 Conferindo a máquina"; yield 1.5, "   Instalando o Docker pelo repositório oficial"
    yield 0, "2/5 Seu usuário e sua senha"; yield 1, "3/5 Preparando"; yield 1, "4/5 Baixando e ligando os programas (cerca de 1,5 GB na primeira vez)"
    yield .5, "  [ok] Configurador baixado"
    for n in NOMES: yield 1.2, f"  [ok] {n} baixado"
    yield 2, "5/5 Criando os logins e ligando um programa no outro"
    yield .5, "  [ok] Programas ligados"
    for n in NOMES: yield .3, f"  [ok] Conta do {n}"
    for n in PROVAS: yield .5, f"  [ok] {n}: senha certa entra, errada não"
    if falha:
        yield .5, "  [falhou] Radarr fala com o qBittorrent: sem resposta"
        yield 0, "Parou: o que deu certo ficou guardado. Rode de novo com o mesmo usuário e senha."; yield 0, "fim 1"; return
    for t in ("Bibliotecas Filmes e Séries no Jellyfin", *(f"{a} fala com o {b}" for a in ("Radarr", "Sonarr", "Prowlarr", "Bazarr", "Seerr") for b in ("qBittorrent", "Jellyfin", "Radarr")), "Vídeo baixado não ocupa espaço em dobro"):
        yield .3, f"  [ok] {t}"
    yield 0, "Tudo ligado e testado."; yield 0, "   Assistir        http://192.0.2.10:8096"
    if ia: yield 3, "   Ligando a IA das legendas. Baixando os programas dela; pode demorar."; yield 0, "   IA das legendas ligada na sua placa de vídeo."
    yield 0, "fim 0"


if __name__ == "__main__":
    troca = "--senha" in sys.argv; sys.argv = [x for x in sys.argv if x != "--senha"]
    porta, codigo = (sys.argv[1:] + ["7700", "DEMODEMO"][len(sys.argv) - 1:])[:2]
    ritmo = float(os.environ.get("DS_RITMO", "1"))
    p = subprocess.Popen([sys.executable, "-B", raiz + "/pagina/pagina.py", porta, *(["--senha"] if troca else [])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                         env=os.environ | {"DS_ESCUTA": "127.0.0.1", "DS_ESPERA_FINAL": os.environ.get("DS_ESPERA_FINAL", "1800")})
    p.stdin.write(codigo + "\n"); p.stdout.readline()
    print(f"http://localhost:{porta}/#{codigo}", flush=True)
    vezes = 0
    while senha := p.stdout.readline():
        senha = senha if troca else p.stdout.readline(); quer = "" if troca else p.stdout.readline().strip(); vezes += 1; ultima = ""
        for espera, t in linhas(vezes == 1 and senha.startswith("falha"), troca, quer == "sim"):
            time.sleep(espera * ritmo); p.stdin.write(t + "\n"); ultima = t
        if ultima == "fim 0": break
    p.stdin.close(); p.wait()
