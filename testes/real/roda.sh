#!/bin/bash
# roda.sh SAIDA: instala com a conta de teste, mede o tempo e guarda a saida
ini=$SECONDS
printf 'pessoa\nSenha de "teste" $1\n' | sudo bash ds/instalar.sh --entrada > "$1" 2>&1
echo "fim codigo=$? segundos=$((SECONDS-ini))" >> "$1"
