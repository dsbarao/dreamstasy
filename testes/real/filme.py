"""Caminho completo com um video gerado aqui: torrent local -> qBittorrent -> Radarr -> biblioteca -> Jellyfin."""
import sys,json,os,subprocess,time,urllib.request,urllib.parse,sqlite3
sys.path.insert(0,"/opt/dreamstasy/nucleo"); import prepara
C="/opt/dreamstasy/config"; D="/srv/dreamstasy"; N="Big.Buck.Bunny.2008.1080p.BluRay.x264-TESTE"
def pede(u,corpo=None,h={},cru=False):
    r=urllib.request.Request(u,corpo,h)
    b=urllib.request.urlopen(r,timeout=60).read(); return b if cru else (json.loads(b) if b.strip() else None)
q=lambda c,d=None,cru=False: pede("http://127.0.0.1:8080/api/v2/"+c,urllib.parse.urlencode(d).encode() if d else None,{"Authorization":"Bearer "+prepara.le_chave("qbittorrent",C)},cru)
r=lambda c,d=None: pede("http://127.0.0.1:7878/api/v3/"+c,json.dumps(d).encode() if d else None,{"X-Api-Key":prepara.le_chave("radarr",C),"Content-Type":"application/json"})
sh=lambda *a: subprocess.run(a,check=True,capture_output=True,text=True).stdout
os.umask(2); p=f"{D}/downloads/radarr/{N}"; os.makedirs(p,exist_ok=True)
v=f"{p}/{N}.mkv"
sh("docker","run","--rm","--network","none","-v",f"{p}:/s","--entrypoint","/usr/lib/jellyfin-ffmpeg/ffmpeg","jellyfin/jellyfin:12.4@"+"sha256:fea863d0cd9ec445985d9c75fc6ed64e38a1d2766cf0c250a33d553f4fc1b771","-v","error","-y","-f","lavfi","-i","testsrc=s=1920x1080:r=1:d=600","-f","lavfi","-i","sine=f=220:d=600","-c:a","aac","-c:v","libx264","-preset","ultrafast",f"/s/{N}.mkv")
sh("chown","-R","dreamstasy:dreamstasy",f"{D}/downloads/radarr")
f=[m for m in r("movie/lookup?term="+urllib.parse.quote("Big Buck Bunny 2008")) if m["year"]==2008][0]
if not r("movie"): r("movie",f|{"qualityProfileId":1,"rootFolderPath":"/dados/biblioteca/filmes","monitored":True,"addOptions":{"searchForMovie":False}})
print("1 filme pedido no Radarr:",f["title"],f["year"])
for z in q("torrents/info"): q("torrents/delete",{"hashes":z["hash"],"deleteFiles":"false"},True)
t=q("torrentcreator/addTask",{"sourcePath":f"/dados/downloads/radarr/{N}","format":"v1","private":"true","startSeeding":"false"})["taskID"]
while q("torrentcreator/status?taskID="+t)[0]["status"]!="Finished": time.sleep(.5)
b=q("torrentcreator/torrentFile?taskID="+t,cru=True); x="xXlimiteXx"
corpo=b"".join(f'--{x}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{w}\r\n'.encode() for k,w in (("category","radarr"),("savepath","/dados/downloads/radarr")))
corpo+=f'--{x}\r\nContent-Disposition: form-data; name="torrents"; filename="a.torrent"\r\nContent-Type: application/x-bittorrent\r\n\r\n'.encode()+b+f"\r\n--{x}--\r\n".encode()
pede("http://127.0.0.1:8080/api/v2/torrents/add",corpo,{"Authorization":"Bearer "+prepara.le_chave("qbittorrent",C),"Content-Type":"multipart/form-data; boundary="+x},True)
print("2 torrent no qBittorrent"); r("command",{"name":"RefreshMonitoredDownloads"})
for i in range(45):
    a=[z.path for z in os.scandir(f"{D}/biblioteca/filmes")]
    g=[os.path.join(d,n) for z in a for d,_,ns in os.walk(z) for n in ns if n.endswith(".mkv")]
    if g: break
    time.sleep(1)
    if i%15==14: r("command",{"name":"RefreshMonitoredDownloads"})
if not g:
    print("NAO IMPORTOU",q("torrents/info")[0]["state"],[(z["trackedDownloadState"],z["statusMessages"]) for z in r("queue")["records"]]); sys.exit(1)
s=os.stat(g[0]); print("3 na biblioteca:",g[0]); print("  mesmo arquivo do download:",s.st_ino==os.stat(v).st_ino,"copias que dividem espaco:",s.st_nlink)
k=sqlite3.connect(f"file:{C}/jellyfin/data/jellyfin.db?mode=ro",uri=True).execute("select AccessToken from ApiKeys").fetchone()[0]
for i in range(100):
    j=pede("http://127.0.0.1:8096/Items?recursive=true&includeItemTypes=Movie",h={"Authorization":f'MediaBrowser Token="{k}"'})["Items"]
    if j: break
    time.sleep(1)
print("4 no Jellyfin, sem ninguem mandar procurar:",[z["Name"] for z in j],"segundos:",i)
