# Teste em máquina limpa

Só para uma máquina virtual descartável: estes testes apagam a instalação e os ajustes.

Com o projeto em `~/ds` e estes arquivos na pasta pessoal da máquina de teste:

| Comando | Prova que |
|---|---|
| `bash roda.sh s1.txt` | instala do zero; a saída termina em `codigo=0` |
| `sudo python3 sigilo.py` | nenhuma chave ou senha aparece em logs, saídas ou ajustes do Docker |
| `sudo python3 pedido.py` | um filme e uma série pedidos na Seerr chegam ao Jellyfin sem ocupar o dobro (vídeos gerados na hora) |
| `sudo python3 apagados.py` | o que se apaga no Radarr ou no Sonarr sai do qBittorrent, e só isso (depois de `pedido.py`; rode por último) |
| `sudo python3 inicio.py` | a página inicial mostra tudo, sem chaves, e guarda um download com nome errado (depois de `pedido.py`) |
| `python3 versao_antiga.py novo ds` | prepara uma versão 0.4 com programas mais antigos, para instalar antes |
| `bash atualiza.sh ruim`, depois `bom` | a atualização com falha volta sozinha; a boa funciona e mantém tudo |
| `sudo python3 novidade.py` | aviso de versão nova, download dela, pacote estragado recusado e legendas dispensadas (depois de `pedido.py`) |
| `bash interrompe.sh` | Ctrl+C volta ao que era; fechar o terminal não atrapalha |
| `sudo python3 legenda.py` | o Bazarr baixa legendas reais para filmes em domínio público (depois de `pedido.py`) |
| `sudo python3 cloudflare.py` | uma fonte de mentira, protegida como o Cloudflare faz, só abre pelo FlareSolverr; a etiqueta entra sozinha |
| `sudo python3 som.py PASSO` | legendas conferidas com voz de verdade, devolvidas, corrigidas e feitas pela IA; os passos estão no começo do arquivo (depois de `pedido.py`) |
| `sudo python3 conta_legendas.py` | a conta opcional do OpenSubtitles é guardada, recusada quando errada e desligada, sem aparecer na tela nem nos registros (depois de `pedido.py`) |
| `bash troca_senha.sh` | a senha nova vale nos 7 programas e a antiga em nenhum, mesmo com a página interrompida |
| `bash troca_metade.sh` | uma troca morta pela metade se completa ao repetir |
| `bash fecha_terminal.sh "5 8 12"` | terminal fechado no meio da instalação pela página: a próxima página completa |
| `bash interrompe.sh "3 9 15 22" porta` | instalação morta no meio se completa depois; porta ocupada é avisada |
