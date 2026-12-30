#!/usr/bin/env bash
# publica.sh           confere tudo e não envia nada
# publica.sh --enviar  confere e envia a versão: primeiro a marca, depois o ramo
# O destino é o campo "projeto" de pagina/novidades.json.
set -euo pipefail
cd "$(dirname "$0")/.."
para() { echo "Parou: $*" >&2; exit 1; }
v=$(cat versao); onde=${DREAMSTASY_DESTINO:-$(sed -n 's/^ *"projeto": *"\([^"]*\)".*/\1/p' pagina/novidades.json)} # a variável é só para testes
[ -n "$onde" ] || para "falta o endereço do projeto em pagina/novidades.json."
campo() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" pagina/app.json 2>/dev/null; }
app=$(campo arquivo)
[ "$(git branch --show-current)" = principal ] || para "vá para o ramo principal."
[ -z "$(git status --porcelain)" ] || para "há mudanças que não foram salvas."
[ "$(sed -n 's/^ *"versao": *"\([^"]*\)".*/\1/p' pagina/novidades.json)" = "$v" ] || para "o número em versao e em novidades.json está diferente."
python3 ferramentas/barreira.py tudo
pids=(); for t in placa nucleo inicio pagina barreira legendas; do python3 -W ignore -m unittest "testes.test_$t" >/dev/null 2>&1 & pids+=($!); done
for p in "${pids[@]}"; do wait "$p" || para "um teste falhou. Rode: python3 -m unittest discover -s testes"; done
echo "Testes: tudo certo."
if git rev-parse -q --verify "refs/tags/v$v" >/dev/null && [ "$(git rev-parse "v$v^{commit}")" != "$(git rev-parse HEAD)" ]; then para "a versão $v já foi marcada em outro ponto. Mude o número."; fi
[ "${1:-}" = --enviar ] || { echo "Pronto para enviar a versão $v para $onde. Nada foi enviado."; exit 0; }
git tag -f "v$v" >/dev/null
if [ -n "$app" ] && ! curl -fsLo /dev/null "$app?$RANDOM"; then # o app primeiro: os celulares leem o app.json do ramo. O numero evita que o GitHub guarde o "nao existe"
  marca=${app%/*}; marca=${marca##*/}
  [ "$(sha256sum android/saida/dreamstasy.apk | cut -d' ' -f1)" = "$(campo sha256)" ] || para "android/saida/dreamstasy.apk não é o do app.json. Rode ferramentas/publica-app.sh."
  git tag -f "$marca" >/dev/null; git push "$onde" "refs/tags/$marca"
  gh release create "$marca" android/saida/dreamstasy.apk --repo "$onde" --verify-tag --latest --title "Dreamstasy para Android ${marca#app-}" --notes "$(python3 -c 'import json; print("\n".join("- " + n for n in json.load(open("pagina/app.json"))["novidades"]))')"
  curl -fsLo /dev/null --retry 8 --retry-delay 5 --retry-all-errors "$app" || para "o app foi enviado, mas ainda não dá para baixar. Rode de novo."
fi
git push "$onde" "refs/tags/v$v"
git push "$onde" principal
echo "Versão $v publicada em $onde"
