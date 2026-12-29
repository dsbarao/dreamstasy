# bash login.sh SENHA: mostra em quais programas a conta de teste entra
S=$1; J=$(python3 -c 'import json,sys; print(json.dumps({"username":"pessoa","password":sys.argv[1]}))' "$S")
web() { curl -s -o /dev/null -w '%{http_code}%{redirect_url}' --data-urlencode username=pessoa --data-urlencode "password=$S" "$@"; }
sn() { [ "$2" = "$3" ] && echo "$1:sim" || echo "$1:NÃO"; }
sn jellyfin "$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -H 'Authorization: MediaBrowser Client="t", Device="t", DeviceId="t", Version="1"' -d "$(echo "$J" | sed 's/"username"/"Username"/; s/"password"/"Pw"/')" localhost:8096/Users/AuthenticateByName)" 200
sn seerr "$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d "$J" localhost:5055/api/v1/auth/jellyfin)" 200
for p in radarr:7878 sonarr:8989 prowlarr:9696; do sn ${p%:*} "$(web localhost:${p#*:}/login)" "302http://localhost:${p#*:}/"; done
sn bazarr "$(web --data-urlencode action=login localhost:6767/api/system/account)" 204
sn qbittorrent "$(web localhost:8080/api/v2/auth/login)" 204
sn inicio "$(curl -s -o /dev/null -w '%{http_code}' -H 'X-Dreamstasy: 1' -H 'Content-Type: application/json' -d "$(echo "$J" | sed 's/"username"/"usuario"/; s/"password"/"senha"/')" localhost:7777/entrar)" 200
