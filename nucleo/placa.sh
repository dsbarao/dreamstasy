#!/bin/bash
# Diz se a placa de vídeo dá conta da IA. A régua é a RTX 2060 de 6 GB; abaixo dela a IA não é oferecida.
# Sai em 3 linhas: nvidia, amd ou nao; o nome da placa; por que não, em palavras simples.
r=${DS_RAIZ:-}; nome=""; motivo=""
diz() { printf '%s\n%s\n%s\n' "$1" "$nome" "$motivo"; exit 0; }
limpo() { tr -cd 'A-Za-z0-9 ()/.+-' <<<"$1" | cut -c1-60; }
[ "$(uname -m)" = x86_64 ] || { motivo="A IA ainda só funciona em processador Intel ou AMD."; diz nao; }

serve_nvidia() { # as anteriores à série RTX ficam fora: os programas da IA não aceitam mais
  [[ " $1 " =~ \ RTX\ (20[678]0|30[6-9]0|40[5-9]0|50[5-9]0)\  ]] || [[ " $1 " =~ \ RTX\ (PRO\ |A)?[4-6][05]00\  ]] || [[ $1 = *"TITAN RTX"* ]]
}
serve_amd() { # pelo número do chip: RX 5600 a 5700, RX 6600 em diante
  case $1 in 0x731f|0x73ff|0x73ef|0x73df|0x73af|0x73a5|0x73bf|0x7480|0x747e|0x744c|0x7550|0x7590) ;; *) return 1 ;; esac
}
tipo=nao; velha=""
ferramenta=$(PATH="$r/usr/lib/wsl/lib:$PATH:/usr/lib/wsl/lib" command -v nvidia-smi || true)
if [ -n "$ferramenta" ]; then
  while IFS=, read -r n mem drv; do
    [ -n "$mem" ] || continue
    n=$(limpo "${n#NVIDIA }"); n=${n#GeForce }; mem=${mem//[^0-9]/}; drv=${drv%%.*}; drv=${drv//[^0-9]/}
    nome=${nome:-$n}
    if serve_nvidia "$n" && [ "${mem:-0}" -ge 5900 ]; then
      nome=$n
      if [ "${drv:-0}" -ge 580 ]; then tipo=nvidia; break; fi
      velha=sim
    fi
  done < <(timeout 20 "$ferramenta" --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits 2>/dev/null)
fi
if [ "$tipo" = nao ]; then
  for d in "$r"/sys/class/drm/card[0-9]*/device; do
    [ -f "$d/vendor" ] || continue
    case $(cat "$d/vendor") in
      0x1002)
        mem=$(cat "$d/mem_info_vram_total" 2>/dev/null || echo 0); chip=$(cat "$d/device")
        if serve_amd "$chip" && [ "$((mem / 1048576))" -ge 5900 ] && compgen -G "$r/dev/dri/renderD*" >/dev/null; then nome="AMD Radeon de $(((mem + 536870912) / 1073741824)) GB"; tipo=amd; break; fi
        [ "$mem" -lt 2147483648 ] || nome=${nome:-AMD Radeon} ;;
      0x10de) [ -n "$ferramenta" ] || { nome="NVIDIA"; motivo="A placa NVIDIA está sem o programa oficial dela (driver). Instale-o e tente de novo."; } ;;
    esac
  done
fi
if [ "$tipo" = nao ]; then
  if [ -n "$velha" ]; then motivo="A sua $nome dá conta, mas o driver dela é antigo. Atualize o driver da NVIDIA e tente de novo."
  elif [ -n "$motivo" ]; then :
  elif [ -z "$ferramenta" ] && [ -e "$r/dev/dxg" ]; then motivo="No Windows, a IA só funciona com placa NVIDIA, e não encontrei uma."
  elif [ -n "$nome" ]; then motivo="A sua placa ($nome) fica abaixo do necessário."
  else motivo="Não encontrei uma placa de vídeo que dê conta."; fi
  diz nao
fi
[ "${DS_MEMORIA:-$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)}" -ge 7400 ] || {
  if [ -e "$r/dev/dxg" ]; then motivo="A sua $nome dá conta, mas o computador precisa de 16 GB de memória."; else motivo="A sua $nome dá conta, mas faltam 8 GB de memória."; fi; diz nao; }
motivo=""; diz "$tipo"
