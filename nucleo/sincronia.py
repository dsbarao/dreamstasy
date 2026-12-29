"""Compara uma legenda com o video e acerta o tempo dela.
Referencia: uma legenda de texto de dentro do video ou, se nao servir, os momentos de fala ouvidos no som.
A deteccao de fala usa os pesos do Silero VAD (licenca MIT em LICENCA-silero-vad.txt)."""
import hashlib, json, os, re, stat, subprocess, tempfile
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np

GUARDA = os.environ.get("DS_SOM", "/trabalho/som")      # o que ja foi lido de cada video, para nao ler de novo
PESOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fala.npz")
PT = {"pt", "por", "pob", "pb", "pt-br", "ptbr", "pt_br", "pt-pt", "portuguese", "portugues"}
GRANDE = int(os.environ.get("DS_GRANDE", str(4 * 1024**3)))   # acima disso, primeiro le so 6 pedacos do video
PEDACO = 240
MAX_LEGENDA, MIN_FALAS = 5 * 1024**2, 30
HZ, MAX_DESVIO, PORCAO = 20, 120, 13
F = 24000 / 1001
ESCALAS = sorted({1.0, 24/F, F/24, 25/24, 24/25, 25/F, F/25})
TEMPO = re.compile(r"(\d{1,3}):(\d\d):(\d\d)[,.](\d{3})[ \t]*-->[ \t]*(\d{1,3}):(\d\d):(\d\d)[,.](\d{3})")


# ---------- legendas ----------
def le_legenda(caminho):
    fd = os.open(caminho, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_LEGENDA:
            return None
        b = f.read(MAX_LEGENDA)
    for c in ("utf-16",) if b[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return b.decode(c)
        except UnicodeDecodeError:
            pass


def tempos(txt):
    v = [[int(x) for x in m.groups()] for m in TEMPO.finditer(txt or "")]
    t = np.array([[a*3600+b*60+c+d/1000, e*3600+f*60+g+h/1000] for a, b, c, d, e, f, g, h in v]).reshape(-1, 2)
    return t[(t[:, 1] > t[:, 0]) & (t[:, 1] - t[:, 0] < 30) & (t[:, 1] < 12*3600)]


PALAVRAS = set("que não de para com uma você isso está mas bem como mais por ele ela estou tudo aqui foi meu minha são também já".split())
BRASIL = re.compile(r"\b(você|vocês|a gente|pra|pras|pro|pros|né|cara|caras|tá|tô|ônibus|celular|banheiro|garoto|garota|equipe|sorvete|trem|"
                    r"(?:est(?:ou|á|ão|amos|ava|avam)|tá|tô) (?:\w+ )?\w{2,}(?:ando|endo|indo))\b", re.I)
PORTUGAL = re.compile(r"\b(connosco|convosco|contigo|telemóvel|autocarro|equipa|facto|miúd[oa]s?|raparigas?|estás|estejas|gajos?|ya|"
                      r"percebes|percebeste|apanhar|comboio|casa de banho|pequeno-almoço|vós|"
                      r"(?:est(?:ou|ás|á|ão|amos|ava|avam)) (?:\w+ )?a \w+[aei]r|\w+ámos)\b", re.I)
PRONOME = re.compile(r"\b\w+-(?:me|te|se|lhe|nos|vos)\b", re.I)   # "diga-me": comum em Portugal, mas tambem em filme de epoca


def lingua(txt):
    """'pt-BR', 'pt-PT' ou None (o texto nao e portugues). Na duvida entre os dois, pt-BR."""
    falas = re.sub(r"<[^>]*>|\{[^}]*\}", " ", TEMPO.sub(" ", txt)).lower(); p = re.findall(r"[^\W\d_]+", falas)
    if len(p) < 100 or sum(x in PALAVRAS for x in p) < len(p)*.12 or p.count("não") < len(p)*.004:
        return None
    b, l = len(BRASIL.findall(falas)), len(PORTUGAL.findall(falas)) + len(PRONOME.findall(falas))/4
    return "pt-PT" if l > b else "pt-BR"


def reescreve(txt, r):
    def f(x):
        ms = max(0, round(x*1000))
        return "%02d:%02d:%02d,%03d" % (ms//3600000, ms//60000 % 60, ms//1000 % 60, ms % 1000)

    def troca(m):
        a, b, c, d, e, g, h, i = map(int, m.groups())
        return " --> ".join(f(x*r["escala"] + r["desvio"]) for x in (a*3600+b*60+c+d/1000, e*3600+g*60+h+i/1000))
    return TEMPO.sub(troca, txt)


# ---------- deteccao de fala (Silero VAD em numpy) ----------
def conv(x, w, b, passo, borda):
    if borda:
        x = np.pad(x, ((0, 0), (0, 0), (borda, borda)))
    j = np.lib.stride_tricks.sliding_window_view(x, w.shape[2], 2)[:, :, ::passo]
    j = j.transpose(0, 2, 1, 3).reshape(x.shape[0]*j.shape[2], -1)
    y = np.dot(j, np.ascontiguousarray(w.reshape(len(w), -1).T))   # contiguo: 8x mais rapido com o BLAS simples
    return y.reshape(x.shape[0], -1, len(w)).transpose(0, 2, 1) + b[None, :, None]


def sig(x):
    return 1 / (1 + np.exp(-x))


class Fala:
    """Recebe o som em 32 trechos lado a lado e devolve a chance de haver fala a cada 32 ms."""
    Q, C = 512, 64

    def __init__(self):
        with np.load(PESOS, allow_pickle=False) as z:
            self.W = {k: np.ascontiguousarray(v.T) if k in ("ih", "hh") else v for k, v in z.items()}
        self.janela = (.5 - .5*np.cos(2*np.pi*np.arange(256)/256)).astype(np.float32)

    def __call__(self, x, lote=32):
        W, Q, C = self.W, self.Q, self.C
        n = len(x)//Q; por = -(-n//lote)
        x = np.pad(np.pad(x[:n*Q], (0, (por*lote-n)*Q)).reshape(lote, por*Q), ((0, 0), (C, 0)))
        h = c = np.zeros((lote, 128), np.float32); sai = np.zeros((lote, por), np.float32)
        for ini in range(0, por, 32):
            ks = range(ini, min(ini+32, por))
            q = np.stack([x[:, k*Q:k*Q+Q+C] for k in ks]).reshape(-1, Q+C).astype(np.float32) / 32768
            q = np.lib.stride_tricks.sliding_window_view(np.pad(q, ((0, 0), (0, 64)), "reflect"), 256, 1)[:, ::128]
            y = np.abs(np.fft.rfft(q*self.janela, axis=2)).astype(np.float32).transpose(0, 2, 1)
            for i, p in enumerate((1, 2, 2, 1)):
                y = np.maximum(conv(y, W[f"w{i}"], W[f"b{i}"], p, 1), 0)
            y = (y[:, :, 0] @ W["ih"] + W["bih"]).reshape(len(ks), lote, -1)
            for k, e in zip(ks, y):
                i, f, g, o = np.split(e + h @ W["hh"] + W["bhh"], 4, 1)
                c = sig(f)*c + sig(i)*np.tanh(g); h = sig(o)*np.tanh(c)
                sai[:, k] = sig(np.maximum(h, 0) @ W["dw"][0, :, 0] + W["db"][0])
        return sai.reshape(-1)[:n]


# ---------- comparacao ----------
def sinal(t, n):
    s = np.zeros(n, np.float32)
    for a, b in t:
        i, j = int(round(a*HZ)), int(round(b*HZ))
        if j > 0 and i < n:
            s[max(i, 0):max(j, 0)] = 1
    return s


def correl(ref, s, lido=None):
    """Correlacao normalizada (-1 a 1) para cada desvio; com 'lido', so conta os trechos lidos do video."""
    n = len(ref); m = 1 << int(np.ceil(np.log2(2*n))); k = MAX_DESVIO*HZ
    S = np.conj(np.fft.rfft(s, m))

    def desliza(x):
        c = np.fft.irfft(np.fft.rfft(x, m) * S, m)
        return np.concatenate([c[-k:], c[:k+1]])
    if lido is None:
        lido = np.ones(n, np.float32)
    q = max(float(lido.sum()), 1); a = (ref - float((ref*lido).sum())/q) * lido
    soma = desliza(lido)                                 # s vale 0 ou 1, entao soma = soma dos quadrados
    return desliza(a) / (np.sqrt((a*a).sum() * np.maximum(soma - soma*soma/q, 1)) + 1e-9), np.arange(-k, k+1)/HZ


def avalia(ref, t, lido=None):
    n = len(ref); melhor = None
    for esc in ESCALAS:
        c, d = correl(ref, sinal(t*esc, n), lido); i = int(c.argmax())
        r = dict(nota=float(c[i]), folga=float(c[i] - c[np.abs(d - d[i]) > 2].max()), escala=esc, desvio=float(d[i]))
        if melhor is None or r["nota"] > melhor["nota"] + 0.005:
            melhor = r
    # cada trecho precisa concordar com o ajuste geral; se nao, a legenda e de outra versao do filme
    s = sinal(t*melhor["escala"] + melhor["desvio"], n); enc = []
    if lido is not None:
        b = np.flatnonzero(np.diff(np.pad(lido, 1)))
        for x, y in zip(b[::2], b[1::2]):
            um = np.zeros(n, np.float32); um[x:y] = 1; c, d = correl(ref, s, um)
            enc.append(float(c[np.abs(d) <= .35].max() / max(c[np.abs(d) <= 60].max(), 1e-6)))
        melhor["pior"] = min(enc) if enc else 0.0
        return melhor
    o = np.sort(t[:, 0])*melhor["escala"] + melhor["desvio"]; partes = int(np.clip(len(t)//PORCAO, 3, 12))
    q = [0, *(int(np.clip(x*HZ, 0, n)) for x in np.quantile(o, np.arange(1, partes)/partes)), int(np.clip((o[-1]+5)*HZ, 0, n))]
    for a, b in zip(q, q[1:]):
        if b - a < HZ:
            enc.append(0.0); continue
        x = np.zeros(n, np.float32); x[a:b] = s[a:b] - s[a:b].mean()
        c, d = correl(ref, x)
        enc.append(float(c[np.abs(d) <= .35].max() / max(c[np.abs(d) <= 60].max(), 1e-6)))
    melhor["pior"] = min(enc)
    return melhor


def cobre(ref, t, r):
    """Dos blocos de 3 minutos em que se fala: em que parte deles a legenda tem falas (0 a 1) e quantos ela pula."""
    b = 180*HZ; n = len(ref)//b*b; s = sinal(t*r["escala"] + r["desvio"], len(ref))
    fala, leg = ref[:n].reshape(-1, b).mean(1), s[:n].reshape(-1, b).mean(1)
    tem = fala > .10
    ok = leg[tem] > fala[tem]*.2
    return (float(ok.mean()), int((~ok).sum())) if tem.any() else (0.0, 99)


def confiavel(r, som, rapida=False):   # na leitura em pedacos exige mais; na duvida, le o video inteiro
    inteira = r.get("cobre", 1) >= .90 or som and r.get("pula", 0) <= 1    # pelo som, um bloco pode ser so musica
    return inteira and r["nota"] >= .40 and r["folga"] >= (.03 if som else .10) and r["pior"] >= (.80 if rapida else .60)


# ---------- video ----------
def ff(args, **k):
    return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3000, **k)


def faixas(video):
    d = json.loads(ff(["/usr/bin/ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
                       "format=duration:stream=index,codec_type,codec_name:stream_disposition=forced,default:stream_tags=language,title",
                       "-of", "json", "file:" + video]).stdout or b"{}")
    return float(d.get("format", {}).get("duration") or 0), d.get("streams", [])


def pedacos(dur):
    return [int(dur*x) for x in (.06, .22, .38, .54, .70, .84)]


def extrai_pedaco(video, indice, a):
    """So os horarios das falas de um pedaco. O ffprobe para de ler no fim dele; o ffmpeg seguiria ate o fim do video."""
    d = json.loads(ff(["/usr/bin/ffprobe", "-v", "error", "-protocol_whitelist", "file", "-read_intervals", f"{a}%{a + PEDACO}", "-select_streams",
                       str(indice), "-show_entries", "packet=pts_time,duration_time,size", "-of", "json", "file:" + video]).stdout or b"{}")
    t = [(float(p["pts_time"]), float(p["duration_time"])) for p in d.get("packets", []) if "pts_time" in p and "duration_time" in p and int(p.get("size", 0)) > 2]
    return np.array([(x, x + y) for x, y in t if 0 < y < 30 and a <= x < a + PEDACO]).reshape(-1, 2)


def extrai(video, indice):
    b = ff(["/usr/bin/ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", "file:" + video,
            "-map", f"0:{indice}", "-f", "srt", "pipe:1"]).stdout
    return tempos(b[:MAX_LEGENDA].decode("utf-8", "replace"))


def referencias(video, chave):
    """Gera (nome, sinal, trechos lidos), da mais rapida para a mais lenta. O que foi lido fica guardado."""
    dur, fs = faixas(video)
    if not 60 < dur < 12*3600:
        return
    n = int((dur + MAX_DESVIO)*HZ); base = os.path.join(GUARDA, hashlib.sha256(chave.encode()).hexdigest()[:24])
    txt = [f for f in fs if f.get("codec_type") == "subtitle" and f.get("codec_name") in ("subrip", "ass", "ssa", "mov_text", "webvtt")
           and not f.get("disposition", {}).get("forced")][:3]
    if txt and os.stat(video).st_size > GRANDE and dur > 12*PEDACO and not os.path.exists(base + "-t.npy"):
        if os.path.exists(base + "-p.npy"):
            t = np.load(base + "-p.npy", allow_pickle=False)
        else:
            t = np.concatenate([extrai_pedaco(video, txt[0]["index"], a) for a in pedacos(dur)])
            np.save(base + "-p.npy", t)
        lido = sinal([(a + 5, a + PEDACO - 5) for a in pedacos(dur)], n)
        if len(t) >= 3*MIN_FALAS:
            yield "legenda do video, em pedacos", sinal(t, n) * lido, lido
    for f in txt:
        t = np.load(base + "-t.npy", allow_pickle=False) if os.path.exists(base + "-t.npy") else extrai(video, f["index"])
        if len(t) >= MIN_FALAS and t[-1, 1] > dur*.5:
            np.save(base + "-t.npy", t)
            yield "legenda do video", sinal(t, n), None
            break
    som = [f for f in fs if f.get("codec_type") == "audio"]
    if not som:
        return
    guardado = base + ".npy"
    if os.path.exists(guardado):
        v = np.load(guardado, allow_pickle=False).astype(np.float32) / 255
    else:
        f = next((x for x in som if x.get("disposition", {}).get("default")), som[0])
        b = ff(["/usr/bin/ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", "file:" + video, "-map", f"0:{f['index']}",
                "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"]).stdout
        x = np.frombuffer(b[:len(b)//2*2], np.int16)
        if len(x) < 16000*60:
            return
        p = Fala()(x); v = np.interp(np.arange(int(len(x)/16000*HZ))/HZ, (np.arange(len(p))+.5)*512/16000, p).astype(np.float32)
        np.save(guardado, np.round(v*255).astype(np.uint8))
    yield "som do filme", np.pad(v, (0, max(0, n-len(v))))[:n], None


def grava(destino, txt):
    tmp = destino + f".{os.getpid()}.tmp"
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o664), "w", encoding="utf-8") as f:
            f.write(txt); os.fchmod(f.fileno(), 0o664)          # quem assiste e quem cuida da pasta tambem leem
        os.replace(tmp, destino)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def de_dentro(video):
    """A legenda brasileira completa que ja vem dentro do video, ou None. Le o arquivo uma vez so, mesmo com varias faixas em portugues."""
    dur, fs = faixas(video)
    fs = [f for f in fs if f.get("codec_type") == "subtitle" and f.get("codec_name") in ("subrip", "ass", "ssa", "mov_text", "webvtt")
          and not f.get("disposition", {}).get("forced") and (f.get("tags", {}).get("language") or "").lower() in PT
          and not re.search(r"for[cç]ed|for[cç]ad|songs?|signs?|coment", f.get("tags", {}).get("title") or "", re.I)][:4]
    if not fs:
        return None
    with tempfile.TemporaryDirectory(dir=GUARDA) as d:
        r = ff(["/usr/bin/ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", "file:" + video,
                *(x for f in fs for x in ("-map", f"0:{f['index']}", "-f", "srt", f"file:{d}/{f['index']}.srt"))])
        if r.returncode:
            raise OSError("nao consegui tirar a legenda de dentro do video")
        lidas = []
        for f in fs:
            txt = le_legenda(f"{d}/{f['index']}.srt") or ""; t = tempos(txt)
            if len(t) >= MIN_FALAS and t[-1, 1] > dur*.5 and lingua(txt) == "pt-BR":
                nome = f.get("tags", {}).get("title") or ""
                lidas.append((bool(re.search(r"\bbr\b|bra[sz]il", nome, re.I)), not re.search(r"\b(?:sdh|cc|hi)\b", nome, re.I), len(t), txt))
    return max(lidas)[3] if lidas else None
