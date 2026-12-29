"""Quando nao ha legenda brasileira, traduz a original com uma IA que roda no proprio servidor. Sem nenhuma em texto, outra IA ouve o video
e escreve as falas. Nada sai da maquina. Quem traduz (llama.cpp) e quem ouve (whisper.cpp) sao programas separados; aqui ficam os pedidos."""
import json, os, re, subprocess, tempfile, time, urllib.error, urllib.request
import numpy as np
import sincronia as S

IA = os.environ.get("DS_IA", "/trabalho/ia")
TRADUTOR = os.environ.get("DS_TRADUTOR", "http://traduz:8080")
MARCA, LOTE, ANTES, LARGURA = "TRADUZIDA POR IA", 20, 5, 42
ESPERA = float(os.environ.get("DS_PASSO", "2"))
BRASILEIRA = re.compile(r"\.(?:pt-br|pob|pb)(?:\.(?:hi|cc|sdh))?\.srt$", re.I)
abre = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
REGRAS = """Você é um tradutor profissional de legendas de cinema e traduz para o português do Brasil.
Título: %s
Regras:
- Português do Brasil falado e natural: "você", "a gente", "tá", gerúndio ("estou fazendo"). Nunca português de Portugal.
- Traduza o sentido, não palavra por palavra. Adapte gírias, piadas, xingamentos e expressões ao que um brasileiro diria na mesma situação, com a mesma força.
- Frases curtas, fáceis de ler na tela.
- Mantenha nomes próprios. Descrições de som entre colchetes também são traduzidas.
- Uma frase pode continuar na fala seguinte: traduza cada número com a parte que cabe a ele, sem juntar nem pular números.
Responda só com o JSON pedido."""
IGUAIS = {"eng": {"en", "eng"}, "spa": {"es", "spa"}, "fre": {"fr", "fre", "fra"}, "ger": {"de", "ger", "deu"}, "ita": {"it", "ita"}, "jpn": {"ja", "jpn"},
          "kor": {"ko", "kor"}, "chi": {"zh", "chi", "zho"}, "rus": {"ru", "rus"}, "dut": {"nl", "dut", "nld"}, "swe": {"sv", "swe"},
          "nor": {"no", "nor", "nob"}, "pol": {"pl", "pol"}, "tur": {"tr", "tur"}, "ara": {"ar", "ara"}, "hin": {"hi", "hin"}, "hun": {"hu", "hun"}}


def igual(a, b):
    a, b = (a or "").lower(), (b or "").lower()
    return a == b or a[:2] == b[:2] == "da" or any(a in v and b in v for v in IGUAIS.values())


# ---------- legenda original ----------
def falas(txt):
    """[(linha dos tempos, texto limpo, italico, posicao)], sem repeticoes nem desenhos."""
    r, vistas = [], set()
    for b in re.split(r"\n[ \t]*\n", txt.replace("\r", "").strip()):
        l = b.split("\n"); i = next((k for k, x in enumerate(l) if S.TEMPO.search(x)), None)
        if i is None:
            continue
        cru = " ".join(l[i+1:]).strip(); pos = "{\\an8}" if "{\\an8}" in cru else ""
        t = " ".join(re.sub(r"<[^>]*>|\{[^}]*\}|[\x00-\x1f]", " ", cru.replace("\\N", " ")).split())
        tempo = S.TEMPO.search(l[i]).group(0)
        if not re.search(r"[^\W_]", t) or re.fullmatch(r"m [-\d. ]+ [mnlbspc] [-\d. mnlbspc]*", t) or len(t) > 600 or (tempo, t) in vistas:
            continue
        vistas.add((tempo, t)); r.append((tempo, t, bool(re.match(r"(\{[^}]*\})?\s*<i>", cru)) and cru.rstrip().endswith("</i>"), pos))
    return r


def original(video):
    """(texto da legenda de partida, idioma dela), ou (None, idioma do audio) se nao ha uma em texto que sirva.
    Primeiro o idioma do audio, dentro ou ao lado do video; se nao houver, o ingles."""
    dur, fs = S.faixas(video)
    som = [f for f in fs if f.get("codec_type") == "audio"]
    if not som:
        return None, ""
    a = next((f for f in som if f.get("disposition", {}).get("default")), som[0]); lang = (a.get("tags") or {}).get("language", "").lower()
    if lang == "und":
        lang = ""
    for quer in dict.fromkeys((lang, "eng") if lang else ("eng", "")):
        txt = de(video, dur, fs, quer)
        if txt:
            return txt, quer
    return None, lang


COMUNS = {"eng": "the and you that what is of it this have not are", "spa": "que de no el la es y en los por una qué", "fre": "de je est pas le vous la et que les une pour",
          "ger": "ich sie das ist nicht du die und der es wir ein", "ita": "che non di il è la un per sono mi ho una"}


def adivinha(txt):
    """O idioma pelas palavras mais comuns, para o .srt que vem sem idioma no nome. Na duvida, vazio."""
    p = re.findall(r"[^\W\d_]+", re.sub(r"<[^>]*>|\{[^}]*\}", " ", S.TEMPO.sub(" ", txt)).lower())
    if len(p) < 100 or S.lingua(txt):
        return ""
    n = sorted(((sum(x in set(c.split()) for x in p) / len(p), l) for l, c in COMUNS.items()), reverse=True)
    return n[0][1] if n[0][0] > .12 and n[0][0] > 1.3*n[1][0] else ""


def de(video, dur, fs, lang):
    """A legenda em texto nesse idioma. Sem idioma, a primeira de dentro do video."""
    dentro = [f for f in fs if f.get("codec_type") == "subtitle" and f.get("codec_name") in ("subrip", "ass", "ssa", "mov_text", "webvtt")
              and not f.get("disposition", {}).get("forced") and (not lang or igual((f.get("tags") or {}).get("language"), lang))]
    dentro.sort(key=lambda f: bool(re.search(r"sign|song|karaoke|comment", (f.get("tags") or {}).get("title", ""), re.I)))    # so placas e musicas: por ultimo
    for f in dentro[:3]:
        b = S.ff(["/usr/bin/ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", "file:" + video, "-map", f"0:{f['index']}", "-f", "srt", "pipe:1"]).stdout
        txt = b[:S.MAX_LEGENDA].decode("utf-8", "replace"); t = S.tempos(txt)
        if len(t) >= S.MIN_FALAS and t[-1, 1] > dur*.5:
            return txt
    pasta, rad = os.path.dirname(video), os.path.splitext(os.path.basename(video))[0]
    fora = [(n, x, t) for n in sorted(os.listdir(pasta)) if n.startswith(rad + ".") and n.lower().endswith(".srt") and not os.path.islink(os.path.join(pasta, n))
            and lang and (n == rad + n[-4:] or any(igual(p, lang) for p in n[len(rad):-4].split(".") if p)) and (x := S.le_legenda(os.path.join(pasta, n)))
            and (n != rad + n[-4:] or adivinha(x) == lang) and len(t := S.tempos(x)) >= S.MIN_FALAS][:6]
    if fora:
        st = os.stat(video)
        for onde, ref, lido in S.referencias(video, f"{video}|{st.st_ino}|{st.st_size}"):
            if onde != "som do filme":
                continue
            bons = []
            for n, x, t in fora:
                r = S.avalia(ref, t, lido); r["cobre"], r["pula"] = S.cobre(ref, t, r); ok = S.confiavel(r, True)
                print(f"original {ascii(n)}: {'serve' if ok else 'recusada'} (nota {r['nota']:.2f}, cobre {r['cobre']:.0%} do filme)", flush=True)
                if ok:
                    bons.append((r["nota"], S.reescreve(x, r)))
            if bons:
                return max(bons)[1]
    return None


# ---------- traduzir ----------
def pede(regras, f, ks, frio):
    """{numero: traducao} das falas ks, com as anteriores como contexto."""
    a = ks[0]; nomes = [str(k+1) for k in ks]
    t = ("Falas anteriores, só contexto:\n" + "\n".join(x[1] for x in f[max(0, a-ANTES):a]) + "\n\n" if a else "") + "Traduza:\n" + "\n".join(f"{k+1}: {f[k][1]}" for k in ks)
    corpo = {"temperature": frio, "max_tokens": 1100, "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False},
             "response_format": {"type": "json_schema", "json_schema": {"name": "falas", "strict": True, "schema": {
                 "type": "object", "properties": {n: {"type": "string"} for n in nomes}, "required": nomes, "additionalProperties": False}}},
             "messages": [{"role": "system", "content": regras}, {"role": "user", "content": t}]}
    r = urllib.request.Request(TRADUTOR + "/v1/chat/completions", json.dumps(corpo).encode(), {"Content-Type": "application/json"})
    try:
        with abre(r, timeout=1800) as x:                 # sem placa de video, um bloco pode levar minutos
            d = json.load(x)
    except urllib.error.HTTPError as x:
        raise RuntimeError(f"a IA respondeu {x.code}") from None
    r = json.loads(d["choices"][0]["message"]["content"])
    return {k: limpa(r.get(str(k+1), "")) for k in ks}


def limpa(t):
    return " ".join(re.sub(r"<[^>]*>|\{[^}]*\}|[\x00-\x1f]|-->", " ", str(t).replace("\\n", " ").replace(" / ", " ")).split())


def ruim(orig, nova):
    return not nova or len(nova) > 3*len(orig) + 25 or bool(re.match(r"\d+: ", nova))


def quebra(t):
    """No maximo duas linhas, cortadas perto do meio. Dialogos com travessao ficam um por linha."""
    m = re.match(r"^(-\s?.+?[.!?…\"]) (-\s?\S.*)$", t)
    if m:
        return m[1] + "\n" + m[2]
    if len(t) <= LARGURA:
        return t
    p = [i for i, x in enumerate(t) if x == " "]
    return t if not p else (lambda i: t[:i] + "\n" + t[i+1:])(min(p, key=lambda i: abs(i - len(t)/2) - (6 if t[i-1] in ",.;:!?…" else 0)))


def traduz(titulo, f, avisa, extra=""):
    regras = (REGRAS % titulo).replace("\nResponda só", extra + "\nResponda só"); r = {}

    def um(ks):
        for frio in (.3, .6):
            try:
                x = pede(regras, f, ks, frio)
                if sum(ruim(f[k][1], x[k]) for k in ks) <= len(ks)//5:
                    return x
            except (ValueError, KeyError, IndexError, AttributeError):   # resposta cortada ou repetida
                pass
        return {**um(ks[:len(ks)//2]), **um(ks[len(ks)//2:])} if len(ks) > 5 else {}      # um bloco dificil nao derruba os outros
    for a in range(0, len(f), LOTE):
        r.update(um(list(range(a, min(a+LOTE, len(f)))))); avisa(round(100*min(a+LOTE, len(f))/len(f)))
    faltam = [k for k in range(len(f)) if ruim(f[k][1], r.get(k, ""))]
    if len(faltam) <= len(f)*.2:
        for k in faltam:
            try:
                r.update(pede(regras, f, [k], .5))
            except (ValueError, KeyError, IndexError, AttributeError):
                pass
    faltam = [k for k in range(len(f)) if ruim(f[k][1], r.get(k, ""))]
    if len(faltam) > max(1, len(f)*.02):
        raise RuntimeError(f"{len(faltam)} de {len(f)} falas sem traducao")
    for k in faltam:
        r[k] = "" if extra else f[k][1]                      # do que foi ouvido, melhor nada do que uma fala em outra lingua
    return [r[k] for k in range(len(f))]


# ---------- ouvir ----------
OUVIDA = "\n- O texto veio de uma transcrição automática do som: corrija pelo contexto palavras ouvidas errado e mantenha os nomes sempre iguais."
SO_SOM = re.compile(r"(?:[あぁいぃうぅえぇおぉんっはぁアァイィウゥエェオォンッハフヒヘホー〜~\s…・。、!?！？♪-]+|(?:(?:oh+|ah+|uh+|um+|h+m+|m+|huh|ugh|eh|ha)\b[\s.,!?…♪-]*)+)", re.I)
INVENTA = re.compile(r"ご視聴|チャンネル登録|字幕|amara\.org|subtitles? by|thanks? (?:you )?for watching|legendas? pel|legendado por|sous-titr|untertitel", re.I)


def nomes(video):
    """Os nomes proprios mais usados nas legendas dos outros episodios, para o que foi ouvido usar a mesma grafia."""
    pasta, rad = os.path.dirname(video), os.path.splitext(os.path.basename(video))[0]; conta = {}
    if "/series/" not in pasta:
        return ""
    for n in sorted(os.listdir(pasta)):
        if n.lower().endswith(".srt") and not n.startswith(rad + ".") and (f".{MARCA}." in n or BRASILEIRA.search(n)) and not os.path.islink(os.path.join(pasta, n)):
            for x in set(re.findall(r"(?<=[a-zà-ú,] )[A-ZÀ-Ý][a-zà-ÿ]{2,}", " ".join(f[1] for f in falas(S.le_legenda(os.path.join(pasta, n)) or "")))):
                conta[x] = conta.get(x, 0) + 1
    bons = sorted((x for x, c in conta.items() if c >= 2), key=lambda x: (-conta[x], x))[:30]
    return "\n- Nomes que já aparecem nesta série; use exatamente esta grafia quando o som for parecido: " + ", ".join(bons) + "." if bons else ""


def so_falas(txt):
    """Tira do que foi ouvido os gemidos, as musicas sem letra, as repeticoes em serie e as frases que o Whisper costuma inventar no silencio."""
    r, ultimas = [], []
    for tempo, t, *_ in falas(txt):
        if SO_SOM.fullmatch(t) or INVENTA.search(t) or ultimas[-2:] == [t, t]:
            continue
        ultimas.append(t); t = re.sub(r"(.{2,20}?)(?:[\s、,]*\1){3,}", r"\1 \1", re.sub(r"(\D)\1{3,}", r"\1\1", t)); a, b = S.tempos(f"1\n{tempo}\nx\n")[0]; b = min(b, a + max(2.0, min(8.0, 1.5 + len(t)*.12)))
        h = lambda x: "%02d:%02d:%02d,%03d" % (x//3600, x//60 % 60, x % 60, round(x*1000) % 1000)
        r.append(f"{len(r)+1}\n{h(float(a))} --> {h(float(b))}\n{t}\n")
    return "\n".join(r)


def acerta(ditas, voz):
    """Poe cada fala no momento em que foi dita. ditas: [(texto, inicio, fim, [tempo de cada palavra])]; voz: a chance de haver fala, HZ por segundo.
    O tempo que o Whisper da a frase erra ate 10 s perto de silencio ou musica; o de cada palavra, medido a parte, nao."""
    H = S.HZ; f = np.concatenate([[0], (voz > .4).astype(int), [0]]); d = np.diff(f); ini, fim = np.flatnonzero(d == 1)/H, np.flatnonzero(d == -1)/H
    perto = lambda v, t, a, b: (lambda w: float(w[np.abs(w - t).argmin()]) if len(w) else t)(v[(v >= t - a) & (v <= t + b)])
    r = []
    for t, a, b, k in ditas:
        k = list(k)
        while len(k) > 1 and k[1] - k[0] > 1.2:         # o primeiro pedaco costuma grudar no fim da fala anterior
            k.pop(0)
        if k:
            a, b = perto(ini, k[0] - .15, .9, .35), perto(fim, max(k) + .35, .3, .8)
        a = max(a, 0, r[-1][1] + .3 if r else 0); r.append([t, a, max(b, a + .5)])
    for x, y in zip(r, r[1:]):
        x[2] = max(x[1] + .3, min(x[2], y[1]))
    h = lambda x: "%02d:%02d:%02d,%03d" % (x//3600, x//60 % 60, x % 60, min(999, round(x % 1 * 1000)))
    return "\n".join(f"{i+1}\n{h(a)} --> {h(b)}\n{t}\n" for i, (t, a, b) in enumerate(r))


def ouve(video, lang, avisa):
    """(legenda com o que se fala no video, idioma de 2 letras), ou (None, idioma) se quase nao ha falas."""
    dur, fs = S.faixas(video); som = [f for f in fs if f.get("codec_type") == "audio"]
    if not som:
        return None, ""
    a = next((f for f in som if f.get("disposition", {}).get("default")), som[0])
    pasta = IA + "/ouvir"; os.makedirs(pasta, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=pasta) as T:
        def corta(saida, *corte):
            S.ff(["/usr/bin/ffmpeg", "-v", "error", "-y", "-protocol_whitelist", "file,pipe", *corte, "-i", "file:" + video, "-map", f"0:{a['index']}", "-ac", "1", "-ar", "16000", T + saida])

        def whisper(prazo, *args):
            """Deixa o pedido na pasta; quem ouve faz e avisa no arquivo 'fim'. Devolve o que ele contou."""
            for n in ("pedido", "fazendo", "fim", "conta"):
                if os.path.exists(f"{pasta}/{n}"):
                    os.unlink(f"{pasta}/{n}")
            with open(pasta + "/pedido.novo", "w") as x:
                x.write("\n".join((str(int(prazo)), *args)) + "\n")
            os.replace(pasta + "/pedido.novo", pasta + "/pedido"); fim = time.time() + prazo + 120; conta = ""
            while not os.path.exists(pasta + "/fim"):
                if time.time() > fim or not os.path.exists(IA + "/ligada"):
                    raise RuntimeError("a IA que ouve nao respondeu")
                time.sleep(ESPERA)
                try:
                    with open(pasta + "/conta", errors="replace") as x:
                        conta = x.read()
                    if m := re.findall(r"progress = +(\d+)%", conta):
                        avisa(int(m[-1]))
                except OSError:
                    pass
            with open(pasta + "/conta", errors="replace") as x:
                conta = x.read()
            with open(pasta + "/fim") as x:
                if x.read().strip() != "0":
                    raise RuntimeError("a IA que ouve parou: " + " ".join([x for x in conta.split("\n") if "error" in x.lower()][:2]).strip()[:160])
            return conta
        # o idioma por votacao em 4 trechos: a abertura ou uma musica enganam quem so ouve o comeco
        for i in range(4):
            corta(f"/v{i}.wav", "-ss", str(int(dur*(i + 1)/5)), "-t", "28")
        votos = {}
        for l, p in re.findall(r"auto-detected language: (\w+) \(p = ([\d.]+)\)", whisper(300, "-l", "auto", *(x for i in range(4) for x in ("-f", f"{T}/v{i}.wav")))):
            votos[l] = votos.get(l, 0) + float(p)
        dito = next((x for v in IGUAIS.values() if lang in v for x in v if len(x) == 2), "")
        if dito:
            votos[dito] = votos.get(dito, 0) + 1             # o que o proprio video diz tambem conta
        if not votos:
            raise RuntimeError("a IA que ouve nao disse o idioma")
        cod = max(votos, key=votos.get)
        corta("/tudo.wav"); whisper(dur*6 + 1800, "-l", cod, "-f", T + "/tudo.wav", "-ojf", "-of", T + "/tudo", "-pp", "-nfa", "-dtw", "large.v3.turbo")
        with open(T + "/tudo.json", encoding="utf-8", errors="replace") as f:
            ditas = [(" ".join(x["text"].split()), x["offsets"]["from"]/1000, x["offsets"]["to"]/1000,
                      [k["t_dtw"]/100 for k in x["tokens"] if k["t_dtw"] >= 0 and re.search(r"\w", k["text"]) and not k["text"].startswith("[_")])
                     for x in json.load(f)["transcription"] if x["text"].strip()]
    st = os.stat(video); refs = list(S.referencias(video, f"{video}|{st.st_ino}|{st.st_size}"))
    voz = next((ref for onde, ref, _ in refs if onde == "som do filme"), np.zeros(1))
    txt = so_falas(acerta(ditas, voz)); t = S.tempos(txt)
    if len(t) < S.MIN_FALAS:
        return None, cod
    for onde, ref, lido in refs:
        if onde == "som do filme":                           # confere com a outra IA, que so marca onde ha voz
            n = S.avalia(ref, t, lido); print(f"ouvido em {cod}: {len(t)} falas, nota {n['nota']:.2f}, desvio {n['desvio']:.2f} s", flush=True)
            if n["nota"] < .25 or abs(n["desvio"]) > 2:
                raise RuntimeError("o que foi ouvido nao bate com as vozes do video")
    return txt, cod


def monta(f, novas):
    s = [f"{i+1}\n{tempo}\n{pos}{'<i>' if it else ''}{quebra(n)}{'</i>' if it else ''}\n" for i, ((tempo, _, it, pos), n) in enumerate((x, n) for x, n in zip(f, novas) if n)]
    return "\n".join(s) + "\n"
