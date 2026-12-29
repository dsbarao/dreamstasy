import sys, os, re, subprocess, json, stat, sqlite3, glob
C="/opt/dreamstasy/config"; S='Senha de "teste" $1'
sys.path.insert(0,"/opt/dreamstasy/nucleo"); import prepara
sh=lambda c: subprocess.run(c,shell=True,capture_output=True,text=True).stdout+subprocess.run(c,shell=True,capture_output=True,text=True).stderr
k={n:prepara.le_chave(n,C) for n in ("radarr","sonarr","prowlarr","qbittorrent","bazarr","seerr")}
db=sqlite3.connect(f"file:{C}/jellyfin/data/jellyfin.db?mode=ro",uri=True)
jf=[r[0] for r in db.execute("select AccessToken from ApiKeys")]; k["jellyfin"]=jf[0]
print("chaves:",{n:bool(v) for n,v in k.items()},"chaves no Jellyfin:",len(jf))
seg=dict(k,senha=S)
lugares={"saida":sh("cat /home/*/s*.txt"),"logs do docker":sh("for c in $(docker ps -aq); do docker logs $c; done"),"inspecao":sh("docker inspect $(docker ps -aq)"),
 "ajustes":open("/opt/dreamstasy/ajustes.env").read(),"diario":sh("journalctl --no-pager -b")}
arqs=[a for a in sh(f"find {C} -type f \\( -name '*.txt' -o -name '*.log' -o -path '*log*' \\)").split("\n") if a and os.path.isfile(a)]
lugares["arquivos de log (%d)"%len(arqs)]="".join(open(a,errors="replace").read() for a in arqs)
for l,t in lugares.items(): print(f"{l}: {len(t)} letras; vazou:",[n for n,v in seg.items() if v in t] or "nada")
todos=[os.path.join(r,a) for r,_,fs in os.walk(C) for a in fs if os.path.isfile(os.path.join(r,a))]
print("senha em texto em:",[a for a in todos if S.encode() in open(a,"rb").read()] or "nenhum arquivo")
print("pasta config:",oct(stat.S_IMODE(os.stat(C).st_mode)),"; outro usuario le?",sh(f"sudo -u nobody ls {C}").strip()[-40:])
print("processos:",sh("ps -eo user,comm | grep -iE 'jellyfin|radarr|sonarr|prowlarr|qbittorrent|bazarr|python|node' | sort -u"))
print("portas:",sh("ss -Hltn | awk '{print $4}' | sort -u"))
