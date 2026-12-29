# bash troca_metade.sh: mata o configurador no meio da troca e completa com a mesma senha
A='Senha de "teste" $1'; q() { sudo docker restart dreamstasy-qbittorrent-1 >/dev/null; sleep 2; bash login.sh "$1" | paste -sd' '; }
for alvo in "Jellyfin" "Sonarr"; do
  N="Metade no $alvo 9"; : > m.txt
  (printf '%s\n' "$N" | sudo bash /opt/dreamstasy/instalar.sh --senha --entrada > m.txt 2>&1 &)
  for i in $(seq 600); do grep -q "Senha nova no $alvo" m.txt && break; sleep .02; done
  sudo docker kill $(sudo docker ps -q --filter label=com.docker.compose.service=configura) >/dev/null; sleep 1.5
  echo "== morto após $alvo: $(tail -1 m.txt)"; echo "   metade: $(q "$N")"
  printf '%s\n' "$N" | sudo bash /opt/dreamstasy/instalar.sh --senha --entrada 2>&1 | grep -E 'falhou|trocada'; echo "   depois: $(q "$N")"
done
printf '%s\n' "$A" | sudo bash /opt/dreamstasy/instalar.sh --senha --entrada 2>&1 | grep -E 'falhou|trocada'
