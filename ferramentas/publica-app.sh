#!/usr/bin/env bash
# publica-app.sh "Novidade" ["Outra"...]   monta o app, confere o que ha dentro dele e escreve pagina/app.json. Nao envia nada.
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { echo "Diga ao menos uma novidade." >&2; exit 1; }
if env | grep -q '^DS_APP_'; then echo "Ha variaveis DS_APP_ de teste ligadas. Abra outro terminal." >&2; exit 1; fi
android/monta.sh
python3 ferramentas/barreira.py apk android/saida/dreamstasy.apk
python3 - "$@" <<'P'
import hashlib, json, sys
b = open("android/saida/dreamstasy.apk", "rb").read(); numero, nome = open("android/versao").read().split(); projeto = json.load(open("pagina/novidades.json"))["projeto"]
with open("pagina/app.json", "w", encoding="utf-8") as f:
    f.write(json.dumps({"versao": int(numero), "nome": nome, "novidades": sys.argv[1:], "tamanho": len(b), "sha256": hashlib.sha256(b).hexdigest(),
                        "arquivo": f"{projeto}/releases/download/app-{nome}/dreamstasy.apk"}, ensure_ascii=False, indent=2) + "\n")
P
echo "Escrito pagina/app.json. Salve e rode ferramentas/publica.sh"
