#!/usr/bin/env bash
# Gera e assina o app, sem Gradle: so com o SDK do Android e o Java.
#   SDK_ANDROID=/caminho android/monta.sh      (padrao: ~/Android/Sdk)
# A chave fica fora do projeto, em ~/.local/share/dreamstasy-app. Guarde copia: sem ela, ninguem consegue atualizar o app.
# Para testes: DS_APP_VERSAO="2 1.1", DS_APP_CHAVES, DS_APP_SAIDA, DS_APP_AVISO e DS_APP_ARQUIVOS trocam versao, chave, destino e de onde vem a atualizacao. DS_APP_DEPURA=1 deixa abrir o depurador.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
projeto=$(sed -n 's/^ *"projeto": *"\([^"]*\)".*/\1/p' ../pagina/novidades.json); projeto=${projeto%.git}
read -r VERSAO NOME <<< "${DS_APP_VERSAO:-$(cat versao)}"     # numero interno e nome
AVISO=${DS_APP_AVISO:-${projeto/github.com/raw.githubusercontent.com}/principal/pagina/app.json}
ARQUIVOS=${DS_APP_ARQUIVOS:-$projeto/releases/download/}
MINIMO=26; ALVO=35
SDK=${SDK_ANDROID:-$HOME/Android/Sdk}
B=$(printf '%s\n' "$SDK"/build-tools/* | sort -V | tail -1); J=$(printf '%s\n' "$SDK"/platforms/android-*/android.jar | sort -V | tail -1)
CHAVES=${DS_APP_CHAVES:-$HOME/.local/share/dreamstasy-app}
APK=$(readlink -m "${DS_APP_SAIDA:-saida/dreamstasy.apk}")
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T"/{java,classes,dex,assets/pagina/app} "$(dirname "$APK")"

cp ../pagina/inicio.html "$T/assets/pagina/index.html"; cp ../pagina/app/*.css ../pagina/app/*.js "$T/assets/pagina/app/"   # a mesma pagina do servidor
printf 'package io.github.dsbarao.dreamstasy;\n\n/** Gerado por monta.sh. */\nfinal class Fonte {\n    static final String AVISO = "%s", ARQUIVOS = "%s";\n    private Fonte() {}\n}\n' "$AVISO" "$ARQUIVOS" > "$T/java/Fonte.java"
"$B/aapt2" compile --dir res -o "$T/res.zip"
"$B/aapt2" link -o "$T/base.apk" -I "$J" --manifest AndroidManifest.xml -A "$T/assets" --java "$T/java" \
  --min-sdk-version $MINIMO --target-sdk-version $ALVO --version-code "$VERSAO" --version-name "$NOME" ${DS_APP_DEPURA:+--debug-mode} "$T/res.zip"
find java "$T/java" -name '*.java' -print0 | xargs -0 javac -nowarn -Xlint:-options --release 11 -encoding UTF-8 -cp "$J" -d "$T/classes"
find "$T/classes" -name '*.class' -print0 | xargs -0 "$B/d8" --release --lib "$J" --min-api $MINIMO --output "$T/dex"
(cd "$T/dex" && jar --update --file ../base.apk --no-manifest classes.dex)
"$B/zipalign" -f 4 "$T/base.apk" "$T/alinhado.apk"

if [ ! -f "$CHAVES/assinatura.p12" ]; then
  (umask 077; mkdir -p "$CHAVES"; head -c 24 /dev/urandom | base64 | tr -d '\n' > "$CHAVES/senha"
   keytool -genkeypair -keystore "$CHAVES/assinatura.p12" -storetype PKCS12 -storepass:file "$CHAVES/senha" -alias dreamstasy \
     -keyalg RSA -keysize 3072 -validity 10950 -dname "CN=Dreamstasy" 2>/dev/null)
fi
"$B/apksigner" sign --ks "$CHAVES/assinatura.p12" --ks-pass "file:$CHAVES/senha" --out "$APK" "$T/alinhado.apk"
"$B/apksigner" verify --min-sdk-version $MINIMO "$APK"
rm -f "$APK.idsig"
echo "Pronto: $APK ($(du -h "$APK" | cut -f1)), versão $NOME"
