#!/bin/bash
# Dreamstasy: instala, repete ou remove.
#   sudo bash instalar.sh             instala; pode rodar de novo com a mesma senha
#   sudo bash instalar.sh --entrada   igual, lendo usuario e senha da entrada (duas linhas)
#   sudo bash instalar.sh --remover   remove os programas; nunca apaga videos
set -euo pipefail
umask 022
aqui=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
casa=/opt/dreamstasy
dados=${DREAMSTASY_DADOS:-/srv/dreamstasy}
modo=${1:-}
para() { echo; echo "Parou: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || para "rode com sudo: sudo bash instalar.sh"
case "$modo" in ""|--entrada|--remover) ;; *) para "opcao desconhecida: $modo" ;; esac
exec 9>/run/lock/dreamstasy.lock; flock -n 9 || para "outra instalacao esta em andamento."
dc() { docker compose --project-directory "$casa" --env-file "$casa/ajustes.env" -f "$casa/compose.yaml" "$@"; }

if [ "$modo" = --remover ]; then
  [ -f "$casa/compose.yaml" ] || para "nao ha instalacao em $casa."
  # shellcheck disable=SC1091
  . "$casa/ajustes.env"
  dc --profile configura down --volumes --remove-orphans
  r=""; [ ! -t 0 ] || read -rp "Apagar tambem os logins e ajustes? Digite apagar, ou Enter para guardar: " r
  if [ "$r" = apagar ]; then rm -rf "${casa:?}"; userdel dreamstasy 2>/dev/null || true; fi
  echo "Removido. Seus videos continuam em $DS_DADOS."
  exit 0
fi

echo "Dreamstasy"; echo
echo "1/5 Conferindo a maquina"
case "$(uname -m)" in x86_64|aarch64) ;; *) para "este processador nao serve." ;; esac
[ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -ge 3500 ] || para "faltam 4 GB de memoria."
case "$dados" in /*[!/]) ;; *) para "escolha uma pasta completa para os videos." ;; esac
case "$dados" in *[!A-Za-z0-9._/-]*) para "a pasta dos videos nao pode ter espaco nem acento." ;; esac
antes=""
if [ -f "$casa/ajustes.env" ]; then
  antes=$(sed -n 's/^DS_DADOS=//p' "$casa/ajustes.env")
  [ -z "${DREAMSTASY_DADOS:-}" ] || [ "$dados" = "$antes" ] || para "os videos ja estao em $antes."
  dados=$antes
fi
mkdir -p "$casa"
[ "$(df -Pk "$casa" | awk 'NR==2 {print int($4/1048576)}')" -ge 10 ] || para "faltam 10 GB livres para os programas."
while read -r ip; do
  case "$ip" in
    10.*|192.168.*|169.254.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*) ;;
    100.6[4-9].*|100.[7-9][0-9].*|100.1[01][0-9].*|100.12[0-7].*) ;;
    *) para "esta maquina esta aberta direto na internet; use uma em rede de casa." ;;
  esac
done < <(ip -4 -o addr show scope global | awk '{split($4, a, "/"); print a[1]}')
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  # shellcheck disable=SC1091
  . /etc/os-release
  case "$ID" in debian|ubuntu) ;; *) para "instale o Docker e o Docker Compose e rode de novo." ;; esac
  echo "   Instalando o Docker pelo repositorio oficial"
  export DEBIAN_FRONTEND=noninteractive
  apt-get -qq update >/dev/null && apt-get -qq install -y ca-certificates curl >/dev/null
  install -d -m 755 /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID ${UBUNTU_CODENAME:-$VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get -qq update >/dev/null
  apt-get -qq install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin >/dev/null
fi
docker info >/dev/null 2>&1 || systemctl start docker || para "o Docker nao ligou."
if [ ! -f "$casa/compose.yaml" ] || [ -z "$(dc ps -q 2>/dev/null)" ]; then
  for p in 8096 5055 7878 8989 9696 6767 8080; do
    [ -z "$(ss -Hltn "sport = :$p")" ] || para "a porta $p ja esta em uso por outro programa."
  done
fi

echo "2/5 Seu usuario e sua senha"
echo "   Aviso: ao baixar por torrent, voce tambem envia o arquivo a outras"
echo "   pessoas e responde pelo que compartilha."
if [ "$modo" = --entrada ]; then
  IFS= read -r usuario || true; IFS= read -r senha || true
else
  [ -t 0 ] || para "abra em um terminal ou use --entrada."
  read -rp "   Usuario: " usuario
  while :; do
    IFS= read -rsp "   Senha (10 ou mais caracteres; nao aparece): " senha; echo
    IFS= read -rsp "   Repita a senha: " outra; echo
    [ "$senha" != "$outra" ] || break
    echo "   Ficaram diferentes. De novo."
  done
  unset outra
fi
[[ "$usuario" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$ ]] || para "usuario: de 3 a 32 letras sem acento, numeros, ponto, traco ou sublinhado."
[ "${#senha}" -ge 10 ] || para "a senha precisa de 10 ou mais caracteres."

echo "3/5 Preparando"
id dreamstasy >/dev/null 2>&1 || useradd --system --user-group --no-create-home --home-dir "$casa" --shell /usr/sbin/nologin dreamstasy
fuso=$(readlink -f /etc/localtime | sed -n 's#.*/zoneinfo/##p')
if [ "$aqui" != "$casa" ]; then
  rm -rf "$casa/nucleo"
  install -d "$casa/nucleo"
  install -m 644 "$aqui"/nucleo/*.py "$casa/nucleo/"
  install -m 644 "$aqui/compose.yaml" "$casa/"
  install -m 755 "$aqui/instalar.sh" "$casa/"
fi
printf 'DS_UID=%s\nDS_GID=%s\nDS_DADOS=%s\nDS_TZ=%s\n' "$(id -u dreamstasy)" "$(id -g dreamstasy)" "$dados" "${fuso:-Etc/UTC}" > "$casa/ajustes.env"
install -d -o dreamstasy -g dreamstasy -m 700 "$casa/config"
for p in jellyfin seerr radarr sonarr prowlarr bazarr qbittorrent; do install -d -o dreamstasy -g dreamstasy -m 700 "$casa/config/$p"; done
[ -d "$dados" ] || install -d -o dreamstasy -g dreamstasy -m 2775 "$dados"
for p in downloads biblioteca biblioteca/filmes biblioteca/series; do
  [ -d "$dados/$p" ] || install -d -o dreamstasy -g dreamstasy -m 2775 "$dados/$p"
done

echo "4/5 Baixando e ligando os programas (cerca de 1,5 GB na primeira vez)"
for n in 1 2 3; do
  ! dc --profile configura pull --quiet 2>"$casa/ultimo-erro.log" || break
  [ "$n" -lt 3 ] || para "o download nao terminou. Rode de novo para continuar. Detalhes em $casa/ultimo-erro.log"
  sleep 5
done
if ! dc up -d --quiet-pull 2>"$casa/ultimo-erro.log"; then
  dc down >/dev/null 2>&1 || true
  para "os programas nao ligaram e foram desligados. Detalhes em $casa/ultimo-erro.log"
fi
rm -f "$casa/ultimo-erro.log"

echo "5/5 Criando os logins e ligando um programa no outro"
if ! printf '%s\n%s\n' "$usuario" "$senha" | dc --progress quiet --profile configura run --rm -T --no-deps configura; then
  para "o que deu certo ficou guardado. Rode de novo com o mesmo usuario e senha."
fi
unset senha
eu=$(ip -4 route get 192.0.2.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
echo
echo "Pronto! O mesmo usuario e senha valem em todos:"
echo "   Assistir        http://${eu:-localhost}:8096"
echo "   Pedir           http://${eu:-localhost}:5055"
echo "   Fontes de busca http://${eu:-localhost}:9696   (vem vazio: adicione as que voce pode usar)"
echo "   Downloads       http://${eu:-localhost}:8080"
echo "   Ajustes finos   Radarr :7878, Sonarr :8989, Bazarr (legendas) :6767"
