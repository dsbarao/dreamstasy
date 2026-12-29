# bash troca_senha.sh: com a instalação pronta, troca a senha pela página, interrompe outra troca no meio e completa. Volta à senha de teste no fim.
abre() { (setsid sudo bash /opt/dreamstasy/instalar.sh --senha > "$1" 2>&1 </dev/null &); for i in $(seq 40); do grep -q "#" "$1" && break; sleep .5; done; c=$(sed -n 's/.*#//p' "$1"); }
manda() { curl -s -H "X-Codigo: $c" -H 'Content-Type: application/json' -d "{\"senha\":\"$1\"}" localhost:7700/instalar; }
fim() { for i in $(seq 45); do grep -qE "fecha sozinha|Tente de novo" "$1" && break; sleep 1; done; echo "   $(grep -c '\[ok\]' "$1") ok; $(grep -E 'falhou|trocada|Parou' "$1")"; }
fecha() { sudo pkill -f "bash /opt/dreamstasy/instalar.sh --senha"; sleep 1; [ "$(pgrep -fc pagina/pagina.py)" = 0 ] || echo "   PÁGINA SOBROU"; }
# o qBittorrent bloqueia por uma hora quem erra a senha cinco vezes, e aqui se erra de propósito: religar limpa
quem() { sudo docker restart dreamstasy-qbittorrent-1 >/dev/null; for i in $(seq 20); do curl -s -o /dev/null localhost:8080 && break; sleep .5; done; bash login.sh "$1" | paste -sd' '; }
A='Senha de "teste" $1'; B='Outra senha 2 ção'; C='Terceira senha 3'
echo "antiga: $(quem "$A")"
echo "== troca pela página"; abre t1.txt; manda "$B"; fim t1.txt; fecha; echo "nova:   $(quem "$B")"; echo "antiga: $(quem "$A")"
for t in 2 4; do
  echo "== interrompida aos ${t}s"; abre t2.txt; manda "$C$t"; sleep $t; fecha; sudo pkill -f "[d]ocker.compose"; sleep 1; echo "   no meio: $(quem "$C$t")"
  abre t3.txt; manda "$C$t"; fim t3.txt; fecha; echo "nova:   $(quem "$C$t")"
done
echo "== reinstalar por cima com a nova"; printf 'pessoa\n%s\n' "${C}4" | sudo bash ds/instalar.sh --entrada > t4.txt 2>&1; grep -c '\[ok\]' t4.txt; grep -E 'falhou|Tudo' t4.txt
echo "== volta pela entrada"; printf '%s\n' "$A" | sudo bash /opt/dreamstasy/instalar.sh --senha --entrada 2>&1 | grep -E 'falhou|trocada'; echo "teste:  $(quem "$A")"
for x in "$B" "$C"; do sudo grep -rlF "$x" t?.txt /opt/dreamstasy 2>/dev/null; for k in $(sudo docker ps -aq); do sudo docker logs $k 2>&1 | grep -cF "$x"; done | sort -u; done | sort -u | paste -sd' ' | sed 's/^/vazamentos (0 = nenhum): /'
