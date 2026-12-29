"""Downloads que terminaram mas nao entraram na biblioteca: descobre o motivo e, a pedido, importa com o titulo certo.
So oferece importar quando o unico problema e o nome. Amostra, repetido, falta de espaco ou arquivo suspeito sao so avisados."""
import difflib, re, threading, time, unicodedata, urllib.parse
import configura as c

DEMORA = 60  # segundos: a importacao normal pode estar no meio
MOTIVOS = [  # (trecho em ingles, motivo, e so problema de nome?)
    (r"sample", "O arquivo parece ser só uma amostra", False),
    (r"free space", "Falta espaço no disco", False),
    (r"dangerous|executable|potentially|unsupported extension|archive", "O download tem um arquivo suspeito ou compactado", False),
    (r"upgrade|already (imported|exist|been)|existing file|same file|cutoff", "Você já tem uma versão igual ou melhor", False),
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


def na_fila(prog):
    extra = ({"includeUnknownMovieItems": "true", "includeMovie": "true"} if prog == "radarr"
             else {"includeUnknownSeriesItems": "true", "includeSeries": "true"})
    r = {}
    for q in busca(prog, "queue", page=1, pageSize=200, **extra).get("records") or []:
        est, did = str(q.get("trackedDownloadState") or "").lower(), q.get("downloadId")
        if did and (est == "importblocked" or est == "importpending" and str(q.get("trackedDownloadStatus")).lower() == "warning"):
            # uma temporada vem em varias linhas do mesmo download
            r[did] = (est, {**r[did][1], "episodeId": None}) if did in r else (est, q)
    return r


def olha(prog):
    agora, achados, novos = time.time(), na_fila(prog), {}
    for did, (est, q) in achados.items():
        id_ = f"{prog}-{did.lower()}"
        if est == "importpending" and agora - vistos.setdefault(id_, agora) < DEMORA:
            continue
        textos = [m for s in q.get("statusMessages") or [] for m in s.get("messages") or []] or [q.get("errorMessage") or ""]
        marca = (textos, q.get("movieId"), q.get("seriesId"), q.get("episodeId"))
        velho = itens.get(id_)
        if velho and velho["marca"] == marca and agora - velho["olhado"] < 600:
            novos[id_] = velho
            continue
        erro = ""
        try:
            arqs = busca(prog, "manualimport", downloadId=did, filterExistingFiles="true") or []
            ops, recusas = (filme if prog == "radarr" else serie)(q, arqs)
        except (c.Falha, KeyError, TypeError, ValueError, AttributeError) as x:  # um item ruim nao esconde os outros
            na_fila(prog)  # caiu o programa inteiro, e nao so este item? entao nada muda na tela
            ops, recusas, erro = [], [], f"O {c.NOME[prog]} deu erro ao examinar este arquivo. Tento de novo sozinho"
            olhado = agora if str(x) == "sem resposta" else agora - 540  # o que demorou demais espera mais
        if any(m and not n for m, n in (motivo([t]) for t in textos)):  # a fila ja diz que o problema e outro
            ops, recusas = [], recusas or textos
        novos[id_] = {"marca": marca, "olhado": olhado if erro else agora, "prog": prog, "did": did, "opcoes": ops, "situacao": "parado", "aviso": "",
                      "motivo": erro or motivo(recusas or textos)[0] or motivo(textos)[0] or "O programa não conseguiu guardar sozinho",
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
        r = [{"id": k, "programa": c.NOME[v["prog"]], "nome": v["nome"], "motivo": v["motivo"], "situacao": v["situacao"], "aviso": v["aviso"],
              "opcoes": [{"nome": o["nome"], "detalhe": o["detalhe"]} for o in v["opcoes"]]} for k, v in itens.items() if k not in prontos][:20]
        return r + [{"id": k, "nome": v["nome"], "situacao": "guardado"} for k, v in prontos.items()]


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
                with trava:
                    prontos[id_] = {"nome": op["nome"], "quando": time.time()}
                    itens.pop(id_, None)
                return
            time.sleep(pausa)
    except (c.Falha, KeyError, TypeError, ValueError, AttributeError):
        pass
    with trava:
        v.update(situacao="parado", aviso=aviso)


def pede_importar(id_, n, nome):
    """So aceita exatamente o que foi oferecido na tela, uma vez."""
    with trava:
        v = itens.get(id_) if isinstance(id_, str) else None
        if not v or v["situacao"] != "parado" or type(n) is not int or not 0 <= n < len(v["opcoes"]) or v["opcoes"][n]["nome"] != nome:
            return False
        v.update(situacao="importando", aviso="")
    threading.Thread(target=importa, args=(id_, v, v["opcoes"][n]), daemon=True).start()
    return True
