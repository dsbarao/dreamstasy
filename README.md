# Dreamstasy

Um servidor de filmes e séries que se instala sozinho: você escolhe **um usuário e uma senha**, e os programas já ficam ligados um no outro.

![Página inicial do Dreamstasy, com dados de exemplo](imagens/pagina-inicial.png)

> **Versão de teste.** Instalar, atualizar e restaurar já foram provados em um Debian 13 e em um Ubuntu 26.04 limpos. No Windows, só em um Windows 11 limpo. A IA foi provada no Linux com uma RTX 2060 de 6 GB e uma RX 7800 XT; no Windows, ainda não. Falta testar em outros sistemas, em NAS e em ARM.

| Programa | Para quê |
|---|---|
| Página inicial | ver tudo num lugar só: downloads, o que parou e legendas que faltam |
| Jellyfin | assistir |
| Seerr | pedir filmes e séries |
| Radarr | organizar filmes |
| Sonarr | organizar séries |
| Bazarr | buscar legendas em português e inglês |
| Ajudante de legendas | conferir cada legenda com o som, acertar o tempo e, se você quiser, traduzir com IA |
| Prowlarr | procurar nas fontes que você adicionar |
| FlareSolverr | abrir as fontes protegidas pelo Cloudflare; trabalha sozinho, sem tela |
| qBittorrent | baixar |

## Instalar

### Linux

Linux (Debian ou Ubuntu; nos outros, com o Docker já instalado), 4 GB de memória e 10 GB livres.

```bash
curl -fsSL https://github.com/dsbarao/dreamstasy/archive/refs/heads/principal.tar.gz | tar xz
sudo bash dreamstasy-principal/instalar.sh
```

Ele mostra um endereço. Abra no navegador, escolha usuário e senha e clique em **Instalar**. Prefere sem navegador? Use `sudo bash dreamstasy-principal/instalar.sh --terminal`.

Se algo falhar, rode de novo com o mesmo usuário e senha: o que já deu certo é mantido.

### Windows

Windows 11, ou Windows 10 na última versão, com 8 GB de memória e 25 GB livres.

1. Baixe o [arquivo do projeto](https://github.com/dsbarao/dreamstasy/archive/refs/heads/principal.zip) e escolha **Extrair tudo**.
2. Na pasta `windows`, abra **Instalar no Windows** e aceite o pedido de administrador. Se o Windows avisar que não conhece o arquivo, clique em **Mais informações** e **Executar assim mesmo**.
3. Se ele pedir para reiniciar, entre de novo: a instalação continua sozinha.
4. No navegador, escolha usuário e senha e clique em **Instalar**.

- Ele cria um Linux só dele (WSL), que não vê as pastas do Windows, e liga junto com o computador, mesmo sem ninguém entrar.
- TVs e celulares alcançam pela rede da casa. A rede precisa estar como **Particular** no Windows.
- Os vídeos ficam em `\\wsl.localhost\Dreamstasy\srv\dreamstasy`.
- Para atualizar, trocar a senha, guardar uma cópia, ligar a IA ou remover, abra o mesmo arquivo de novo: aparece um menu. Os comandos `sudo bash` deste texto são só para Linux.
- A IA das legendas pede uma placa NVIDIA e 16 GB de memória, porque o Windows dá metade dela ao Linux.

## Página inicial

Fica em `http://ENDERECO-DO-SERVIDOR:7777`, com o mesmo usuário e senha. Só entra quem administra o Jellyfin.

- **Filmes e séries:** a biblioteca do Jellyfin, com capas, busca, temporadas e continuar assistindo. Ao entrar na página, a mesma conta já serve. O botão Assistir abre a página do título no Jellyfin.
- **Precisa de você:** downloads que terminaram mas não entraram na biblioteca, com o motivo. Cada um traz os botões que servem: guardar com o título certo, usar a versão nova, procurar outra ou descartar. O repetido que o próprio programa buscou é descartado sozinho.
- **Downloads:** porcentagem, velocidade e tempo que falta. O que você apaga no Radarr ou no Sonarr sai também do qBittorrent; o que você pôs nele à mão fica.
- **Legendas que faltam:** quantos episódios já têm, um botão para procurar na hora e outro para dispensar o que você não quer legendar.
- **Programas:** avisa se algum parou.
- **Ajustes:** sete temas. Cada aparelho guarda o seu.

### App para Android

A mesma página, em um app, para Android 8 ou mais novo.

1. No celular, baixe o [app](https://github.com/dsbarao/dreamstasy/releases/latest/download/dreamstasy.apk) e abra o arquivo. O Android vai pedir para permitir a instalação.
2. Em **Ajustes**, escreva o endereço do servidor, o mesmo da página inicial.
3. Se você usa uma VPN como o Tailscale, escreva também o endereço de fora de casa. O app usa o que responder.

Ele procura versões novas neste projeto e só instala se você aceitar. Fora de casa, sem VPN, não funciona: o servidor não fica aberto na internet. O Android pode vir a limitar apps instalados fora da loja; se ele recusar, use a página no navegador.

## Legendas

Cada legenda brasileira que chega é comparada com o som do vídeo. Fora de tempo, é corrigida. De outra versão do filme, é devolvida e o Bazarr procura outra. As que você mesmo pôs podem ter o tempo corrigido, mas nunca são apagadas. A de antes fica guardada por 30 dias em `/opt/dreamstasy/config/legendas/guardadas`.

### Legendas com IA (opcional)

Quando não existe legenda brasileira, uma IA traduz a original ou, sem nenhuma, escreve ouvindo o vídeo. Ela roda **no seu servidor**: é de graça e nada do que você assiste sai dele. A legenda aparece como "TRADUZIDA POR IA" e sai sozinha quando chega uma feita por gente.

O instalador olha a sua placa de vídeo e já deixa marcada a melhor opção:

| O computador tem | O que acontece |
|---|---|
| Placa igual ou melhor que a **RTX 2060 de 6 GB** | a IA é oferecida, já marcada; um filme de 1h36 leva uns 8 minutos na RTX 2060 |
| Placa mais fraca, ou nenhuma | a IA não é oferecida, com o motivo na tela; o resto funciona igual |

- **NVIDIA:** RTX 2060 ou melhor (a 3050 fica de fora), 6 GB ou mais, driver 580 ou mais novo. Linux e Windows. Baixa cerca de 11 GB e pede 25 GB livres.
- **AMD:** RX 5600, RX 6600 ou melhor, 6 GB ou mais. Só no Linux. Baixa cerca de 6 GB e pede 12 GB livres.
- Também precisa de 8 GB de memória; no Windows, 16 GB.
- Erra mais do que uma pessoa, principalmente em gírias e nomes.

Para ligar depois, ou desligar e apagar com `--sem-ia`:

```bash
sudo bash /opt/dreamstasy/instalar.sh --ia
```

Quem já usava a IA só com o processador continua com ela.

## Trocar a senha

```bash
sudo bash /opt/dreamstasy/instalar.sh --senha
```

Abre a mesma página e troca nos 7 programas de uma vez. Não é preciso saber a senha antiga. TVs e celulares vão pedir a nova no Jellyfin. Se algo parar no meio, repita com a mesma senha nova.

## Atualizar

A página inicial avisa quando há versão nova. Para atualizar:

```bash
sudo bash /opt/dreamstasy/instalar.sh --atualizar
```

Ele baixa a versão nova, guarda uma cópia, liga a versão nova e testa tudo. **Se algo falhar, volta sozinho à versão de antes.** Se a luz cair no meio, rode de novo: ele primeiro volta, depois continua.

## Cópia de segurança

```bash
sudo bash /opt/dreamstasy/instalar.sh --copiar /pasta/de/destino
```

Guarda logins, ajustes e pedidos em um arquivo, sem os vídeos. O arquivo contém as chaves dos programas: guarde em lugar seguro. Para voltar a ele, nesta máquina ou em outra:

```bash
sudo bash dreamstasy-principal/instalar.sh --restaurar arquivo.tar.gz
```

Os vídeos precisam ser levados à parte, para a mesma pasta.

## Remover

```bash
sudo bash /opt/dreamstasy/instalar.sh --remover
```

Os vídeos nunca são apagados.

## Bom saber

- As chaves entre os programas são criadas na sua máquina e não aparecem na tela.
- A página de instalação roda sem poder de administrador, só aceita quem tem o código do endereço e fecha sozinha no fim. A senha passa pela sua rede sem criptografia, como no uso normal desses programas: instale em uma rede de confiança.
- A página inicial lê as chaves de cinco programas na própria máquina e não as mostra. Ela não consegue alterar os arquivos deles.
- O instalador não abre portas no roteador e não envia dados sobre você. Uma vez por dia, com a página inicial aberta, ela lê no site do projeto o número da versão mais nova.
- Legendas vêm de sites que não pedem conta. Para séries há português; para filmes, quase só inglês. Para filmes em português, use o quadro "Legendas em português" da página inicial para entrar na sua conta gratuita do [OpenSubtitles](https://www.opensubtitles.com/). É opcional; a senha dela fica guardada no Bazarr, na sua máquina, e entra na cópia de segurança.
- Nenhuma fonte de busca vem pronta. Adicione só as que você tem direito de usar. Cada fonte nova ganha sozinha a etiqueta `flaresolverr`, e ele só entra em ação se o site pedir. Alguns sites o recusam mesmo assim. Para uma fonte não passar por ele, tire a etiqueta dela no Prowlarr.
- Ao baixar por torrent, você também envia o arquivo a outras pessoas e responde pelo que compartilha.

## Para quem desenvolve

```bash
python3 -m unittest discover -s testes
```

Para ver as páginas sem instalar nada: `python3 testes/demo_pagina.py` (instalação) e `python3 testes/demo_inicio.py` (página inicial).

Os testes com os programas reais estão em [testes/real](testes/real/LEIA-ME.md).

`ferramentas/barreira.py` impede que dados pessoais e segredos entrem no projeto. Ative com `git config core.hooksPath ferramentas/ganchos` e aponte `dreamstasy.listapessoal` para uma lista sua, fora do projeto.

### Lançar uma versão

1. Mude o número em `versao` e em `pagina/novidades.json`, e escreva ali as novidades.
2. Rode os testes, os simulados e os reais.
3. Salve e rode `bash ferramentas/publica.sh`. Sem mais nada, ele só confere; com `--enviar`, envia. A marca `vNÚMERO` vai **antes** do ramo `principal`, porque o aviso aparece quando o ramo muda, e o pacote já precisa existir.

### Lançar uma versão do app

1. Mude `android/versao`: o número interno, que só cresce, e o nome.
2. Rode `bash ferramentas/publica-app.sh "Uma novidade" "Outra"`. Ele monta, confere o que há dentro do APK e escreve `pagina/app.json`. Precisa do SDK do Android e do Java.
3. Salve e use o `publica.sh`: ele envia o APK para as Releases **antes** do ramo, porque os celulares leem o `app.json` do ramo.

A chave que assina o app fica fora do projeto, em `~/.local/share/dreamstasy-app`. Guarde uma cópia: sem ela, ninguém consegue atualizar o app.

O campo `projeto` do `novidades.json` é o endereço do projeto, no Codeberg ou no GitHub. Vazio, nada é procurado.

## Problemas e licença

Achou um problema? [Abra um relato](https://github.com/dsbarao/dreamstasy/issues), sem senhas, chaves nem endereços seus.

O Dreamstasy não é feito nem apoiado pelos criadores dos programas que ele instala; os nomes são deles.

Criado por [dsbarao](https://github.com/dsbarao). Licença MIT. Os programas instalados têm as próprias licenças. A detecção de fala usa os pesos do [Silero VAD](https://github.com/snakers4/silero-vad) (MIT). A IA opcional baixa o [Gemma 4](https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf) (Apache 2.0) e o [Whisper](https://huggingface.co/ggerganov/whisper.cpp) (MIT). Os projetos [jelly-stack](https://github.com/VitorMartinsAlves/jelly-stack) e [arrstack](https://github.com/LavX/arrstack) ajudaram na pesquisa.
