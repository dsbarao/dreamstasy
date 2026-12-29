# Teste em máquina limpa

Só para uma máquina virtual descartável: estes testes apagam a instalação e os ajustes.

Com o projeto em `~/ds` e estes arquivos na pasta pessoal da máquina de teste:

| Comando | Prova que |
|---|---|
| `bash roda.sh s1.txt` | instala do zero; a saída termina em `codigo=0` |
| `sudo python3 sigilo.py` | nenhuma chave ou senha aparece em logs, saídas ou ajustes do Docker |
| `sudo python3 filme.py` | um vídeo gerado na hora vai do download ao Jellyfin sem ocupar o dobro |
| `bash interrompe.sh "2 4 6 9" porta` | instalação morta no meio se completa depois; porta ocupada é avisada |
