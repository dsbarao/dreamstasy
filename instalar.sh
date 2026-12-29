#!/bin/bash
# Dreamstasy: instala, repete ou remove.
#   sudo bash instalar.sh              abre a página de instalação
#   sudo bash instalar.sh --terminal   instala por aqui mesmo; pode rodar de novo com a mesma senha
#   sudo bash instalar.sh --entrada    igual, lendo usuário e senha da entrada (duas linhas)
#   sudo bash instalar.sh --senha      abre a página de trocar a senha (também aceita --terminal ou --entrada depois)
#   sudo bash instalar.sh --conferir   só vê se a máquina serve
#   sudo bash instalar.sh --remover    remove os programas; nunca apaga vídeos
set -euo pipefail
umask 022
aqui=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
casa=/opt/dreamstasy
dados=${DREAMSTASY_DADOS:-/srv/dreamstasy}
modo=${1:-}
jeito=${2:-}
porta=7700
para() { echo; echo "Parou: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || para "rode com sudo: sudo bash instalar.sh"
case "$modo" in ""|--terminal|--entrada|--conferir|--senha|--remover) ;; *) para "opção desconhecida: $modo" ;; esac
meu_ip() { ip -4 route get 192.0.2.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p'; }

pede_senha() {
  while :; do
    IFS= read -rsp "   Senha (10 ou mais caracteres; não aparece): " senha; echo
    IFS= read -rsp "   Repita a senha: " outra; echo
    [ "$senha" != "$outra" ] || break
    echo "   Ficaram diferentes. De novo."
  done
  unset outra
}
if [ "$modo" = --senha ]; then
  case "$jeito" in ""|--terminal|--entrada) ;; *) para "opção desconhecida: $jeito" ;; esac
  [ -f "$casa/ajustes.env" ] || para "instale primeiro."
fi

if [ -z "$modo$jeito" ] || [ "$modo$jeito" = --senha ]; then
  # A página roda sem poder de administrador. Ela só entrega usuário e senha; quem instala é este arquivo.
  [ -n "$modo" ] || bash "$aqui/instalar.sh" --conferir
  for n in {1..40}; do
    [ -n "$(ss -Hltn "sport = :$porta")" ] || break
    [ "$n" != 2 ] || echo "   Esperando a página anterior fechar"
    [ "$n" -lt 40 ] || para "a porta $porta já está em uso. Feche a outra página ou use --terminal."
    sleep 1
  done
  if ! command -v python3 >/dev/null; then
    { apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y python3; } >/dev/null 2>&1 || para "falta o Python 3. Use --terminal."
  fi
  tmp=$(mktemp -d); pid=""
  trap 'rm -rf "$tmp"; [ -z "$pid" ] || kill "$pid" 2>/dev/null || true' EXIT
  trap 'exit 1' HUP INT TERM
  chmod 755 "$tmp"; install -d "$tmp/pagina" "$tmp/nucleo"
  install -m 644 "$aqui"/pagina/pagina.py "$aqui"/pagina/index.html "$tmp/pagina/"
  install -m 644 "$aqui"/nucleo/*.py "$tmp/nucleo/"
  codigo=$(head -c 600 /dev/urandom | LC_ALL=C tr -dc 'A-HJ-NP-Z2-9' | cut -c1-8)
  coproc PAGINA { exec setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all python3 -B "$tmp/pagina/pagina.py" "$porta" "${modo:-instalar}"; }
  pid=$PAGINA_PID
  exec 8>&"${PAGINA[1]}" 7<&"${PAGINA[0]}"; eval "exec ${PAGINA[1]}>&- ${PAGINA[0]}<&-"
  echo "$codigo" >&8; r=""; read -r r <&7 || true
  rm -rf "$tmp" # ela já leu tudo
  [ "$r" = pronta ] || para "a página não abriu. Use --terminal."
  eu=$(meu_ip)
  echo; echo "Abra no navegador, neste computador ou em outro da casa:"; echo
  echo "   http://${eu:-localhost}:$porta/#$codigo"; echo
  echo "Deixe este terminal aberto até terminar."
  ! ufw status 2>/dev/null | grep -q "Status: active" || {
    echo; echo "O firewall desta máquina barra a página nos outros aparelhos. Para liberar, rode em outro terminal:"
    echo "   sudo ufw allow $porta/tcp"
    echo "e, quando terminar:"
    echo "   sudo ufw delete allow $porta/tcp"
  }
  if [ -n "${SUDO_USER:-}" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null; then
    d=/run/user/$(id -u "$SUDO_USER")
    runuser -u "$SUDO_USER" -- env XDG_RUNTIME_DIR="$d" DBUS_SESSION_BUS_ADDRESS="unix:path=$d/bus" xdg-open "http://localhost:$porta/#$codigo" >/dev/null 2>&1 7<&- 8>&- &
  fi
  if [ -z "$modo" ]; then faz=(--entrada); else faz=("$modo" --entrada); fi
  while { [ -n "$modo" ] || IFS= read -r usuario <&7; } && IFS= read -r senha <&7; do
    c=0; { [ -n "$modo" ] || printf '%s\n' "$usuario"; printf '%s\n' "$senha"; } | bash "$aqui/instalar.sh" "${faz[@]}" 2>&1 7<&- 8>&- | tee -p /dev/stderr 2>&8 || c=1 # a página recebe pelo 2: o bash fecha o 8 ao abrir outro programa
    unset senha; echo "fim $c" >&8
    [ "$c" = 1 ] || { exec 8>&-; echo; echo "A página fecha sozinha em instantes."; wait "$pid" || true; exit 0; }
    echo "Tente de novo pela página."
  done
  para "a página fechou antes de terminar. Rode de novo."
fi

if [ "$modo" != --conferir ]; then
  exec 9>/run/lock/dreamstasy.lock
  # fechar o terminal nem sempre para a instalação anterior: ela pode estar terminando sozinha
  flock -n 9 || { echo "   Esperando a instalação anterior terminar"; flock -w "${DS_ESPERA_TRAVA:-300}" 9 || para "outra instalação está em andamento."; }
fi
dc() { docker compose --project-directory "$casa" --env-file "$casa/ajustes.env" -f "$casa/compose.yaml" "$@"; }

# se a vez anterior foi interrompida, o configurador dela pode continuar vivo e atrapalhar este
tira_sobra() { docker ps -aq --filter label=com.docker.compose.project=dreamstasy --filter label=com.docker.compose.service=configura | xargs -r docker rm -f >/dev/null; }

if [ "$modo" = --senha ]; then
  if [ "$jeito" = --terminal ]; then [ -t 0 ] || para "abra em um terminal ou use --entrada."; pede_senha; else IFS= read -r senha || true; fi
  echo "1/2 Conferindo os programas"
  tira_sobra
  dc up -d --quiet-pull 2>"$casa/ultimo-erro.log" || para "os programas não ligaram. Detalhes em $casa/ultimo-erro.log"
  rm -f "$casa/ultimo-erro.log"
  echo "2/2 Trocando a senha"
  printf '%s\n' "$senha" | dc --progress quiet --profile configura run --rm -T --no-deps configura python /nucleo/configura.py senha ||
    para "uma parte já pode estar com a senha nova. Repita com a mesma senha nova para completar."
  dc restart inicio >/dev/null 2>&1 || true # quem estava na página inicial entra de novo, com a senha nova
  exit 0
fi

if [ "$modo" = --remover ]; then
  [ -f "$casa/compose.yaml" ] || para "não ha instalação em $casa."
  # shellcheck disable=SC1091
  . "$casa/ajustes.env"
  dc --profile configura down --volumes --remove-orphans
  r=""; [ ! -t 0 ] || read -rp "Apagar também os logins e ajustes? Digite apagar, ou Enter para guardar: " r
  if [ "$r" = apagar ]; then rm -rf "${casa:?}"; userdel dreamstasy 2>/dev/null || true; fi
  echo "Removido. Seus vídeos continuam em $DS_DADOS."
  exit 0
fi

echo "Dreamstasy"; echo
echo "1/5 Conferindo a máquina"
case "$(uname -m)" in x86_64|aarch64) ;; *) para "este processador não serve." ;; esac
[ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -ge 3500 ] || para "faltam 4 GB de memória."
case "$dados" in /*[!/]) ;; *) para "escolha uma pasta completa para os vídeos." ;; esac
case "$dados" in *[!A-Za-z0-9._/-]*) para "a pasta dos vídeos não pode ter espaço nem acento." ;; esac
antes=""
if [ -f "$casa/ajustes.env" ]; then
  antes=$(sed -n 's/^DS_DADOS=//p' "$casa/ajustes.env")
  [ -z "${DREAMSTASY_DADOS:-}" ] || [ "$dados" = "$antes" ] || para "os vídeos já estao em $antes."
  dados=$antes
fi
mkdir -p "$casa"
[ "$(df -Pk "$casa" | awk 'NR==2 {print int($4/1048576)}')" -ge 10 ] || para "faltam 10 GB livres para os programas."
while read -r ip; do
  case "$ip" in
    10.*|192.168.*|169.254.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*) ;;
    100.6[4-9].*|100.[7-9][0-9].*|100.1[01][0-9].*|100.12[0-7].*) ;;
    *) para "esta máquina está aberta direto na internet; use uma em rede de casa." ;;
  esac
done < <(ip -4 -o addr show scope global | awk '{split($4, a, "/"); print a[1]}')
falta_docker=""
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  falta_docker=sim
  # shellcheck disable=SC1091
  . /etc/os-release
  case "$ID" in debian|ubuntu) ;; *) para "instale o Docker e o Docker Compose e rode de novo." ;; esac
fi
if [ ! -f "$casa/compose.yaml" ] || [ -z "$(dc ps -q 2>/dev/null)" ]; then
  for p in 8096 5055 7878 8989 9696 6767 8080 7777; do
    [ -z "$(ss -Hltn "sport = :$p")" ] || para "a porta $p já está em uso por outro programa."
  done
fi
[ "$modo" != --conferir ] || exit 0
if [ -n "$falta_docker" ]; then
  echo "   Instalando o Docker pelo repositório oficial"
  export DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1
  apt-get -qq update >/dev/null && apt-get -qq install -y ca-certificates curl >/dev/null
  install -d -m 755 /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID ${UBUNTU_CODENAME:-$VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get -qq update >/dev/null
  apt-get -qq install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin >/dev/null
fi
docker info >/dev/null 2>&1 || systemctl start docker || para "o Docker não ligou."

echo "2/5 Seu usuário e sua senha"
echo "   Aviso: ao baixar por torrent, você também envia o arquivo a outras"
echo "   pessoas e responde pelo que compartilha."
if [ "$modo" = --entrada ]; then
  IFS= read -r usuario || true; IFS= read -r senha || true
else
  [ -t 0 ] || para "abra em um terminal ou use --entrada."
  read -rp "   Usuário: " usuario
  pede_senha
fi
[[ "$usuario" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$ ]] || para "usuário: de 3 a 32 letras sem acento, números, ponto, traço ou sublinhado."
[ "${#senha}" -ge 10 ] || para "a senha precisa de 10 ou mais caracteres."

echo "3/5 Preparando"
id dreamstasy >/dev/null 2>&1 || useradd --system --user-group --no-create-home --home-dir "$casa" --shell /usr/sbin/nologin dreamstasy
fuso=$(readlink -f /etc/localtime | sed -n 's#.*/zoneinfo/##p')
if [ "$aqui" != "$casa" ]; then
  rm -rf "$casa/nucleo" "$casa/pagina"
  install -d "$casa/nucleo"
  install -m 644 "$aqui"/nucleo/*.py "$casa/nucleo/"
  install -d "$casa/pagina"
  install -m 644 "$aqui/pagina/pagina.py" "$aqui"/pagina/*.html "$casa/pagina/"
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
baixa() { # programa, nome
  for n in 1 2 3; do
    ! dc --profile configura pull --quiet --policy missing "$1" 2>"$casa/ultimo-erro.log" || break
    [ "$n" -lt 3 ] || para "o download não terminou. Rode de novo para continuar. Detalhes em $casa/ultimo-erro.log"
    sleep 5
  done
  echo "  [ok] $2 baixado"
}
baixa configura Configurador; baixa radarr Radarr; baixa sonarr Sonarr; baixa prowlarr Prowlarr
baixa qbittorrent qBittorrent; baixa seerr Seerr; baixa bazarr Bazarr; baixa jellyfin Jellyfin
tinha=$(dc ps -q inicio 2>/dev/null || true)
if ! dc up -d --quiet-pull 2>"$casa/ultimo-erro.log"; then
  dc down >/dev/null 2>&1 || true
  para "os programas não ligaram e foram desligados. Detalhes em $casa/ultimo-erro.log"
fi
[ -z "$tinha" ] || dc restart inicio >/dev/null 2>&1 || para "a página inicial não ligou." # le os arquivos novos
rm -f "$casa/ultimo-erro.log"

tira_sobra
echo "5/5 Criando os logins e ligando um programa no outro"
if ! printf '%s\n%s\n' "$usuario" "$senha" | dc --progress quiet --profile configura run --rm -T --no-deps configura; then
  para "o que deu certo ficou guardado. Rode de novo com o mesmo usuário e senha."
fi
unset senha
eu=$(meu_ip)
echo
echo "Pronto! O mesmo usuário e senha valem em todos:"
echo "   Página inicial  http://${eu:-localhost}:7777   (comece por aqui)"
echo "   Assistir        http://${eu:-localhost}:8096"
echo "   Pedir           http://${eu:-localhost}:5055"
echo "   Fontes de busca http://${eu:-localhost}:9696   (vem vazio: adicione as que você pode usar)"
echo "   Downloads       http://${eu:-localhost}:8080"
echo "   Ajustes finos   Radarr :7878, Sonarr :8989, Bazarr (legendas) :6767"
