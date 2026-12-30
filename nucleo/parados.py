"""Downloads que terminaram mas nao entraram na biblioteca: descobre o motivo e oferece sempre uma saida, que a pessoa confirma:
importar com o titulo certo, trocar pela versao nova, procurar outra ou descartar.
Sozinho, faz so duas coisas: descarta o repetido que o proprio programa buscou, e tira do qBittorrent o que a pessoa apagou da biblioteca."""
import difflib, json, os, re, threading, time, unicodedata, urllib.parse
import configura as c, prepara

RITMO = float(os.environ.get("DS_RITMO", "1"))  # so os testes mudam
DEMORA = 60  # segundos: a importacao normal pode estar no meio
REPETIDO = "Você já tem uma versão igual ou melhor"
LINGUAS = {"por": "português", "eng": "inglês", "jpn": "japonês", "spa": "espanhol", "fra": "francês", "fre": "francês", "ita": "italiano",
           "deu": "alemão", "ger": "alemão", "kor": "coreano", "zho": "chinês", "chi": "chinês", "und": "idioma não informado"}
MOTIVOS = [  # (trecho em ingles, motivo, e so problema de nome?)
    (r"sample", "O arquivo parece ser só uma amostra", False),
    (r"free space", "Falta espaço no disco", False),
    (r"dangerous|executable|potentially|unsupported extension|archive", "O download tem um arquivo suspeito ou compactado", False),
    (r"upgrade|already (imported|exist|been)|existing file|same file|cutoff", REPETIDO, False),
    (r"mais de um video", "O download tem mais de um vídeo grande", False),
    (r"no files found|no video", "Não achei vídeo neste download", False),
    (r"valid local path|intermediate path|remote path", "A pasta do download não foi encontrada", False),
    (r"unpack|locked|audio track|runtime|corrupt", "O arquivo parece incompleto ou com defeito", False),
    (r"mismatch|matched to (movie|series) by id|unknown (movie|series)|^movie .*not found in|unable to (parse|identify)|"
     r"invalid (movie|season|episode)|couldn't (be )?parse|not (found|grabbed) .*(movie|series|title)|manual import required",
     "O nome do arquivo é diferente do título oficial", True)]
COMUNS = ("path", "folderName", "quality", "languages", "releaseGroup", "indexerFlags", "downloadId")
trava = threading.RLock()
itens, vistos, prontos = {}, {}, {}  # oferecidos agora; quando apareceram; guardados ha pouco


def busca(prog, rota, **q):
    return c.arr(prog, "/" + rota + ("?" + urllib.parse.urlencode(q) if q else ""))


def motivo(textos):
    """(motivo, e so o nome?). O pior vem primeiro. Texto desconhecido nunca conta como problema de nome."""
    achados = [next(((m, n) for p, m, n in MOTIVOS if re.search(p, t, re.I)), ("", False)) for t in textos]
    pior = next((m for m, n in achados if m and not n), "") or next((m for m, _ in achados if m), "")
    return pior, bool(achados) and all(n for _, n in achados)


def simples(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = re.split(r"\b(?:2160p|1080p|720p|480p|s\d\d)\b", re.sub(r"[^a-z0-9]+", " ", t))[0]
    return re.sub(r"\b(?:the|a|an|movie|o|os|as|untitled)\b|\s+", " ", t).strip()


def rotulo(x):
    return f"{x.get('title') or '?'} ({x['year']})" if x.get("year") else str(x.get("title") or "?")


def reprova(a):
    return [str(r.get("reason") or "") for r in a.get("rejections") or []]


def filme(q, arqs):
    """O filme pedido; sem ele, os mais parecidos da biblioteca que ainda nao tem arquivo."""
    arqs = sorted(arqs, key=lambda a: -(a.get("size") or 0))
    if not arqs:
        return [], ["no files found"]
    if len(arqs) > 1 and (arqs[1].get("size") or 0) > (arqs[0].get("size") or 0) / 2:
        return [], ["mais de um video"]
    a = arqs[0]
    if q.get("movieId"):
        cand = [q.get("movie") or busca("radarr", f"movie/{int(q['movieId'])}")]
    else:
        nome, ano = simples(q.get("title") or ""), re.search(r"\b(?:19|20)\d\d\b", q.get("title") or "")
        pontos = [(difflib.SequenceMatcher(None, nome, simples(rotulo(m))).ratio() + (.1 if ano and str(m.get("year")) == ano[0] else 0), m)
                  for m in busca("radarr", "movie") if not m.get("hasFile")]
        cand = [m for p, m in sorted(pontos, key=lambda x: -x[0]) if p >= .6][:3]
    ops, recusas = [], []
    for m in cand:
        # o proprio Radarr reavalia o arquivo como sendo deste filme
        det = ""
        try:
            r = c.arr("radarr", "/manualimport", "POST", [{**{k: a.get(k) for k in COMUNS}, "id": a.get("id", 0), "movieId": m["id"]}])[0]
        except c.Falha:
            na_fila("radarr")  # se ele caiu, para aqui e tenta de novo; o que ja estava na tela continua
            # nome que ele nao entende, como um sem ano: a conferencia da erro, mas a importacao funciona
            r, det = dict(a), "O Radarr não conseguiu conferir o conteúdo; confirme só se tiver certeza"
            if m.get("hasFile"):
                r["rejections"] = [*(a.get("rejections") or []), {"reason": "existing file"}]
        rec = reprova(r)
        if rec and not motivo(rec)[1]:
            recusas += rec
            continue
        ops.append({"nome": rotulo(m), "detalhe": det, "arquivos": [{**{k: a.get(k) if r.get(k) is None else r[k] for k in COMUNS}, "movieId": m["id"]}]})
    return ops, recusas


def serie(q, arqs):
    """A serie pedida, com os episodios que o Sonarr reconhece em cada arquivo."""
    if not arqs:
        return [], ["no files found"]
    sid = q.get("seriesId") or next((a["series"]["id"] for a in arqs if a.get("series")), None)
    if not sid:
        return [], []
    s, saida, recusas = q.get("series") or busca("sonarr", f"series/{int(sid)}"), [], []
    for a in arqs:
        eps = [e["id"] for e in a.get("episodes") or []] if (a.get("series") or {}).get("id") == sid else []
        if not eps and len(arqs) == 1 and q.get("episodeId"):
            eps = [q["episodeId"]]
        rec = [r for r in reprova(a) if not motivo([r])[1]]
        if rec or not eps:
            recusas += rec
            continue
        saida.append({**{k: a.get(k) for k in (*COMUNS, "releaseType")}, "seriesId": sid, "episodeIds": eps})
    todos = [e for f in saida for e in f["episodeIds"]]
    if not saida or len(set(todos)) != len(todos):  # nada reconhecido, ou dois arquivos para o mesmo episodio
        return [], recusas
    n, fora = len(saida), len(arqs) - len(saida)
    det = f"{n} episódio{'s' if n > 1 else ''}" + (f"; {fora} arquivo{'s ficam' if fora > 1 else ' fica'} de fora" if fora else "")
    return [{"nome": rotulo(s), "detalhe": det, "arquivos": saida}], recusas


def gb(n):
    return f"{n / 1e9:.1f} GB".replace(".", ",")


def versao(x, nome=""):
    """Uma versao em poucas palavras: qualidade, tamanho e audio."""
    som = [i.strip() for i in str((x.get("mediaInfo") or {}).get("audioLanguages") or "").split("/") if i.strip()]
    som = "áudio em " + " e ".join(dict.fromkeys(LINGUAS.get(i, i) for i in som)) if som else "áudio duplo" if re.search(r"dual.?audio", nome, re.I) else ""
    return ", ".join(filter(None, [((x.get("quality") or {}).get("quality") or {}).get("name"), gb(x["size"]) if x.get("size") else "", som]))


def repetido(arqs):
    return bool(arqs) and all(reprova(a) and all(motivo([r])[0] == REPETIDO for r in reprova(a)) for a in arqs)


def troca(prog, q, arqs):
    """O que importar se a pessoa preferir a versao nova, e a comparacao com a atual."""
    saida, atual = [], None
    if prog == "radarr":
        if not q.get("movieId"):
            return [], ""
        a = max(arqs, key=lambda a: a.get("size") or 0)
        saida = [{**{k: a.get(k) for k in COMUNS}, "movieId": q["movieId"]}]
        atual = busca(prog, f"movie/{int(q['movieId'])}").get("movieFile")
    else:
        for a in arqs:
            if not a.get("episodes") or not a.get("series"):
                return [], ""
            saida.append({**{k: a.get(k) for k in (*COMUNS, "releaseType")}, "seriesId": a["series"]["id"], "episodeIds": [e["id"] for e in a["episodes"]]})
        a = arqs[0]
        f = a["episodes"][0].get("episodeFileId")
        atual = busca(prog, f"episodefile/{int(f)}") if f and len(arqs) == 1 else None
    return saida, f"Você tem: {versao(atual)}. Nova: {versao(a, q.get('title') or '')}" if atual else ""


def saidas(porque, tem_alvo, nova=None):
    """Os botoes que resolvem cada caso. A pergunta aparece antes de fazer."""
    if porque == REPETIDO:
        usar = [{"tipo": "troca", "nome": "Usar a nova", "pergunta": "Guardar a nova e apagar a que você tem?", "arquivos": nova}] if nova else []
        return usar + [{"tipo": "descarta", "nome": "Ficar com a que tenho", "pergunta": "Apagar só este download?"}]
    outra = [{"tipo": "outra", "nome": "Procurar outra versão", "pergunta": "Apagar este download e procurar outro?"}] if tem_alvo else []
    return outra + [{"tipo": "descarta", "nome": "Descartar", "pergunta": "Apagar este download, sem procurar outro?"}]


def automatico(prog, did):
    """Foi o programa que escolheu este download? Na duvida, conta como escolha da pessoa."""
    fontes = {str((h.get("data") or {}).get("releaseSource")) for h in busca(prog, "history", page=1, pageSize=50, downloadId=did).get("records") or []
              if h.get("eventType") == "grabbed"}
    return bool(fontes) and fontes <= {"Rss", "Search", "UserInvokedSearch"}


def tira(prog, did, procurar=False):
    """Apaga pelo proprio programa, que tambem apaga do qBittorrent e nao pega o mesmo de novo."""
    achado = na_fila(prog).get(did)
    if not achado:
        return False
    q = achado[1]
    c.arr(prog, f"/queue/{int(q['id'])}?removeFromClient=true&blocklist=true&skipRedownload=true", "DELETE")
    if procurar:
        c.arr(prog, "/command", "POST", {"name": "MoviesSearch", "movieIds": [q["movieId"]]} if prog == "radarr" else {"name": "EpisodeSearch", "episodeIds": q["eps"]})
    return True


def na_fila(prog):
    extra = ({"includeUnknownMovieItems": "true", "includeMovie": "true"} if prog == "radarr"
             else {"includeUnknownSeriesItems": "true", "includeSeries": "true"})
    r, fila = {}, busca(prog, "queue", page=1, pageSize=1000, **extra).get("records") or []
    lembra(prog, fila)
    for q in fila:
        if q.get("downloadId") and not q.get(DONO[prog]) and f"{prog}-{q['downloadId'].lower()}" in conhecidos:
            continue  # a pessoa apagou o titulo; limpa() tira a copia
        est, did = str(q.get("trackedDownloadState") or "").lower(), q.get("downloadId")
        if did and (est == "importblocked" or est == "importpending" and str(q.get("trackedDownloadStatus")).lower() == "warning"):
            # uma temporada vem em varias linhas do mesmo download
            ep = [q["episodeId"]] if q.get("episodeId") else []
            r[did] = (est, {**r[did][1], "episodeId": None, "eps": r[did][1]["eps"] + ep}) if did in r else (est, {**q, "eps": ep})
    return r


def olha(prog):
    agora, achados, novos = time.time(), na_fila(prog), {}
    for did, (est, q) in achados.items():
        id_ = f"{prog}-{did.lower()}"
        visto = vistos.setdefault(id_, agora)
        if est == "importpending" and agora - visto < DEMORA:
            continue
        textos = [m for s in q.get("statusMessages") or [] for m in s.get("messages") or []] or [q.get("errorMessage") or ""]
        marca = (textos, q.get("movieId"), q.get("seriesId"), q.get("episodeId"))
        velho = itens.get(id_)
        if velho and velho["marca"] == marca and agora - velho["olhado"] < 600:
            novos[id_] = velho
            continue
        erro, igual, nova, compara, alvo = "", False, [], "", q.get("movieId") or q["eps"]
        cedo = False
        try:
            arqs = busca(prog, "manualimport", downloadId=did, filterExistingFiles="true") or []
            ops, recusas = (filme if prog == "radarr" else serie)(q, arqs)
            igual = repetido(arqs)
            if igual:
                nova, compara = troca(prog, q, arqs)
                if automatico(prog, did):  # ninguem escolheu este: descarta o novo e fica com o que ja havia
                    cedo = agora - visto < DEMORA * RITMO
                    if not cedo and tira(prog, did):
                        continue
        except (c.Falha, KeyError, TypeError, ValueError, AttributeError) as x:  # um item ruim nao esconde os outros
            na_fila(prog)  # caiu o programa inteiro, e nao so este item? entao nada muda na tela
            ops, recusas, erro = [], [], f"O {c.NOME[prog]} deu erro ao examinar este arquivo. Tento de novo sozinho"
            olhado = agora if str(x) == "sem resposta" else agora - 540  # o que demorou demais espera mais
        if any(m and not n for m, n in (motivo([t]) for t in textos)):  # a fila ja diz que o problema e outro
            ops, recusas = [], recusas or textos
        porque = erro or motivo(recusas or textos)[0] or motivo(textos)[0] or "O programa não conseguiu guardar sozinho"
        if igual:
            ops, porque = [], REPETIDO
        novos[id_] = {"marca": marca, "olhado": olhado if erro else 0 if cedo else agora, "prog": prog, "did": did, "situacao": "parado", "aviso": "",
                      "quieto": cedo, "opcoes": [{"tipo": "importa", **o} for o in ops] + saidas(porque, alvo, nova), "motivo": porque, "dica": compara,
                      "nome": str(q.get("title") or "?")[:200]}
    with trava:
        for k in [k for k, v in itens.items() if v["prog"] == prog and k not in novos and v["situacao"] != "importando"]:
            del itens[k]
        for k, v in novos.items():
            if itens.get(k, {}).get("situacao") != "importando":
                itens[k] = v
        for k in [k for k in vistos if k.startswith(prog + "-") and k not in {f"{prog}-{d.lower()}" for d in achados}]:
            del vistos[k]


def resumo():
    """O que a tela pode saber: nada de pastas nem chaves."""
    with trava:
        for k in [k for k, v in prontos.items() if time.time() - v["quando"] > 300]:
            del prontos[k]
        r = [{"id": k, "programa": c.NOME[v["prog"]], "nome": v["nome"], "motivo": v["motivo"], "situacao": v["situacao"], "aviso": v["aviso"], "fazendo": v.get("fazendo", ""), "dica": v["dica"],
              "opcoes": [{"tipo": o["tipo"], "nome": o["nome"], "detalhe": o.get("detalhe", ""), "pergunta": o.get("pergunta", "")} for o in v["opcoes"]]}
             for k, v in itens.items() if k not in prontos and not v["quieto"]][:20]
        return r + [{"id": k, "nome": v["nome"], "situacao": "guardado", "texto": v.get("texto", "")} for k, v in prontos.items()]


def pronto(id_, nome, texto=""):
    with trava:
        prontos[id_] = {"nome": nome, "quando": time.time(), "texto": texto}
        itens.pop(id_, None)


def faz(id_, v, op, pausa=2):
    if op["tipo"] in ("importa", "troca"):
        return importa(id_, v, op, pausa)
    try:
        tira(v["prog"], v["did"], op["tipo"] == "outra")
        for _ in range(10):  # quem confirma e a fila
            if v["did"] not in na_fila(v["prog"]):
                return pronto(id_, v["nome"], "Apagado. Já estou procurando outra versão." if op["tipo"] == "outra" else "Apagado.")
            time.sleep(pausa * RITMO)
    except (c.Falha, KeyError, TypeError, ValueError, AttributeError):
        pass
    with trava:
        v.update(situacao="parado", aviso="Não deu certo. Tente de novo daqui a pouco.")


def importa(id_, v, op, pausa=2):
    aviso = "O programa não aceitou. Veja nele o que falta."
    try:
        cmd = c.arr(v["prog"], "/command", "POST", {"name": "ManualImport", "importMode": "auto", "files": op["arquivos"]})
        fim = time.time() + 1800  # copiar um filme grande pode demorar
        while str(busca(v["prog"], f"command/{int(cmd['id'])}").get("status")).lower() in ("queued", "started"):
            if time.time() > fim:
                aviso = "Está demorando demais. Veja no programa."
                break
            time.sleep(pausa)
        for _ in range(5):  # o comando termina "bem" mesmo sem importar: quem confirma e a fila
            if v["did"] not in na_fila(v["prog"]):
                return pronto(id_, v["nome"] if op["tipo"] == "troca" else op["nome"])
            time.sleep(pausa)
    except (c.Falha, KeyError, TypeError, ValueError, AttributeError):
        pass
    with trava:
        v.update(situacao="parado", aviso=aviso)


def pede_importar(id_, n, nome):
    """So aceita exatamente o que foi oferecido na tela, uma vez."""
    with trava:
        v = itens.get(id_) if isinstance(id_, str) else None
        if not v or v["quieto"] or v["situacao"] != "parado" or type(n) is not int or not 0 <= n < len(v["opcoes"]) or v["opcoes"][n]["nome"] != nome:
            return False
        v.update(situacao="importando", aviso="", fazendo="" if v["opcoes"][n]["tipo"] in ("importa", "troca") else "Apagando o download…")
    threading.Thread(target=faz, args=(id_, v, v["opcoes"][n]), daemon=True).start()
    return True


# ---- o que a pessoa apagou da biblioteca sai tambem do qBittorrent ----

DONO = {"radarr": "movieId", "sonarr": "seriesId"}
MEMORIA = os.path.join(prepara.CONFIG, "inicio", "conhecidos.json")
AJUSTADOS = os.path.join(prepara.CONFIG, "inicio", "ajustados.json")
LIMPA = 60  # segundos entre duas olhadas
conhecidos, lidos, sumidos = {}, set(), {}  # "programa-hash" -> [titulo, quando foi visto]; o que ja foi lido; hash -> quando sumiu


def qbit(rota, corpo=None):
    return c.certo(c.pede(c.BASES["qbittorrent"] + "/api/v2/" + rota, "GET" if corpo is None else "POST", corpo,
                          {"Authorization": "Bearer " + (prepara.le_chave("qbittorrent") or "")}, forma=True, tempo=30))


def lembra(prog, registros, historia=False):
    """Ao apagar um titulo, o programa esquece tambem o historico. Por isso fica guardado aqui de que titulo era cada download."""
    agora = time.time()
    with trava:
        if "arquivo" not in lidos:
            try:
                with open(MEMORIA, encoding="utf-8") as f:
                    conhecidos.update({str(k): [int(v[0]), float(v[1])] for k, v in json.load(f).items()})
            except (OSError, ValueError, TypeError, AttributeError, IndexError):
                pass
            lidos.add("arquivo")
    if historia or prog not in lidos:  # o que entra rapido na biblioteca nem aparece na fila: so o historico conta. A fila vale mais
        antigos = busca(prog, "history", page=1, pageSize=100 if prog in lidos else 1000, sortKey="date", sortDirection="descending").get("records") or []
        registros = antigos[::-1] + registros
        lidos.add(prog)
    with trava:
        novos = {f"{prog}-{q['downloadId'].lower()}": q[DONO[prog]] for q in registros if q.get("downloadId") and q.get(DONO[prog])}
        novos = {k: [i, agora] for k, i in novos.items() if k not in conhecidos or conhecidos[k][0] != i or agora - conhecidos[k][1] > 86400}
        if not novos:
            return
        conhecidos.update(novos)
        for k in [k for k, v in conhecidos.items() if agora - v[1] > 180 * 86400]:
            del conhecidos[k]
        try:
            prepara.grava_novo(MEMORIA, json.dumps(conhecidos))
        except OSError:
            pass  # disco cheio: continua valendo enquanto a pagina estiver ligada


def tem_video(prog, titulo, h, pastas):
    """Dos videos que este download pos na biblioteca, resta algum, o mesmo ou um melhor? None: ele nunca pos nenhum."""
    eventos = [e for e in busca(prog, "history", page=1, pageSize=1000, downloadId=h.upper()).get("records") or [] if e.get("eventType") == "downloadFolderImported"]
    if not eventos:
        return None
    if prog == "radarr":
        arqs = [busca(prog, f"movie/{int(titulo)}").get("movieFile")]
    else:
        eps = {e.get("episodeId") for e in eventos}
        quais = {e.get("episodeFileId") for e in busca(prog, "episode", seriesId=titulo) if e["id"] in eps}
        arqs = [f for f in busca(prog, "episodefile", seriesId=titulo) if f["id"] in quais]
    for f in filter(None, arqs):  # o programa pode ainda nao saber que o arquivo foi apagado: olha a pasta
        pasta = os.path.dirname(f["path"]) + "/"
        if pasta not in pastas:
            pastas[pasta] = {x.get("path"): x.get("size") for x in busca(prog, "filesystem", path=pasta, includeFiles="true").get("files") or []}
        if pastas[pasta].get(f["path"]) == f["size"]:
            return True
    return False


def apagou(prog, tors):
    """Downloads cujo titulo ou cujos videos a pessoa apagou. Na duvida, nenhum."""
    fila = busca(prog, "queue", page=1, pageSize=1000).get("records") or []
    lembra(prog, fila, True)
    if not all(r.get("accessible") for r in busca(prog, "rootfolder") or [{}]):
        return []  # disco fora do ar nao e biblioteca apagada
    titulos = {x["id"] for x in busca(prog, "movie" if prog == "radarr" else "series")}
    meus = {}
    for t in tors:
        h = str(t["hash"]).lower()
        if t.get("category") == prog and f"{prog}-{h}" in conhecidos:
            meus[h] = (t, conhecidos[f"{prog}-{h}"][0])
    if not titulos and len({i for _, i in meus.values()}) > 1:
        return []  # o programa perdeu tudo de uma vez: nao foi a pessoa
    na_vez = {str(q.get("downloadId")).lower() for q in fila}
    sem_titulo, sem_video, pastas, restam = [], [], {}, 0
    for h, (t, i) in meus.items():
        if i not in titulos:
            sem_titulo.append(h)
        elif (t.get("progress") or 0) >= 1 and h not in na_vez:
            tem = tem_video(prog, i, h, pastas)
            restam += tem is True
            if tem is False:
                sem_video.append((h, i))
    if len({i for _, i in sem_video}) > 3 and not restam:
        return sem_titulo  # todos os videos sumiram juntos: parece defeito
    return sem_titulo + [h for h, _ in sem_video]


def limpa():
    """So apaga depois de conferir duas vezes, com um intervalo no meio."""
    agora, tors, ainda = time.time(), qbit("torrents/info"), set()
    for prog in DONO:
        for h in apagou(prog, tors):
            if agora - sumidos.setdefault(h, agora) < LIMPA * RITMO * .9:
                ainda.add(h)
                continue
            qbit("torrents/delete", {"hashes": h, "deleteFiles": "true"})
    for h in [h for h in sumidos if h not in ainda]:
        del sumidos[h]


def nao_rebaixa():
    """Uma vez por programa: o que a pessoa apaga deixa de ser procurado. Quem desligar isso nele fica como escolheu."""
    try:
        with open(AJUSTADOS, encoding="utf-8") as f:
            feitos = list(json.load(f))
    except (OSError, ValueError, TypeError):
        feitos = []
    for prog, campo in (("radarr", "autoUnmonitorPreviouslyDownloadedMovies"), ("sonarr", "autoUnmonitorPreviouslyDownloadedEpisodes")):
        if prog not in feitos:
            d = busca(prog, "config/mediamanagement")
            if not d[campo]:
                c.arr(prog, f"/config/mediamanagement/{int(d['id'])}", "PUT", d | {campo: True})
            feitos.append(prog)
            prepara.grava_novo(AJUSTADOS, json.dumps(feitos))


def cuida_dos_apagados():
    while True:
        time.sleep(LIMPA * RITMO)
        try:
            nao_rebaixa()
            limpa()
        except (c.Falha, KeyError, TypeError, ValueError, AttributeError, OSError):
            sumidos.clear()  # algum programa nao respondeu: a contagem recomeca
