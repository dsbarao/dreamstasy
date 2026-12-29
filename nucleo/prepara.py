"""Roda antes dos programas: cria as pastas, as chaves e os ajustes iniciais. Nunca mostra uma chave.
Pode rodar de novo: o que ja existe e respeitado."""
import base64, hashlib, os, re, secrets, string, sys

CONFIG = os.environ.get("DS_CONFIG", "/config")
DADOS = os.environ.get("DS_DADOS", "/dados")
PORTAS = {"radarr": 7878, "prowlarr": 9696}
PASTAS = ("downloads", "downloads/incompletos", "biblioteca", "biblioteca/filmes")
# O Jellyfin ignora uma biblioteca vazia e nao veria o primeiro filme: este arquivo evita isso.
AVISO = """Coloque aqui os seus filmes, cada um na propria pasta:

    Nome do Filme (2010)/Nome do Filme (2010).mkv

Os filmes pedidos no Radarr chegam sozinhos. Mantenha este arquivo aqui.
"""
QBIT = "qbittorrent/qBittorrent/qBittorrent.conf"

ARR = """<Config>
  <BindAddress>*</BindAddress>
  <Port>{porta}</Port>
  <ApiKey>{chave}</ApiKey>
  <AuthenticationMethod>Forms</AuthenticationMethod>
  <AuthenticationRequired>Enabled</AuthenticationRequired>
  <LogLevel>info</LogLevel>
  <AnalyticsEnabled>False</AnalyticsEnabled>
  <UpdateMechanism>Docker</UpdateMechanism>
</Config>
"""
CONF = r"""[BitTorrent]
Session\DefaultSavePath=/dados/downloads
Session\TempPath=/dados/downloads/incompletos
Session\TempPathEnabled=true

[LegalNotice]
Accepted=true

[Network]
PortForwardingEnabled=false

[Preferences]
WebUI\LocalHostAuth=true
WebUI\Port=8080
WebUI\UseUPnP=false

[WebUI]
APIKey={chave}
Password_PBKDF2="@ByteArray({senha})"
Username=provisorio
"""


def chave_qbit():
    return "qbt_" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(28))


def senha_qbit(senha):
    sal = os.urandom(16)
    b = lambda x: base64.b64encode(x).decode()
    return b(sal) + ":" + b(hashlib.pbkdf2_hmac("sha512", senha.encode(), sal, 100000))


def grava_novo(caminho, texto):
    """Grava inteiro ou nada, legivel so pelo dono."""
    os.makedirs(os.path.dirname(caminho), mode=0o700, exist_ok=True)
    fd = os.open(caminho + ".novo", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.replace(caminho + ".novo", caminho)


def le_chave(programa, config=None):
    """Chave de um programa, lida do arquivo dele. None se ainda nao houver."""
    arq, regra = ((QBIT, r'(?m)^APIKey="?(qbt_[A-Za-z0-9]{28})"?\s*$') if programa == "qbittorrent"
                  else (f"{programa}/config.xml", r"<ApiKey>([A-Za-z0-9]{20,})</ApiKey>"))
    try:
        with open(os.path.join(config or CONFIG, arq), encoding="utf-8", errors="replace") as f:
            m = re.search(regra, f.read())
    except FileNotFoundError:
        return None
    return m and m[1]


def main():
    for p in PASTAS:
        os.makedirs(os.path.join(DADOS, p), exist_ok=True)
    aviso = os.path.join(DADOS, "biblioteca/filmes/LEIA-ME.txt")
    if not os.path.exists(aviso):
        with open(aviso, "w", encoding="utf-8") as f:
            f.write(AVISO)
    os.umask(0o077)  # daqui em diante, tudo guarda chave: so o dono le, inclusive as pastas do meio
    os.makedirs(os.path.join(CONFIG, "jellyfin"), mode=0o700, exist_ok=True)
    for nome, porta in PORTAS.items():
        arq = os.path.join(CONFIG, nome, "config.xml")
        if not os.path.exists(arq):
            grava_novo(arq, ARR.format(porta=porta, chave=secrets.token_hex(16)))
    arq = os.path.join(CONFIG, QBIT)
    if not os.path.exists(arq):
        # senha sorteada e descartada: ninguem entra ate a pessoa escolher a dela
        grava_novo(arq, CONF.replace("{chave}", chave_qbit()).replace("{senha}", senha_qbit(secrets.token_urlsafe(32))))
    faltam = [n for n in (*PORTAS, "qbittorrent") if not le_chave(n)]
    if faltam:
        sys.exit("Ajustes antigos sem chave em: " + ", ".join(faltam) + ". Nada foi alterado neles.")
    print("Pastas e chaves prontas.")


if __name__ == "__main__":
    main()
