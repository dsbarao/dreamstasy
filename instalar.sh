#!/bin/bash
# Dreamstasy: instala, repete ou remove.
#   sudo bash instalar.sh              abre a página de instalação
#   sudo bash instalar.sh --terminal   instala por aqui mesmo; pode rodar de novo com a mesma senha
#   sudo bash instalar.sh --entrada    igual, lendo da entrada usuário, senha e, se quiser a IA, "sim" (uma linha cada)
#   sudo bash instalar.sh --senha      abre a página de trocar a senha (também aceita --terminal ou --entrada depois)
#   sudo bash /opt/dreamstasy/instalar.sh --atualizar  baixa a versão nova e troca; se algo falhar, volta sozinho à de antes
#   sudo bash instalar.sh --copiar [pasta]      guarda logins e ajustes em um arquivo
#   sudo bash instalar.sh --restaurar arquivo   volta a uma cópia, nesta máquina ou em outra
#   sudo bash /opt/dreamstasy/instalar.sh --ia       liga a IA que traduz quando não há legenda brasileira; --sem-ia desliga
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
case "$modo" in ""|--terminal|--entrada|--conferir|--senha|--atualizar|--copiar|--restaurar|--voltar|--ia|--sem-ia|--remover) ;; *) para "opção desconhecida: $modo" ;; esac
meu_ip() { [ -z "${DREAMSTASY_ENDERECO:-}" ] || { echo "$DREAMSTASY_ENDERECO"; return; }; ip -4 route get 192.0.2.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p'; }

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
  { read -r placa; read -r placa_nome; read -r placa_motivo; } < <(bash "$aqui/nucleo/placa.sh") || true
  codigo=$(head -c 600 /dev/urandom | LC_ALL=C tr -dc 'A-HJ-NP-Z2-9' | cut -c1-8)
  coproc PAGINA { exec setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all env "DS_PLACA=$placa" "DS_PLACA_NOME=$placa_nome" "DS_PLACA_MOTIVO=$placa_motivo" python3 -B "$tmp/pagina/pagina.py" "$porta" "${modo:-instalar}"; }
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
  quer_ia=nao
  while { [ -n "$modo" ] || IFS= read -r usuario <&7; } && IFS= read -r senha <&7 && { [ -n "$modo" ] || IFS= read -r quer_ia <&7; }; do
    c=0; { [ -n "$modo" ] || printf '%s\n' "$usuario"; printf '%s\n%s\n' "$senha" "$quer_ia"; } | bash "$aqui/instalar.sh" "${faz[@]}" 2>&1 7<&- 8>&- | tee -p /dev/stderr 2>&8 || c=1 # a página recebe pelo 2: o bash fecha o 8 ao abrir outro programa
    unset senha; echo "fim $c" >&8
    [ "$c" = 1 ] || { exec 8>&-; echo; echo "A página fecha sozinha em instantes."; wait "$pid" || true; exit 0; }
    echo "Tente de novo pela página."
  done
  para "a página fechou antes de terminar. Rode de novo."
fi

# Atualizar a partir da instalação: baixa a versão nova e entrega o trabalho ao instalador dela
pega() { if command -v curl >/dev/null; then curl -fsSL --retry 2 --connect-timeout 20 -o "$2" "$1"; else wget -q -T 20 -O "$2" "$1"; fi; }
fonte_de() { # endereço do projeto -> pasta do novidades.json e início do endereço dos pacotes
  [[ $1 =~ ^https://(codeberg\.org|github\.com)/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)$ ]] || return 1
  case ${BASH_REMATCH[1]} in
    codeberg.org) echo "$1/raw/branch/principal/pagina $1/archive";;
    github.com) echo "https://raw.githubusercontent.com/${BASH_REMATCH[2]}/principal/pagina $1/archive/refs/tags";;
  esac
}
le_json() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" "$2" | head -1; }
if [ "$modo" = --atualizar ] && [ "$aqui" = "$casa" ] && [ -z "${DS_SOLTO:-}" ] && [ -f "$casa/instalado" ]; then
  [ ! -f "$casa/atualizando" ] || bash "$0" --voltar || exit 1
  projeto=$(le_json projeto "$casa/pagina/novidades.json")
  if [ -n "${DREAMSTASY_FONTE:-}" ]; then fonte=$DREAMSTASY_FONTE pacotes=$DREAMSTASY_FONTE # só para testes
  elif onde=$(fonte_de "$projeto"); then fonte=${onde% *} pacotes=${onde#* }
  else para "esta versão não sabe onde buscar a nova. Baixe-a e rode este comando de dentro da pasta dela."; fi
  nova=$casa/nova; rm -rf "$nova"; mkdir -m 700 "$nova"; trap 'rm -rf "$nova"' EXIT
  pega "$fonte/novidades.json" "$nova/novidades.json" || para "não consegui ver se há versão nova. Confira a internet e tente de novo."
  v=$(le_json versao "$nova/novidades.json"); tem=$(cat "$casa/versao")
  [[ $v =~ ^[0-9]{1,4}(\.[0-9]{1,4}){1,3}$ ]] || para "a resposta sobre a versão nova veio estranha. Nada foi alterado."
  if [ "$v" = "$tem" ] || [ "$(printf '%s\n%s\n' "$tem" "$v" | sort -V | tail -1)" = "$tem" ]; then echo "Você já está na versão mais nova ($tem)."; exit 0; fi
  echo "Baixando o Dreamstasy $v"
  pega "$pacotes/v$v.tar.gz" "$nova/pacote.tar.gz" || para "o download não terminou. Nada foi alterado."
  mkdir "$nova/v"; tar -C "$nova/v" --strip-components=1 --no-same-owner -xzf "$nova/pacote.tar.gz" 2>/dev/null || para "o arquivo baixado veio com defeito. Nada foi alterado."
  [ "$(cat "$nova/v/versao" 2>/dev/null)" = "$v" ] && [ -f "$nova/v/instalar.sh" ] || para "o arquivo baixado não é a versão $v. Nada foi alterado."
  trap 'rm -rf "$nova"' EXIT; trap : INT TERM # quem cuida do Ctrl+C é o instalador novo
  c=0; bash "$nova/v/instalar.sh" --atualizar || c=$?
  exit "$c"
fi

registro=/var/log/dreamstasy-manutencao.log
solto=""
case "$modo" in
  --atualizar|--copiar|--restaurar|--voltar) solto=sim ;;
  --conferir|--remover) ;;
  *) [ ! -f "$casa/atualizando" ] || bash "$0" --voltar || exit 1 ;; # uma atualização parou no meio: primeiro volta
esac
if [ -n "$solto" ] && [ -z "${DS_SOLTO:-}" ]; then
  # Fora do terminal: fechá-lo não para no meio, e o segundo Ctrl+C não atrapalha a volta. Aqui só se vê o andamento.
  ( umask 077; : > "$registro" )
  exec 5<&0
  DS_SOLTO=sim setsid bash "$0" "$@" <&5 >> "$registro" 2>&1 & filho=$!
  exec 5<&-
  trap 'trap "" INT TERM; echo; echo "Parando com segurança. Espere."; kill -TERM -- "-$filho" 2>/dev/null || true' INT TERM
  tail -n +1 -s 0.3 -f --pid="$filho" "$registro" & mostra=$!
  while kill -0 "$filho" 2>/dev/null; do wait "$filho" || true; done
  c=0; wait "$filho" || c=$?
  while kill -0 "$mostra" 2>/dev/null; do wait "$mostra" || true; done
  exit "$c"
fi

if [ "$modo" != --conferir ]; then
  exec 9>/run/lock/dreamstasy.lock
  # fechar o terminal nem sempre para a instalação anterior: ela pode estar terminando sozinha
  flock -n 9 || { echo "   Esperando a instalação anterior terminar"; flock -w "${DS_ESPERA_TRAVA:-300}" 9 || para "outra instalação está em andamento."; }
fi
# ---- cópia, volta e prova ----
copias=$casa/copias; marca=$casa/atualizando; desligado=""; copia=""
com_ia() { # pasta da versão: liga a IA e, se for o caso, a parte que usa a placa de vídeo
  local t; [ -f "$casa/trabalho/ia/ligada" ] || return 0
  t=$(head -c 10 "$casa/trabalho/ia/ligada" | tr -d '\0\n')
  case "$t" in nvidia|amd) [ ! -f "$1/nucleo/ia-$t.yaml" ] || echo "-f $1/nucleo/ia-$t.yaml" ;; esac
  echo --profile ia
}
DS_GRUPO_PLACA=$(stat -c %g /dev/dri/renderD128 2>/dev/null || echo 0); export DS_GRUPO_PLACA
# shellcheck disable=SC2046
dc() { docker compose --project-directory "$casa" --env-file "$casa/ajustes.env" -f "$casa/compose.yaml" $(com_ia "$casa") "$@"; }

# se a vez anterior foi interrompida, o configurador dela pode continuar vivo e atrapalhar este
tira_sobra() { docker ps -aq --filter label=com.docker.compose.project=dreamstasy --filter label=com.docker.compose.service=configura | xargs -r docker rm -f >/dev/null; }

nucleo() { dc --progress quiet --profile configura run --rm -T --no-deps ${DS_TENTATIVAS:+-e DS_TENTATIVAS} configura python /nucleo/configura.py "$@"; }
baixa_ia() { local n; for n in 1 2 3; do ! dc pull --quiet --policy missing traduz ouve 2>"$casa/ultimo-erro.log" || return 0; sleep 5; done; return 1; }
livre_gb() { df -Pk "$casa" | awk 'NR==2 {print int($4/1048576)}'; }
config_gb() { du -sk "$casa/config" | awk '{print int($1/1048576)+1}'; }

desliga() {
  desligado=sim
  dc --profile configura down --remove-orphans >/dev/null 2>&1 || para "os programas não desligaram."
}
liga_tudo() { dc up -d --quiet-pull 2>"$casa/ultimo-erro.log" || return 1; rm -f "$casa/ultimo-erro.log"; }
guarda() { # nome: com tudo desligado, junta logins, ajustes e a versão dos programas em um arquivo
  install -d -m 700 "$copias"; rm -f "$copias"/*.parcial
  copia=$copias/$1-$(date +%Y-%m-%d-%H%M%S).tar.gz
  (umask 077; cd "$casa"; tar --warning=no-file-ignored -I 'gzip -1' --exclude='config/*/log' --exclude='config/*/logs' -cf "$copia.parcial" \
    config compose.yaml nucleo pagina instalar.sh versao ajustes.env $(ls contagem instalado 2>/dev/null)) || para "a cópia não foi guardada. Nada foi alterado."
  tar -tzf "$copia.parcial" >/dev/null || para "a cópia saiu com defeito. Nada foi alterado."
  sync "$copia.parcial"; mv "$copia.parcial" "$copia"; sync "$copias"
}
poe_ajustes() { printf 'DS_UID=%s\nDS_GID=%s\nDS_DADOS=%s\nDS_TZ=%s\n' "$(id -u dreamstasy)" "$(id -g dreamstasy)" "$1" "${2:-Etc/UTC}" > "$casa/ajustes.env"; }
volta() { # arquivo: pode ser interrompida e repetida, porque só lê da cópia
  local t=$casa/voltando x d
  rm -rf "$t"; mkdir -m 700 "$t"; tar -C "$t" -xzf "$1" || return 1
  d=$(sed -n 's/^DS_DADOS=//p' "$casa/ajustes.env" 2>/dev/null || true); d=${d:-$(sed -n 's/^DS_DADOS=//p' "$t/ajustes.env")}; d=${novos_dados:-$d}
  (cd / && docker compose -p dreamstasy down --remove-orphans) >/dev/null 2>&1 || return 1 # pelo nome: o arquivo pode ter ficado pela metade
  for x in config nucleo pagina compose.yaml instalar.sh versao contagem instalado; do
    rm -rf "${casa:?}/$x"; [ ! -e "$t/$x" ] || mv "$t/$x" "$casa/$x"
  done
  poe_ajustes "$d" "$(sed -n 's/^DS_TZ=//p' "$t/ajustes.env")"
  chown -R dreamstasy:dreamstasy "$casa/config"; chmod 700 "$casa/config"; rm -rf "$t"; sync
}
prova() { local c; c=$(cat "$casa/contagem" 2>/dev/null || true); printf '%s' "$c" | nucleo confere; }
desfaz() { # único caminho de volta: serve para falha, Ctrl+C e, na vez seguinte, queda de luz
  echo; echo "Voltando ao que era antes. Não desligue a máquina."
  volta "$(cat "$marca")" || { echo "Não consegui voltar sozinho. Rode de novo para tentar outra vez. A cópia está em $(cat "$marca")"; return 1; }
  liga_tudo || { echo "Os arquivos voltaram, mas os programas não ligaram. Rode de novo para tentar outra vez."; return 1; }
  rm -f "$marca"; desligado=""
  if prova >/dev/null; then echo "Tudo voltou a funcionar como antes."
  else echo "Os arquivos voltaram, mas um programa não respondeu. Confira com: sudo bash $casa/instalar.sh --atualizar"; return 1; fi
}
no_fim() {
  local c=$?
  set +e; trap '' INT TERM
  if [ -n "$desligado" ]; then
    if [ -f "$marca" ]; then desfaz; else liga_tudo; fi
  fi
  exit "$c"
}
sem_interrupcao() { trap '' HUP; trap 'exit 1' INT TERM; trap no_fim EXIT; }

if [ -f "$marca" ]; then
  case "$modo" in --conferir|--remover) ;; *)
    echo "A última atualização parou no meio."; trap '' HUP INT TERM
    desfaz || exit 1; trap - INT TERM; echo ;;
  esac
fi
[ "$modo" != --voltar ] || exit 0

conta_placa() { # deixa para a página inicial o que ela pode dizer sobre a IA neste computador
  local t n m; { read -r t; read -r n; read -r m; } < <(bash "$casa/nucleo/placa.sh") || true
  install -o dreamstasy -g dreamstasy -m 600 /dev/null "$casa/config/inicio/placa.json"
  printf '{"pode": %s, "placa": "%s", "motivo": "%s", "windows": %s}\n' "$([ "$t" = nao ] && echo false || echo true)" "$n" "$m" "$([ -e /dev/dxg ] && echo true || echo false)" > "$casa/config/inicio/placa.json"
}
poe_nvidia() { # o kit oficial que deixa o Docker usar a placa; ele não mexe nos outros programas
  local v; v=$(docker version --format '{{.Server.Version}}' 2>/dev/null)
  [ "$(printf '%s\n28.3\n' "$v" | sort -V | head -1)" = 28.3 ] || para "atualize o Docker (28.3 ou mais novo) para usar a placa NVIDIA."
  if ! command -v nvidia-ctk >/dev/null; then
    command -v apt-get >/dev/null || para "instale o programa nvidia-container-toolkit e tente de novo."
    echo "   Instalando o kit oficial da NVIDIA"
    install -d -m 755 /etc/apt/keyrings
    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o /etc/apt/keyrings/nvidia-container-toolkit.asc || para "o kit da NVIDIA não foi baixado. Confira a internet e tente de novo."
    chmod a+r /etc/apt/keyrings/nvidia-container-toolkit.asc
    # shellcheck disable=SC2016
    echo 'deb [signed-by=/etc/apt/keyrings/nvidia-container-toolkit.asc] https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /' > /etc/apt/sources.list.d/nvidia-container-toolkit.list
    { apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y nvidia-container-toolkit; } >/dev/null 2>&1 || para "o kit da NVIDIA não foi instalado. Tente de novo."
  fi
  systemctl restart nvidia-cdi-refresh.service >/dev/null 2>&1 || true
  [ -s /var/run/cdi/nvidia.yaml ] || { install -d /var/run/cdi; PATH=$PATH:/usr/lib/wsl/lib nvidia-ctk cdi generate --output=/var/run/cdi/nvidia.yaml >/dev/null 2>&1; } || para "a placa NVIDIA não respondeu."
}
if [ "$modo" = --ia ]; then
  [ -f "$casa/instalado" ] || para "instale primeiro."
  [ -d "$casa/trabalho/ia" ] || para "atualize primeiro: sudo bash $casa/instalar.sh --atualizar"
  { read -r placa; read -r placa_nome; read -r placa_motivo; } < <(bash "$casa/nucleo/placa.sh") || true
  antes=desligada; [ ! -f "$casa/trabalho/ia/ligada" ] || antes=$(head -c 10 "$casa/trabalho/ia/ligada")
  if [ "$placa" = nao ]; then
    [ "$antes" = desligada ] || { echo "A IA já está ligada."; exit 0; }
    para "$placa_motivo A IA precisa de uma placa de vídeo igual ou melhor que a RTX 2060 de 6 GB. O resto funciona normalmente sem ela."
  fi
  precisa=12; [ "$placa" != nvidia ] || precisa=25
  [ "$antes" = "$placa" ] || [ "$(livre_gb)" -ge "$precisa" ] || para "faltam $precisa GB livres para a IA."
  echo "Ligando a IA na sua $placa_nome. Tudo roda neste computador; nada do que você assiste sai daqui."
  volta_ia() { # deixa como estava antes de tentar
    dc rm -sf traduz ouve >/dev/null 2>&1 || true
    if [ "$antes" = desligada ]; then rm -f "$casa/trabalho/ia/ligada"; else printf '%s' "$antes" > "$casa/trabalho/ia/ligada"; liga_tudo || true; fi
  }
  [ "$placa" != nvidia ] || poe_nvidia
  install -o dreamstasy -g dreamstasy -m 600 /dev/null "$casa/trabalho/ia/ligada"; printf '%s' "$placa" > "$casa/trabalho/ia/ligada"
  baixa_ia || { volta_ia; para "os programas da IA não foram baixados. Confira a internet e tente de novo."; }
  # prova que o programa enxerga a placa antes de dizer que deu certo
  ve=$(dc run --rm -T --no-deps --entrypoint /app/llama-server traduz --list-devices 2>/dev/null </dev/null) || true
  grep -qE '^ *(CUDA|Vulkan)[0-9]+: ' <<<"$ve" && ! grep -qi 'llvmpipe' <<<"$ve" || { volta_ia; para "a IA não conseguiu usar a sua $placa_nome. O resto continua como estava."; }
  liga_tudo || { volta_ia; para "a IA não ligou. O resto continua como estava."; }
  echo "Pronto. Faltam cerca de 6 GB, que baixam sozinhos; acompanhe na página inicial."
  exit 0
fi
if [ "$modo" = --sem-ia ]; then
  [ -f "$casa/trabalho/ia/ligada" ] || { echo "A IA já está desligada."; exit 0; }
  dc rm -sf traduz ouve >/dev/null 2>&1 || para "a IA não desligou."
  rm -f "$casa/trabalho/ia/ligada" "$casa"/trabalho/ia/{tradutor.gguf,ouvido.bin}{,.parte}; rm -rf "${casa:?}"/trabalho/ia/ouvir/*
  cat "$casa/compose.yaml" "$casa"/nucleo/ia-*.yaml 2>/dev/null | sed -n 's/^ *image: *\(ghcr.io\/ggml-org.*\)/\1/p' | sed 's/:[^@/]*@/@/' | xargs -r docker image rm >/dev/null 2>&1 || true
  echo "IA desligada e apagada. As legendas que ela fez continuam."
  exit 0
fi

if [ "$modo" = --senha ]; then
  if [ "$jeito" = --terminal ]; then [ -t 0 ] || para "abra em um terminal ou use --entrada."; pede_senha; else IFS= read -r senha || true; fi
  echo "1/2 Conferindo os programas"
  tira_sobra
  dc up -d --quiet-pull 2>"$casa/ultimo-erro.log" || para "os programas não ligaram. Detalhes em $casa/ultimo-erro.log"
  rm -f "$casa/ultimo-erro.log"
  echo "2/2 Trocando a senha"
  printf '%s\n' "$senha" | dc --progress quiet --profile configura run --rm -T --no-deps configura python /nucleo/configura.py senha ||
    para "uma parte já pode estar com a senha nova. Repita com a mesma senha nova para completar."
  dc stop inicio >/dev/null 2>&1 || true; rm -f "$casa/config/inicio/sessoes.json"; dc start inicio >/dev/null 2>&1 || true # quem estava na página inicial entra de novo, com a senha nova
  exit 0
fi

if [ "$modo" = --remover ]; then
  [ -f "$casa/compose.yaml" ] || para "não ha instalação em $casa."
  # shellcheck disable=SC1091
  . "$casa/ajustes.env"
  dc --profile configura down --volumes --remove-orphans
  rm -rf "${casa:?}/trabalho"
  r=""; [ ! -t 0 ] || read -rp "Apagar também os logins, os ajustes e as cópias deles? Digite apagar, ou Enter para guardar: " r
  if [ "$r" = apagar ]; then rm -rf "${casa:?}" "$registro"; userdel dreamstasy 2>/dev/null || true; fi
  echo "Removido. Seus vídeos continuam em $DS_DADOS."
  exit 0
fi

confere_maquina() {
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
}
confere_maquina_docker() {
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
}
poe_docker() {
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
}
poe_usuario() { id dreamstasy >/dev/null 2>&1 || useradd --system --user-group --no-create-home --home-dir "$casa" --shell /usr/sbin/nologin dreamstasy; }
poe_arquivos() {
  [ "$aqui" != "$casa" ] || return 0
  rm -rf "$casa/nucleo" "$casa/pagina"
  install -d "$casa/nucleo" "$casa/pagina/app"
  install -m 644 "$aqui"/nucleo/*.{py,sh,npz,txt,yaml} "$casa/nucleo/"
  install -m 644 "$aqui/pagina/pagina.py" "$aqui"/pagina/*.html "$aqui/pagina/novidades.json" "$casa/pagina/"
  install -m 644 "$aqui"/pagina/app/* "$casa/pagina/app/"
  install -m 644 "$aqui/compose.yaml" "$aqui/versao" "$casa/"
  install -m 755 "$aqui/instalar.sh" "$casa/"
}
poe_config() {
  local p
  install -d -o dreamstasy -g dreamstasy -m 700 "$casa/config"
  for p in jellyfin seerr radarr sonarr prowlarr bazarr qbittorrent inicio legendas; do install -d -o dreamstasy -g dreamstasy -m 700 "$casa/config/$p"; done
  for p in "" /som /ia /ia/ouvir; do install -d -o dreamstasy -g dreamstasy -m 700 "$casa/trabalho$p"; done # fora das cópias: dá para refazer
}
poe_pastas() { # pasta dos vídeos
  [ -d "$1" ] || install -d -o dreamstasy -g dreamstasy -m 2775 "$1"
  for p in downloads biblioteca biblioteca/filmes biblioteca/series; do
    [ -d "$1/$p" ] || install -d -o dreamstasy -g dreamstasy -m 2775 "$1/$p"
  done
}
baixa_de() { # compose.yaml de onde vêm as versões
  local n
  for n in 1 2 3; do
    ! docker compose --project-directory "$casa" --env-file "$2" -f "$1" $(com_ia "$(dirname "$1")") --profile configura pull --quiet --policy missing 2>"$casa/ultimo-erro.log" || { rm -f "$casa/ultimo-erro.log"; return 0; }
    [ "$n" -lt 3 ] || para "o download não terminou. Nada foi alterado; rode de novo para continuar. Detalhes em $casa/ultimo-erro.log"
    sleep 5
  done
}
imagens() { sed -n 's/^ *image: *//p' | sort -u; }

if [ "$modo" = --copiar ]; then
  [ -f "$casa/instalado" ] || para "instale primeiro."
  [ -z "$jeito" ] || [ -d "$jeito" ] || para "a pasta $jeito não existe."
  [ "$(livre_gb)" -gt "$(config_gb)" ] || para "falta espaço no disco para a cópia."
  echo "Guardando uma cópia. Os programas param por cerca de um minuto."
  nucleo conta > "$casa/contagem.novo" 2>/dev/null || para "um programa não está respondendo. Tente de novo daqui a pouco."
  mv "$casa/contagem.novo" "$casa/contagem"
  sem_interrupcao; desliga; guarda copia
  liga_tudo || para "a cópia foi guardada, mas os programas não ligaram. Detalhes em $casa/ultimo-erro.log"
  desligado=""; trap - EXIT
  prova >/dev/null || para "a cópia foi guardada em $copia, mas um programa não voltou. Confira na página inicial."
  if [ -n "$jeito" ]; then
    install -m 600 ${SUDO_USER:+-o "$SUDO_USER"} "$copia" "$jeito/" 2>/dev/null || install -m 600 "$copia" "$jeito/" || para "a cópia está em $copia, mas não coube em $jeito."
    copia=$jeito/$(basename "$copia")
  fi
  echo "Pronto: $copia ($(du -h "$copia" | cut -f1))"
  echo "Tem logins, ajustes e chaves, mas não os vídeos. Guarde em lugar seguro, de preferência em outro disco."
  exit 0
fi

if [ "$modo" = --restaurar ]; then
  [ -f "$jeito" ] || para "diga qual é o arquivo da cópia: sudo bash instalar.sh --restaurar arquivo.tar.gz"
  arq=$(readlink -f "$jeito")
  echo "1/4 Conferindo a cópia e a máquina"
  lista=$(tar -tzf "$arq" 2>/dev/null) || para "este arquivo não é uma cópia ou está com defeito."
  ! grep -qvE '^(config|nucleo|pagina)/|^(compose\.yaml|instalar\.sh|versao|ajustes\.env|contagem|instalado)$' <<<"$lista" || para "este arquivo não é uma cópia do Dreamstasy."
  for x in compose.yaml ajustes.env versao nucleo/configura.py config/seerr/settings.json; do grep -qxF "$x" <<<"$lista" || para "esta cópia está incompleta."; done
  novos_dados=$(tar -xOzf "$arq" ajustes.env | sed -n 's/^DS_DADOS=//p'); [ ! -f "$casa/ajustes.env" ] || novos_dados=$(sed -n 's/^DS_DADOS=//p' "$casa/ajustes.env")
  dados=${DREAMSTASY_DADOS:-$novos_dados}; DREAMSTASY_DADOS=$dados
  confere_maquina; confere_maquina_docker; novos_dados=$dados
  poe_docker; poe_usuario; poe_pastas "$dados"
  echo "2/4 Baixando os programas da versão da cópia ($(tar -xOzf "$arq" versao))"
  d=$(mktemp -d); tar -C "$d" -xzf "$arq" compose.yaml ajustes.env nucleo; baixa_de "$d/compose.yaml" "$d/ajustes.env"; rm -rf "$d"
  sem_interrupcao
  if [ -f "$casa/instalado" ]; then
    echo "3/4 Guardando o que há agora"
    [ "$(livre_gb)" -gt "$((2 * $(config_gb)))" ] || para "falta espaço no disco."
    { nucleo conta > "$casa/contagem.novo" 2>/dev/null && mv "$casa/contagem.novo" "$casa/contagem"; } || rm -f "$casa/contagem.novo" "$casa/contagem"
    desliga; guarda antes-de-restaurar; echo "$copia" > "$marca"
  else
    echo "3/4 Máquina nova: não há nada para guardar"
  fi
  echo "4/4 Restaurando e testando"
  volta "$arq" || para "a cópia não pôde ser aberta."
  liga_tudo || para "os programas não ligaram. Detalhes em $casa/ultimo-erro.log"
  prova || para "a cópia foi restaurada, mas o teste falhou."
  rm -f "$marca"; desligado=""; trap - EXIT
  echo; echo "Restaurado. O usuário e a senha são os da cópia."
  echo "Página inicial: http://$(meu_ip):7777"
  exit 0
fi

if [ "$modo" = --atualizar ]; then
  [ -f "$casa/instalado" ] || para "não há instalação completa para atualizar."
  [ "$aqui" != "$casa" ] || para "baixe a versão nova e rode este comando de dentro da pasta dela."
  de=$(cat "$casa/versao"); para_a=$(cat "$aqui/versao")
  [ "$(printf '%s\n%s\n' "$de" "$para_a" | sort -V | tail -1)" = "$para_a" ] || para "esta pasta tem a versão $para_a, mais antiga que a instalada ($de)."
  if cmp -s "$aqui/compose.yaml" "$casa/compose.yaml" && [ "$de" = "$para_a" ] && diff -rq -x __pycache__ "$aqui/nucleo" "$casa/nucleo" >/dev/null && diff -rq -x __pycache__ "$aqui/pagina" "$casa/pagina" >/dev/null && cmp -s "$aqui/instalar.sh" "$casa/instalar.sh"; then
    echo "Você já está na versão mais nova ($de)."; liga_tudo && prova || para "um programa não está respondendo."
    exit 0
  fi
  echo "Atualizando da versão $de para a $para_a"; echo
  echo "1/4 Conferindo os programas"
  [ "$(livre_gb)" -ge "$((2 * $(config_gb) + 6))" ] || para "falta espaço: são precisos $((2 * $(config_gb) + 6)) GB livres no disco dos programas."
  liga_tudo || para "os programas não ligaram. Nada foi alterado."
  nucleo confere </dev/null || para "conserte isto antes de atualizar. Nada foi alterado."
  echo "2/4 Baixando a versão nova; os programas continuam ligados"
  baixa_de "$aqui/compose.yaml" "$casa/ajustes.env"
  # contado por ultimo, para incluir o que chegou durante o download
  nucleo conta > "$casa/contagem.novo" 2>/dev/null && mv "$casa/contagem.novo" "$casa/contagem" || para "um programa não respondeu. Nada foi alterado."
  sem_interrupcao
  echo "3/4 Guardando uma cópia"
  desliga; guarda antes-de-atualizar; echo "$copia" > "$marca"; sync "$marca"
  echo "4/4 Ligando a versão nova e testando tudo (até 10 minutos)"
  velhas=$({ cat "$casa/compose.yaml" "$casa"/nucleo/ia-*.yaml 2>/dev/null || true; } | imagens) # antes da 0.10 não havia os da placa
  poe_arquivos; poe_config
  liga_tudo || para "a versão nova não ligou."
  prova || para "a versão nova não passou no teste."
  echo "$para_a" > "$casa/instalado"; conta_placa || true; rm -f "$marca"; desligado=""; trap - EXIT
  # guarda as 3 ultimas copias automaticas; as que a pessoa fez ficam todas
  ls -1t "$copias"/antes-de-*.tar.gz | tail -n +4 | xargs -r rm -f
  comm -23 <(echo "$velhas") <(cat "$casa/compose.yaml" "$casa"/nucleo/ia-*.yaml | imagens) | sed 's/:[^@/]*@/@/' | xargs -r docker image rm >/dev/null 2>&1 || true
  echo; echo "Atualizado para a versão $para_a. O usuário e a senha continuam os mesmos."
  exit 0
fi

echo "Dreamstasy"; echo
echo "1/5 Conferindo a máquina"
confere_maquina; confere_maquina_docker
[ ! -f "$casa/instalado" ] || cmp -s "$aqui/compose.yaml" "$casa/compose.yaml" || para "já existe uma instalação de outra versão. Use: sudo bash instalar.sh --atualizar"
[ "$modo" != --conferir ] || exit 0
poe_docker

echo "2/5 Seu usuário e sua senha"
echo "   Aviso: ao baixar por torrent, você também envia o arquivo a outras"
echo "   pessoas e responde pelo que compartilha."
if [ "$modo" = --entrada ]; then
  IFS= read -r usuario || true; IFS= read -r senha || true; quer_ia=nao; IFS= read -r quer_ia || true
else
  [ -t 0 ] || para "abra em um terminal ou use --entrada."
  read -rp "   Usuário: " usuario
  pede_senha
  quer_ia=nao; { read -r placa; read -r placa_nome; read -r placa_motivo; } < <(bash "$aqui/nucleo/placa.sh") || true
  echo; echo "   Legendas com IA (opcional)"
  echo "   Quando não existe legenda em português, uma IA traduz a original ou"
  echo "   escreve ouvindo o vídeo. Tudo roda neste computador."
  if [ "$placa" = nao ]; then
    echo "   Aqui não dá: $placa_motivo Precisa de uma igual ou"
    echo "   melhor que a RTX 2060 de 6 GB. As legendas prontas são buscadas normalmente."
  else
    read -rp "   A sua $placa_nome dá conta. Ligar a IA? [S/n] " r
    case "$r" in [nN]*) ;; *) quer_ia=sim ;; esac
  fi
fi
[[ "$usuario" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$ ]] || para "usuário: de 3 a 32 letras sem acento, números, ponto, traço ou sublinhado."
[ "${#senha}" -ge 10 ] || para "a senha precisa de 10 ou mais caracteres."

echo "3/5 Preparando"
poe_usuario
fuso=$(readlink -f /etc/localtime | sed -n 's#.*/zoneinfo/##p')
poe_arquivos
poe_ajustes "$dados" "$fuso"
poe_config
poe_pastas "$dados"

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
cp "$casa/versao" "$casa/instalado"; conta_placa
if [ "$quer_ia" = sim ]; then # se ela não ligar, a instalação continua valendo
  echo "   Ligando a IA das legendas. Baixando os programas dela; pode demorar."
  flock -u 9
  if r=$(bash "$casa/instalar.sh" --ia 2>&1 </dev/null 9>&-); then echo "   IA das legendas ligada na sua placa de vídeo."
  else r=$(sed -n 's/^Parou: //p' <<<"$r" | tail -1); echo "   A IA não foi ligada: ${r:-parou sem dizer o motivo.}"; fi
fi
eu=$(meu_ip)
echo
echo "Pronto! O mesmo usuário e senha valem em todos:"
echo "   Página inicial  http://${eu:-localhost}:7777   (comece por aqui)"
echo "   Assistir        http://${eu:-localhost}:8096"
echo "   Pedir           http://${eu:-localhost}:5055"
echo "   Fontes de busca http://${eu:-localhost}:9696   (vem vazio: adicione as que você pode usar)"
echo "   Downloads       http://${eu:-localhost}:8080"
echo "   Ajustes finos   Radarr :7878, Sonarr :8989, Bazarr (legendas) :6767"
