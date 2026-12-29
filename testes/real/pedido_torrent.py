"""Põe no qBittorrent um torrent feito de uma pasta que já está em downloads/<categoria>."""
import json, time, urllib.parse, urllib.request
import prepara

K = "Bearer " + prepara.le_chave("qbittorrent", "/opt/dreamstasy/config")


def q(c, d=None, cru=False, cab={}):
    d = urllib.parse.urlencode(d).encode() if isinstance(d, dict) else d
    b = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8080/api/v2/" + c, d, {"Authorization": K} | cab), timeout=60).read()
    return b if cru else (json.loads(b) if b.strip() else None)


def poe(categoria, nome):
    pasta = f"/dados/downloads/{categoria}"
    t = q("torrentcreator/addTask", {"sourcePath": f"{pasta}/{nome}", "format": "v1", "private": "true", "startSeeding": "false"})["taskID"]
    while q("torrentcreator/status?taskID=" + t)[0]["status"] != "Finished": time.sleep(1)
    b, x = q("torrentcreator/torrentFile?taskID=" + t, cru=True), "xXlimiteXx"
    corpo = b"".join(f'--{x}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{w}\r\n'.encode() for k, w in (("category", categoria), ("savepath", pasta)))
    corpo += f'--{x}\r\nContent-Disposition: form-data; name="torrents"; filename="a.torrent"\r\nContent-Type: application/x-bittorrent\r\n\r\n'.encode() + b + f"\r\n--{x}--\r\n".encode()
    q("torrents/add", corpo, True, {"Content-Type": "multipart/form-data; boundary=" + x})
