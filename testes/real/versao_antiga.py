"""python3 versao_antiga.py ORIGEM DESTINO: copia o projeto com versões mais antigas dos programas, para testar a atualização de verdade."""
import json, re, shutil, sys, urllib.request
VELHAS = {"jellyfin/jellyfin": "12.0", "linuxserver/radarr": "7.0.3.10918-ls331", "linuxserver/sonarr": "4.0.20.3014-ls1", "linuxserver/bazarr": "v1.6.2-ls376",
          "seerr/seerr": "v3.5.0", "linuxserver/prowlarr": "3.1.0.5799-ls173", "linuxserver/qbittorrent": "5.3.0_v2.1.3-ls489"}
origem, destino = sys.argv[1:]
shutil.copytree(origem, destino, dirs_exist_ok=True)
t = open(destino + "/compose.yaml").read()
for img, v in VELHAS.items():
    d = json.load(urllib.request.urlopen(f"https://hub.docker.com/v2/repositories/{img}/tags/{v}", timeout=30))["digest"]
    t, n = re.subn(rf"image: {img}:\S+", f"image: {img}:{v}@{d}", t); assert n == 1, img
open(destino + "/compose.yaml", "w").write(t); open(destino + "/versao", "w").write("0.4\n")
print("versão 0.4 pronta em", destino)
