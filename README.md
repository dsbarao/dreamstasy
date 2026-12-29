# Dreamstasy

Um servidor de filmes e séries que se instala sozinho: você escolhe **um usuário e uma senha**, e os programas já ficam ligados um no outro.

> **Em construção.** A instalação pela página já foi provada em um Debian 13 e em um Ubuntu 26.04 limpos. Falta testar em outros sistemas.

| Programa | Para quê |
|---|---|
| Jellyfin | assistir |
| Seerr | pedir filmes e séries |
| Radarr | organizar filmes |
| Sonarr | organizar séries |
| Bazarr | buscar legendas em português e inglês |
| Prowlarr | procurar nas fontes que você adicionar |
| qBittorrent | baixar |

## Instalar

Linux (Debian ou Ubuntu; nos outros, com o Docker já instalado), 4 GB de memória e 10 GB livres.

```bash
sudo bash instalar.sh
```

Ele mostra um endereço. Abra no navegador, escolha usuário e senha e clique em **Instalar**. Prefere sem navegador? Use `sudo bash instalar.sh --terminal`.

Se algo falhar, rode de novo com o mesmo usuário e senha: o que já deu certo é mantido.

## Trocar a senha

```bash
sudo bash /opt/dreamstasy/instalar.sh --senha
```

Abre a mesma página e troca nos 7 programas de uma vez. Não é preciso saber a senha antiga. TVs e celulares vão pedir a nova no Jellyfin. Se algo parar no meio, repita com a mesma senha nova.

## Remover

```bash
sudo bash /opt/dreamstasy/instalar.sh --remover
```

Os vídeos nunca são apagados.

## Bom saber

- As chaves entre os programas são criadas na sua máquina e não aparecem na tela.
- A página de instalação roda sem poder de administrador, só aceita quem tem o código do endereço e fecha sozinha no fim. A senha passa pela sua rede sem criptografia, como no uso normal desses programas: instale em uma rede de confiança.
- O instalador não abre portas no roteador e não envia dados sobre você.
- Nenhuma fonte de busca vem pronta. Adicione só as que você tem direito de usar.
- Ao baixar por torrent, você também envia o arquivo a outras pessoas e responde pelo que compartilha.

## Para quem desenvolve

```bash
python3 -m unittest discover -s testes
```

Para ver a página sem instalar nada: `python3 testes/demo_pagina.py`.

Os testes com os programas reais estão em [testes/real](testes/real/LEIA-ME.md).

`ferramentas/barreira.py` impede que dados pessoais e segredos entrem no projeto. Ative com `git config core.hooksPath ferramentas/ganchos` e aponte `dreamstasy.listapessoal` para uma lista sua, fora do projeto.

Licença MIT. Os programas instalados têm as próprias licenças. Os projetos [jelly-stack](https://github.com/VitorMartinsAlves/jelly-stack) e [arrstack](https://github.com/LavX/arrstack) ajudaram na pesquisa.
