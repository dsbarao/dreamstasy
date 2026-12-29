# bash interrompe.sh: Ctrl+C e terminal fechado no meio da atualização (de uma 0.4 instalada para ~/novo)
espera() { for i in $(seq 400); do sudo test -f /opt/dreamstasy/atualizando && return; sleep 0.2; done; echo "nao chegou"; }
printf 'import os,pty,signal,sys\npid,fd=pty.fork()\nif pid==0:\n    for s in (2,3): signal.signal(s,signal.SIG_DFL)\n    os.execvp("sudo",["sudo","bash","novo/instalar.sh","--atualizar"])\nopen("pty.pid","w").write(str(os.getpid()))\nsignal.signal(signal.SIGUSR1,lambda *a: os.write(fd,b"\\x03"))\nwhile True:\n    try: d=os.read(fd,4096)\n    except InterruptedError: continue\n    except OSError: break\n    if not d: break\n    open("pty.txt","ab").write(d)\n' > terminal.py
rm -f pty.txt; python3 terminal.py & espera; sleep 5; kill -USR1 $(cat pty.pid); sleep 1; kill -USR1 $(cat pty.pid); wait
echo "== Ctrl+C duas vezes"; grep -v "\[ok\]" pty.txt | tail -5; sudo cat /opt/dreamstasy/versao; sudo test -f /opt/dreamstasy/atualizando && echo MARCA
rm -f pty.txt; python3 terminal.py & espera; sleep 3; kill -9 $(cat pty.pid); wait 2>/dev/null
for i in $(seq 60); do sudo test -f /opt/dreamstasy/atualizando || break; sleep 2; done; sleep 2
echo "== terminal fechado"; sudo tail -2 /var/log/dreamstasy-manutencao.log; sudo cat /opt/dreamstasy/versao /opt/dreamstasy/instalado
bash login.sh 'Senha de "teste" $1' | paste -sd' '
