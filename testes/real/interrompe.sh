limpa() { echo apagar | script -qec "sudo bash /opt/dreamstasy/instalar.sh --remover" /dev/null >/dev/null 2>&1; }
for t in $1; do limpa
  (printf 'pessoa\nSenha de "teste" $1\n' | sudo setsid bash ds/instalar.sh --entrada >/dev/null 2>&1 &); sleep "$t"
  sudo pkill -9 -f "[d]s/instalar.sh"; sudo pkill -9 -f "[d]ocker compose|[d]ocker-compose"; sleep 1
  n=$(sudo docker ps -a --format x | wc -l); bash roda.sh m.txt
  echo "== morta aos ${t}s ($n conteineres), repetida: $(grep -cE '\[ok\]' m.txt) ok, $(tail -1 m.txt) $(grep -E 'falhou|Parou' m.txt)"
done
if [ -n "$2" ]; then limpa; python3 -m http.server 8096 >/dev/null 2>&1 & p=$!; sleep 1; bash roda.sh p.txt; echo "== porta ocupada:"; tail -2 p.txt; kill $p; sudo docker ps -aq | wc -l; fi
