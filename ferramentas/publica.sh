#!/usr/bin/env bash
# publica.sh           confere tudo e não envia nada
# publica.sh --enviar  confere e envia a versão: primeiro a marca, depois o ramo
# O destino é o campo "projeto" de pagina/novidades.json. O site pede o usuário e o código de acesso na hora; aqui nada fica guardado.
set -euo pipefail
cd "$(dirname "$0")/.."
para() { echo "Parou: $*" >&2; exit 1; }
v=$(cat versao); onde=${DREAMSTASY_DESTINO:-$(sed -n 's/^ *"projeto": *"\([^"]*\)".*/\1/p' pagina/novidades.json)} # a variável é só para testes
[ -n "$onde" ] || para "falta o endereço do projeto em pagina/novidades.json."
! grep -q 'codeberg.org/CONTA/' README.md || para "falta trocar CONTA pelo nome da conta no README.md."
[ "$(git branch --show-current)" = principal ] || para "vá para o ramo principal."
[ -z "$(git status --porcelain)" ] || para "há mudanças que não foram salvas."
[ "$(sed -n 's/^ *"versao": *"\([^"]*\)".*/\1/p' pagina/novidades.json)" = "$v" ] || para "o número em versao e em novidades.json está diferente."
python3 ferramentas/barreira.py tudo
pids=(); for t in nucleo inicio pagina barreira; do python3 -W ignore -m unittest "testes.test_$t" >/dev/null 2>&1 & pids+=($!); done
for p in "${pids[@]}"; do wait "$p" || para "um teste falhou. Rode: python3 -m unittest discover -s testes"; done
echo "Testes: tudo certo."
if git rev-parse -q --verify "refs/tags/v$v" >/dev/null && [ "$(git rev-parse "v$v^{commit}")" != "$(git rev-parse HEAD)" ]; then para "a versão $v já foi marcada em outro ponto. Mude o número."; fi
[ "${1:-}" = --enviar ] || { echo "Pronto para enviar a versão $v para $onde. Nada foi enviado."; exit 0; }
git tag -f "v$v" >/dev/null
# sem o gerenciador de senhas do computador, que poderia usar outra conta
git -c credential.helper= push "$onde" "refs/tags/v$v"
git -c credential.helper= push "$onde" principal
echo "Versão $v publicada em $onde"
