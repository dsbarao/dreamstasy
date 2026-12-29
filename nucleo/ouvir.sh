#!/bin/bash
# Fica ao lado do programa que ouve (whisper.cpp), sem internet: espera um pedido na pasta, faz e avisa.
cd /trabalho/ia/ouvir || exit 1
if [ -f fazendo ]; then rm -f fazendo; echo 1 > fim; fi # caiu no meio: quem pediu tenta de novo depois
while :; do
  if [ -f pedido ] && [ -f /trabalho/ia/ouvido.bin ]; then
    mv -f pedido fazendo; mapfile -t a < fazendo; c=0
    timeout "${a[0]}" nice -n 15 /app/build/bin/whisper-cli -t "$(nproc)" -m /trabalho/ia/ouvido.bin -mc 0 -sns "${a[@]:1}" >/dev/null 2>conta || c=$?
    rm -f fazendo; echo "$c" > fim.novo; mv -f fim.novo fim
  fi
  sleep 1
done
