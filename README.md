# Dreamstasy

Um servidor de filmes e séries que se instala sozinho: você escolhe **um usuário e uma senha**, e os programas já ficam ligados um no outro.

> **Em construção.** A instalação completa já foi provada em um Debian 13 limpo. A página de instalação ainda virá.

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

Se algo falhar, rode de novo com o mesmo usuário e senha: o que já deu certo é mantido.

## Remover

```bash
sudo bash /opt/dreamstasy/instalar.sh --remover
```

Os vídeos nunca são apagados.

## Bom saber

- As chaves entre os programas são criadas na sua máquina e não aparecem na tela.
- O instalador não abre portas no roteador e não envia dados sobre você.
- Nenhuma fonte de busca vem pronta. Adicione só as que você tem direito de usar.
- Ao baixar por torrent, você também envia o arquivo a outras pessoas e responde pelo que compartilha.

## Para quem desenvolve

```bash
python3 -m unittest discover -s testes
```

Os testes com os programas reais estão em [testes/real](testes/real/LEIA-ME.md).

`ferramentas/barreira.py` impede que dados pessoais e segredos entrem no projeto. Ative com `git config core.hooksPath ferramentas/ganchos` e aponte `dreamstasy.listapessoal` para uma lista sua, fora do projeto.

Licença MIT. Os programas instalados têm as próprias licenças. Os projetos [jelly-stack](https://github.com/VitorMartinsAlves/jelly-stack) e [arrstack](https://github.com/LavX/arrstack) ajudaram na pesquisa.
