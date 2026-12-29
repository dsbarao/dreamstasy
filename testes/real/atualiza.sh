# bash atualiza.sh ruim|bom: atualiza de ~/ds (0.4) para ~/novo. "ruim" troca o Bazarr da versão nova por um programa que não funciona.
marca() { sudo bash -c 'cd /opt/dreamstasy; cat instalado versao; grep -oE "(jellyfin|radarr|sonarr|bazarr|seerr|prowlarr|qbittorrent):[^@]+" compose.yaml | paste -sd" "; ls copias 2>/dev/null; [ ! -f atualizando ] || echo MARCA SOBROU'; }
pasta=novo
if [ "$1" = ruim ]; then
  rm -rf ruim; cp -r novo ruim; pasta=ruim
  py=$(sed -n 's/^ *image: \(python.*\)/\1/p' novo/compose.yaml); sed -i "s#image: linuxserver/bazarr:.*#image: $py#; s#ports: \[\"0.0.0.0:6767:6767\"\]#command: [sleep, infinity]\n    ports: [\"0.0.0.0:6767:6767\"]#" ruim/compose.yaml
fi
ini=$SECONDS; sudo DS_TENTATIVAS=10 bash $pasta/instalar.sh --atualizar > at.txt 2>&1; echo "codigo=$? em $((SECONDS-ini))s"
grep -v "\[ok\]" at.txt; echo "$(grep -c '\[ok\]' at.txt) ok"; marca; bash login.sh 'Senha de "teste" $1' | paste -sd' '
