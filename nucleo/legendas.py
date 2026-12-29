"""Cuida das legendas depois que o Bazarr baixa: compara cada brasileira com o som do video e acerta o tempo. A que e de outra versao do
filme e devolvida ao Bazarr, que procura outra; se nenhuma vier, a melhor recusada volta. Nos videos grandes que ja trazem a brasileira
por dentro, poe uma copia ao lado, porque o Jellyfin leria o arquivo inteiro na hora de assistir.
Com a IA ligada (instalar.sh --ia), traduz a original quando nao ha brasileira e, sem nenhuma, ouve o video.
Antes de mudar uma legenda, guarda a de antes por 30 dias em config/legendas/guardadas."""
import hashlib, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request
import configura as c, prepara, sincronia as S, tradutor as T

MIDIA = os.environ.get("DS_BIBLIOTECA", "/dados/biblioteca")
ESTADO = os.path.join(prepara.CONFIG, "legendas")
DISPENSADOS = os.path.join(prepara.CONFIG, "inicio", "dispensados.json")
PASSO = float(os.environ.get("DS_PASSO", "20"))         # segundos entre duas olhadas
ESPERA = float(os.environ.get("DS_ESPERA", "20"))       # segundos sem novidade antes de comparar
SITES = float(os.environ.get("DS_SITES", "900"))        # tempo que os sites tem para entregar uma pronta antes da IA
VOLTA = float(os.environ.get("DS_VOLTA", "1800"))       # sem outra no lugar depois disso, a melhor recusada volta
QUASE = .6                                              # nota do conjunto que basta quando nao ha outra legenda
VERSAO, DEVOLVE = 1, 2                                  # quantas o Bazarr troca por video
VIDEO = {".mkv", ".webm", ".mp4", ".m4v", ".mov", ".avi", ".ts", ".m2ts"}
MODELOS = [  # nome, endereco de uma versao fixa, sha256
    ("tradutor.gguf", "https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf/resolve/4b4a2c1d584be7264f87aac328a1bc739ce81b6c/gemma-4-E4B_q4_0-it.gguf",
     "sha256:676c35070db6dbe52f93e9c864ee0fba4eddea94b9c875d9cb10daff453fbaee"),
    ("ouvido.bin", "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin",
     "sha256:394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2")]
if os.environ.get("DS_MODELOS"):                        # so para testes
    MODELOS = json.loads(os.environ["DS_MODELOS"])
trava = threading.Lock()
tela = {"ia": None, "agora": None, "conferindo": None, "certas": 0, "corrigidas": 0, "filmes": [], "episodios": []}


def conta(t):
    print(time.strftime("%d/%m %H:%M ") + ascii(str(t))[1:-1][:400], flush=True)


def le(nome, padrao):
    try:
        with open(nome, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(padrao)) else padrao
    except (OSError, ValueError):
        return padrao


def salva(nome, d):
    prepara.grava_novo(os.path.join(ESTADO, nome), json.dumps(d, ensure_ascii=False))


def mostra(**k):
    """O que a pagina inicial le: nada de pastas nem chaves."""
    with trava:
        if any(tela[a] != b for a, b in k.items()) or not os.path.exists(ESTADO + "/tela.json"):
            tela.update(k); salva("tela.json", tela)


def ligada():
    return os.path.exists(T.IA + "/ligada")


# ---------- conferir com o som ----------
def videos():
    """(video, [legendas brasileiras ao lado], ha uma da IA?)"""
    for base in ("filmes", "series"):
        for pasta, dirs, nomes in os.walk(os.path.join(MIDIA, base), followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            srts = [n for n in sorted(nomes) if n.lower().endswith(".srt") and not os.path.islink(os.path.join(pasta, n))]
            for v in sorted((n for n in nomes if os.path.splitext(n)[1].lower() in VIDEO), key=len, reverse=True):
                rad = os.path.splitext(v)[0]; meus = [n for n in srts if n.startswith(rad + ".")]; srts = [n for n in srts if n not in meus]
                yield os.path.join(pasta, v), [n for n in meus if T.BRASILEIRA.search(n) and f".{T.MARCA}." not in n], [n for n in meus if f".{T.MARCA}." in n]


def guarda(caminho):
    """Copia para a pasta das guardadas; devolve onde ficou."""
    d = os.path.join(ESTADO, "guardadas", time.strftime("%Y-%m-%d_%H-%M-%S")); os.makedirs(d, mode=0o700, exist_ok=True)
    p = os.path.join(d, os.path.basename(caminho))
    shutil.copyfile(caminho, p, follow_symlinks=False)
    return p


def do_bazarr(video):
    """('filme', id, None) ou ('episodio', id, id da serie), pelo endereco do video."""
    for x in c.baz("movies?start=0&length=-1")["data"]:
        if x.get("path") == video:
            return "filme", x["radarrId"], None
    for s in c.baz("series?start=0&length=-1")["data"]:
        if s.get("path") and video.startswith(s["path"].rstrip("/") + "/"):
            for e in c.baz(f"episodes?seriesid[]={s['sonarrSeriesId']}")["data"]:
                if e.get("path") == video:
                    return "episodio", e["sonarrEpisodeId"], s["sonarrSeriesId"]
    return None


def devolve(video, srt):
    """Diz ao Bazarr que esta nao serve: ele a apaga e procura outra. So vale para as que ele mesmo baixou."""
    quem = do_bazarr(video)
    if not quem:
        return False
    tipo, i, serie = quem; ep = tipo == "episodio"
    h = c.baz(f"episodes/history?episodeid={i}" if ep else f"movies/history?radarrid={i}")["data"]
    x = next((x for x in h if x.get("subtitles_path") == srt and x.get("provider") and x.get("subs_id") and not x.get("blacklisted")), None)
    if not x:
        return False
    l = x.get("language"); l = (l.get("code2") if isinstance(l, dict) else l) or "pb"
    d = {"provider": x["provider"], "subs_id": x["subs_id"], "language": l, "subtitles_path": srt} | ({"seriesid": serie, "episodeid": i} if ep else {"radarrid": i})
    antes = le_marca(srt); c.baz("episodes/blacklist" if ep else "movies/blacklist", list(d.items()))
    return not os.path.exists(srt) or le_marca(srt) != antes        # outra pode ja estar no lugar, com o mesmo nome


def le_marca(p):
    s = os.lstat(p)
    return [os.path.basename(p), s.st_ino, s.st_size, int(s.st_mtime)]


def compara(video, srt, aceita=False):
    """'certa', 'corrigida', 'recusada' (com a nota) ou 'sem conferir'. Grava a corrigida no mesmo lugar.
    A de Portugal que encaixa no som e recusada com nota acima de 1: se nao vier uma brasileira, e a melhor para voltar.
    Com aceita (nao ha outra para por no lugar), um encaixe bom no conjunto ja basta para acertar o tempo, mas sai como 'aproximada'."""
    st = os.stat(video); txt = S.le_legenda(srt); t = S.tempos(txt or "")
    if not txt or len(t) < S.MIN_FALAS or len(re.findall(r"[^\W\d_]+", S.TEMPO.sub(" ", txt))) < 150:
        return "sem conferir", 0
    lingua = S.lingua(txt); outra = lingua == "pt-PT" and not aceita
    if not lingua:
        return "recusada", -1
    nota, viu, quase = 0, False, None
    for onde, ref, lido in S.referencias(video, f"{video}|{st.st_ino}|{st.st_size}"):
        r = S.avalia(ref, t, lido); som = onde == "som do filme"; viu = viu or som and float(ref.mean()) > .02     # quase sem voz, nao da para julgar
        if lido is None:
            r["cobre"], r["pula"] = S.cobre(ref, t, r)
        serve = S.confiavel(r, som, lido is not None); nota = max(nota, r["nota"])
        conta(f"{os.path.basename(srt)}: {'serve' if serve else 'nao bate'} ({onde}; nota {r['nota']:.2f}, desvio {r['desvio']:+.2f} s, velocidade {r['escala']:.4f}, encaixe {r['pior']:.2f})")
        if serve and outra:
            return "recusada", 1 + r["nota"]
        if serve:
            if abs(r["escala"] - 1) < .002 and abs(r["desvio"]) <= .3:
                return "certa", r["nota"]
            guarda(srt); S.grava(srt, S.reescreve(txt, r))
            return "corrigida", r["nota"]
        if lido is None and r["nota"] >= QUASE and r["folga"] >= .2 and (not quase or r["nota"] > quase["nota"]):
            quase = r
    if aceita and quase:
        if abs(quase["desvio"]) > .3 or abs(quase["escala"] - 1) >= .002:
            guarda(srt); S.grava(srt, S.reescreve(txt, quase))
        return "aproximada", quase["nota"]
    return ("recusada", nota) if viu or outra else ("sem conferir", 0)      # na duvida, fica como esta


def trata(video, minhas, da_ia, antes):
    """Uma olhada em um video. Devolve o que lembrar dele."""
    st = os.stat(video); id_ = [st.st_ino, st.st_size]; pasta = os.path.dirname(video)
    e = antes if antes.get("id") == id_ and antes.get("v") == VERSAO else {"id": id_, "v": VERSAO}
    if not minhas:
        if st.st_size > S.GRANDE and not e.get("dentro") and time.time() - st.st_ctime >= ESPERA:
            e["dentro"] = True; mostra(conferindo=nome(video)); txt = S.de_dentro(video)
            if txt:
                S.grava(os.path.splitext(video)[0] + ".pt-BR.srt", txt); conta(f"{nome(video)}: a brasileira de dentro do video foi posta ao lado")
        r = e.get("recusadas") or []
        if r and not da_ia and time.time() - e.get("quando", 0) >= (VOLTA if not ligada() else 7 * 86400):
            m = max(r, key=lambda x: x[0])
            if m[0] >= 0 and os.path.exists(m[1]):          # texto em outra lingua nao volta
                p = os.path.join(pasta, m[2]); S.grava(p, S.le_legenda(m[1])); conta(f"{m[2]}: nao veio outra; a melhor voltou")
                e.update(marca=None if m[0] >= QUASE else [le_marca(p)], tentou_devolver=le_marca(p), certa=False)
            e["recusadas"] = []
        return e
    marca = [le_marca(os.path.join(pasta, n)) for n in minhas]
    if e.get("marca") == marca or time.time() - max(os.lstat(os.path.join(pasta, n)).st_ctime for n in minhas + [os.path.basename(video)]) < ESPERA:
        return e
    if e.get("tentando") == marca and e.get("vezes", 0) >= 3:     # tres quedas no mesmo ponto: desiste
        return e
    e.update(vezes=e.get("vezes", 0) + 1 if e.get("tentando") == marca else 1, tentando=marca); lembra(video, e)
    mostra(conferindo=nome(video)); boa, trocou = None, False
    for n in minhas:
        p = os.path.join(pasta, n); r, nota = compara(video, p)
        if r == "recusada" and len(e.get("devolvidas") or []) < (DEVOLVE if not ligada() else 2 * DEVOLVE) and e.get("tentou_devolver") != le_marca(p):
            e["tentou_devolver"] = le_marca(p); g = guarda(p); e["quando"] = time.time()
            if devolve(video, p):
                e["devolvidas"] = (e.get("devolvidas") or []) + [nota]; e["recusadas"] = (e.get("recusadas") or []) + [[nota, g, n]]
                trocou = True; conta(f"{n}: devolvida ao Bazarr"); lembra(video, e); continue
        if r == "recusada" and nota >= QUASE:                # nao ha outra: fica esta, no tempo mais certo possivel
            r, nota = compara(video, p, True)
        conta(f"{n}: {r}")
        if r != "recusada":
            boa = r if boa != "corrigida" else boa
    if boa in ("certa", "corrigida"):
        e.update(certa=boa, recusadas=[])
        for n in da_ia:                                      # chegou uma feita por gente
            guarda(os.path.join(pasta, n)); os.unlink(os.path.join(pasta, n))
    # devolvida e ja trocada por outra com o mesmo nome: fica sem marca, para a nova ser conferida
    e["marca"] = None if trocou else [le_marca(os.path.join(pasta, n)) for n in minhas if os.path.exists(os.path.join(pasta, n))]
    e.pop("tentando", None); e.pop("vezes", None)
    return e


def nome(video):
    return os.path.splitext(os.path.basename(video))[0]


lembrados = {}


def lembra(video, e):
    lembrados[video] = e; salva("vistos.json", lembrados)


def volta_do_som():
    """Uma volta por toda a biblioteca."""
    vivos = set()
    for video, minhas, da_ia in list(videos()):
        vivos.add(video); antes = lembrados.get(video, {}); copia = json.dumps(antes)
        try:
            e = trata(video, minhas, da_ia, json.loads(copia))
        except FileNotFoundError:
            continue
        except c.Falha as x:
            conta(f"{nome(video)}: Bazarr: {x}"); continue
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, MemoryError) as x:
            conta(f"{nome(video)}: {type(x).__name__} {x}"); continue
        finally:
            mostra(conferindo=None)
        if json.dumps(e) != copia:
            lembra(video, e)
    if set(lembrados) - vivos and vivos:
        for v in set(lembrados) - vivos:
            del lembrados[v]
        salva("vistos.json", lembrados)
    mostra(certas=sum(e.get("certa") in ("certa", "corrigida") for e in lembrados.values()), corrigidas=sum(e.get("certa") == "corrigida" for e in lembrados.values()))


# ---------- IA ----------
def baixa_modelos():
    """Baixa o que falta, continuando de onde parou. So aceita o arquivo exato."""
    falta = [m for m in MODELOS if not os.path.exists(f"{T.IA}/{m[0]}")]
    for n, (arq, url, soma) in enumerate(falta):
        p = f"{T.IA}/{arq}"; tem = os.path.getsize(p + ".parte") if os.path.exists(p + ".parte") else 0
        r = urllib.request.Request(url, headers={"Range": f"bytes={tem}-", "User-Agent": "dreamstasy"} if tem else {"User-Agent": "dreamstasy"})
        try:
            with urllib.request.urlopen(r, timeout=60) as x, open(p + ".parte", "ab" if tem and x.status == 206 else "wb") as f:
                feito = tem if x.status == 206 else 0; total = feito + int(x.headers.get("Content-Length") or 0)
                while b := x.read(1 << 20):
                    if not ligada():
                        return False
                    f.write(b); feito += len(b); mostra(ia={"fase": "baixando", "pct": int(100 * feito / max(total, 1)), "parte": n + 1, "de": len(falta)})
        except urllib.error.HTTPError as x:
            if x.code != 416:                                # 416: ja estava inteiro
                raise
        s = hashlib.sha256()
        with open(p + ".parte", "rb") as f:
            while b := f.read(1 << 22):
                s.update(b)
        if "sha256:" + s.hexdigest() != soma:
            os.unlink(p + ".parte"); raise OSError(f"{arq} veio com defeito")
        os.replace(p + ".parte", p)
    return True


def sem_brasileira():
    """[(tipo, id, titulo, video)] do que o Bazarr procura e ainda nao achou. Os dispensados ficam de fora."""
    fora, r = le(DISPENSADOS, {}), []
    pb = lambda x: any(l.get("code2") == "pb" for l in x.get("missing_subtitles") or [])
    for x in c.baz("movies/wanted?start=0&length=500")["data"]:
        if pb(x) and f"filme-{x['radarrId']}" not in fora:
            v = next(iter(c.baz(f"movies?radarrid[]={x['radarrId']}")["data"]), {})
            r.append(("filme", x["radarrId"], x["title"], v.get("path")))
    for x in c.baz("episodes/wanted?start=0&length=500")["data"]:
        if pb(x) and f"serie-{x['sonarrSeriesId']}" not in fora:
            v = next(iter(c.baz(f"episodes?episodeid[]={x['sonarrEpisodeId']}")["data"]), {})
            r.append(("episodio", x["sonarrEpisodeId"], f"{x['seriesTitle']} {x.get('episode_number') or ''}".strip(), v.get("path")))
    return [x for x in r if x[3] and os.path.isfile(x[3]) and x[3].startswith(MIDIA + "/")]


def fala_portugues(video):
    som = [f for f in S.faixas(video)[1] if f.get("codec_type") == "audio"]
    a = next((f for f in som if f.get("disposition", {}).get("default")), som[0] if som else {})
    return ((a.get("tags") or {}).get("language") or "").lower() in S.PT


def tem_brasileira(video):
    d, n = os.path.split(os.path.splitext(video)[0])
    return any(x.startswith(n + ".") and T.BRASILEIRA.search(x) and f".{T.MARCA}." not in x for x in os.listdir(d))


def faz(video, titulo):
    """Escreve a legenda da IA. Devolve 'traduzida', 'ouvida' ou 'sem falas'."""
    avisa = lambda fase: lambda p: mostra(agora={"nome": titulo, "fase": fase, "pct": p})
    avisa("traduzindo")(0); txt, lang = T.original(video); ouviu, cod = False, ""
    if not txt or len(T.falas(txt)) < S.MIN_FALAS:
        avisa("ouvindo")(0); txt, cod = T.ouve(video, lang, avisa("ouvindo")); ouviu = True
        if not txt:
            return "sem falas"
    f = T.falas(txt)
    if cod == "pt":                                          # o video ja fala portugues: e so escrever
        novas = [x[1] for x in f]
    else:
        novas = T.traduz(titulo, f, avisa("traduzindo"), T.OUVIDA + T.nomes(video) if ouviu else "")
    srt = T.monta(f, novas)
    if len(f) > 200 and S.lingua(srt) != "pt-BR":
        raise RuntimeError("o resultado nao parece portugues do Brasil")
    if not tem_brasileira(video):                            # pode ter chegado uma boa enquanto traduzia
        S.grava(f"{os.path.splitext(video)[0]}.{T.MARCA}.por.srt", srt)
    return "ouvida" if ouviu else "traduzida"


def volta_da_ia(est):
    """Faz a legenda de um video, se houver algum esperando. Devolve True se trabalhou."""
    falta, agora = sem_brasileira(), time.time(); vivos = {x[3] for x in falta}; prontos = {"filme": [], "episodio": []}; fila = []
    for v in [v for v in est if v not in vivos and not os.path.exists(v)]:
        del est[v]
    for tipo, i, titulo, video in falta:
        st = os.stat(video); id_ = [st.st_ino, st.st_size]; e = est.get(video) or {}
        if e.get("id") != id_:
            e = est[video] = {"id": id_, "desde": agora}
        if os.path.exists(f"{os.path.splitext(video)[0]}.{T.MARCA}.por.srt"):
            prontos[tipo].append(i)
        elif not e.get("feita") and e.get("erros", 0) < 3 and e.get("quedas", 0) < 10 and e.get("depois", 0) <= agora and agora - e["desde"] >= SITES:
            fila.append((video, titulo, e))                  # feita e sumiu: a pessoa apagou, e nao se refaz
    mostra(filmes=prontos["filme"], episodios=prontos["episodio"], ia={"fase": "ligada", "fila": len(fila)})
    salva("ia.json", est)
    if not fila:
        return False
    video, titulo, e = fila[0]; t0 = time.time(); e["quedas"] = e.get("quedas", 0) + 1; salva("ia.json", est)   # maquina desligada no meio nao e erro, mas tem limite
    try:
        if tem_brasileira(video):
            e["desde"] = agora; return True
        r = "ja fala portugues" if fala_portugues(video) else faz(video, titulo)
        e.update(feita=r, erros=0); conta(f"{titulo}: {r} em {time.time()-t0:.0f} s")
    except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError, subprocess.SubprocessError, MemoryError) as x:
        if ligada():
            e["erros"] = e.get("erros", 0) + 1; e["depois"] = time.time() + 600 * e["erros"]
        conta(f"{titulo}: {type(x).__name__} {x}")
    finally:
        e["quedas"] = 0; mostra(agora=None); salva("ia.json", est)
    return True


def cuida_da_ia():
    est, espera = le(ESTADO + "/ia.json", {}), PASSO
    while True:
        try:
            if not ligada():
                mostra(ia=None, agora=None, filmes=[], episodios=[]); espera = PASSO
            elif not baixa_modelos():
                espera = PASSO
            else:
                espera = 0 if volta_da_ia(est) else 3 * PASSO
        except c.Falha as x:
            conta(f"IA: Bazarr: {x}"); espera = 3 * PASSO
        except (OSError, ValueError, KeyError, TypeError) as x:
            conta(f"IA: {type(x).__name__} {x}"); espera = 6 * PASSO
            if tela["ia"] and tela["ia"].get("fase") == "baixando":
                mostra(ia={"fase": "parou"})
        time.sleep(espera)


def limpa():
    d = os.path.join(ESTADO, "guardadas"); agora = time.time()
    for n in os.listdir(d) if os.path.isdir(d) else ():
        if agora - os.stat(os.path.join(d, n)).st_mtime > 30 * 86400:
            shutil.rmtree(os.path.join(d, n))
    for n in os.listdir(S.GUARDA):
        p = os.path.join(S.GUARDA, n)
        if n.endswith(".npy") and agora - os.stat(p).st_mtime > 60 * 86400:
            os.unlink(p)


def nota_minima():
    """Uma vez so: como agora toda legenda e conferida com o som, o Bazarr pode aceitar as de serie com nota 80. Outra escolha e respeitada."""
    if os.path.exists(ESTADO + "/nota.json"):
        return
    if c.baz("system/settings")["general"].get("minimum_score") == 90:
        c.baz("system/settings", [("settings-general-minimum_score", "80")])
    salva("nota.json", {"feito": True})


def main():
    os.umask(0o007); os.makedirs(S.GUARDA, exist_ok=True); os.makedirs(ESTADO, mode=0o700, exist_ok=True); salva("tela.json", tela)     # o que estava na tela era de antes
    for n in os.listdir(T.IA + "/ouvir") if os.path.isdir(T.IA + "/ouvir") else ():
        if n.startswith("tmp"):                              # som deixado por uma parada no meio
            shutil.rmtree(f"{T.IA}/ouvir/{n}", ignore_errors=True)
    lembrados.update(le(ESTADO + "/vistos.json", {}))
    threading.Thread(target=cuida_da_ia, daemon=True).start(); faxina = 0
    while True:
        try:
            nota_minima()
        except (c.Falha, KeyError, TypeError):
            pass                                             # o Bazarr ainda esta ligando
        volta_do_som()
        if time.time() - faxina > 86400:
            faxina = time.time(); limpa()
        time.sleep(PASSO)


if __name__ == "__main__":
    sys.exit(main())
