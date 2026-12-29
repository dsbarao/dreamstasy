# bash fecha_terminal.sh "8 11 14": abre a página, manda instalar, fecha o terminal no meio e retoma por outra página. Apaga os ajustes.
abre() { (setsid sudo bash ds/instalar.sh > "$1" 2>&1 </dev/null &); for i in $(seq 120); do grep -q "#" "$1" && break; sleep .5; done; c=$(sed -n 's/.*#//p' "$1"); }
pede() { curl -s -o /dev/null -H "X-Codigo: $c" -H 'Content-Type: application/json' "$@"; }
for t in $1; do
  echo apagar | script -qec "sudo bash /opt/dreamstasy/instalar.sh --remover" /dev/null >/dev/null
  python3 - "$t" <<'P'
import json, os, pty, re, select, sys, time, urllib.request
pid, fd = pty.fork()
if pid == 0: os.execvp("sudo", ["sudo", "bash", "ds/instalar.sh"])
s = ""
while "Deixe este" not in s: s += os.read(fd, 4096).decode(errors="replace")
corpo = json.dumps({"usuario": "pessoa", "senha": 'Senha de "teste" $1'}).encode()
urllib.request.urlopen(urllib.request.Request("http://localhost:7700/instalar", corpo, {"X-Codigo": re.search(r"#([A-Z0-9]{8})", s)[1], "Content-Type": "application/json"}))
fim = time.time() + float(sys.argv[1])
while time.time() < fim:
    if select.select([fd], [], [], .5)[0]: os.read(fd, 4096)
os.close(fd); time.sleep(1)
P
  sobra=$(sudo docker ps -q --filter label=com.docker.compose.service=configura | wc -l)
  abre f.txt; pede -d '{"usuario":"pessoa","senha":"Senha de \"teste\" $1"}' localhost:7700/instalar
  for i in $(seq 60); do grep -qE "fecha sozinha|Tente de novo" f.txt && break; sleep 1; done
  echo "== fechado aos ${t}s (configurador vivo: $sobra), retomada: $(grep -c '\[ok\]' f.txt) ok, $(tail -1 f.txt) $(grep falhou f.txt)"
  pede localhost:7700/situacao; [ "$t" = "${1##* }" ] || sudo pkill -f "bash ds/instalar.sh"
done
sleep 33; echo "== páginas vivas 33s depois de pronto: $(pgrep -fc 'pagina/pagina.py')"
