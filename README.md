# Do Roteiro ao Vídeo

![Do Roteiro ao Vídeo](assets/banner.svg)

<p align="center"><img src="assets/logo.svg" alt="Logotipo Do Roteiro ao Vídeo" width="120"></p>

Transforma um roteiro em texto em storyboard, legendas com tempos calculados e um vídeo-rascunho de slides — para revisar ritmo e texto antes de gravar de verdade.

> **Status:** MVP funcional testado em 2026-12-17. Gera storyboard, `.srt` e MP4 de verdade com Python + ffmpeg, mas o vídeo é um rascunho de slides silenciosos — leia os limites honestos abaixo.

## O que ele faz de verdade hoje

- Lê um roteiro `.txt` com cenas separadas por linha em branco ou por cabeçalhos `Cena 1: Título`. Dentro da cena, `[tela: ...]` define o texto do slide e `[visual: ...]` a sugestão visual.
- Gera o **storyboard estruturado** em `storyboard.json` e `storyboard.md`: cenas, início/fim, duração estimada, narração, texto na tela, sugestão visual e cor do slide.
- Duração de cada cena estimada pelo ritmo de leitura da narração (padrão: 150 palavras/minuto + pausa curta, mínimo de 2,5s por cena; ajuste com `--palavras-por-minuto`).
- Sugestão visual por **regras de palavras-chave** (ex.: "código/Python" → gravação de tela; "praia/natureza" → foto de paisagem), quando você não informa `[visual: ...]`.
- Gera `legendas.srt` com tempos calculados cena a cena, dividindo a narração em falas proporcionais.
- Gera o comando ffmpeg em `comando-ffmpeg.txt` e, com `--executar`, monta o MP4-rascunho: um slide colorido com título e texto por cena, mais faixa de silêncio.

## E a "IA"/multiagente? (honestidade)

**Não há modelo de IA, geração de imagem nem voz sintética neste MVP.** As sugestões visuais são regras de palavras-chave e as durações são estimativas por ritmo de leitura. O storyboard em JSON é o ponto de extensão: depois, cada cena pode ganhar imagem e narração de verdade (geradas ou gravadas por você) sem mudar o formato. Detalhes em [`docs/architecture.md`](docs/architecture.md).

## Instalação

Pré-requisitos: Python 3.11+ (só biblioteca padrão, nada para instalar via pip). O [ffmpeg](https://ffmpeg.org/) só é necessário para gerar o MP4 com `--executar`; storyboard e legendas funcionam sem ele.

```bash
git clone https://github.com/AllisonGrativol/do-roteiro-ao-video.git
cd do-roteiro-ao-video
python3 src/main.py --help
```

## Uso

Com o roteiro de exemplo do repositório, gerando também o vídeo:

```bash
python3 src/main.py examples/roteiro-exemplo.txt --executar
# gera output/storyboard.json, output/storyboard.md, output/legendas.srt,
# output/comando-ffmpeg.txt e output/video-rascunho.mp4
```

Sem arquivo, com o exemplo embutido, só storyboard e legendas:

```bash
python3 src/main.py --exemplo
```

Formato do roteiro:

```text
Cena 1: Abertura
[tela: Meu primeiro vídeo]
Hoje eu vou mostrar como transformei um roteiro em vídeo...

Cena 2: O código
[visual: Gravação da tela do terminal]
O programa lê o roteiro e divide em cenas...
```

### Exemplo real executado (2026-12-17)

```text
$ python3 src/main.py examples/roteiro-exemplo.txt --executar
Cenas: 3 | duração total estimada: 24.7s
  1. Abertura — 0.0s a 7.7s — "Meu primeiro vídeo"
  2. O código — 7.7s a 15.4s — "O programa lê o roteiro, divide em cenas e calcula quanto…"
  3. Fechamento — 15.4s a 24.7s — "No final ele gera as legendas e monta um rascunho do vídeo…"
Storyboard: output/storyboard.json e output/storyboard.md
Legendas: output/legendas.srt
Comando ffmpeg: output/comando-ffmpeg.txt
Executando ffmpeg...
Vídeo-rascunho gerado: output/video-rascunho.mp4
```

Resultado conferido com `ffprobe`: MP4 1280×720, 24,7s, com faixa de áudio (silêncio). As legendas geradas começam em `00:00:00,000` e terminam exatamente no fim da última cena.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

14 testes (unittest, sem rede). O teste que gera MP4 é pulado automaticamente se o ffmpeg não estiver instalado. Em 2026-12-17: **14 passaram**.

## Limites honestos

- O vídeo gerado é um **rascunho de slides coloridos com texto, sem voz e sem imagens** — serve para revisar ritmo/texto, não para publicar como vídeo final.
- Durações são estimativas por palavras/minuto; sua narração real pode ser mais rápida ou mais lenta.
- Sugestão visual é regra de palavra-chave: pode errar o contexto (ex.: "banco" de sentar vs. banco de dinheiro).
- Sem transições, zoom ou animação nos slides; cortes secos entre cenas.

## Estrutura

```text
.
├── assets/banner.svg
├── docs/architecture.md
├── examples/roteiro-exemplo.txt
├── src/main.py          # parser do roteiro, storyboard, .srt e ffmpeg
├── tests/test_main.py
├── .gitignore
├── LICENSE
├── PROMPT-MUSE.md
└── README.md
```

## Roadmap

- [x] Menor caso de uso funcional (roteiro → storyboard + .srt + MP4-rascunho)
- [x] Testes automatizados e exemplo reproduzível
- [ ] Usar imagens reais por cena (arquivos locais indicados no roteiro)
- [ ] Narração gravada por cena substituindo o silêncio
- [ ] Transições simples entre slides

## PROMPT PARA COLOCAR NO MUSE

Copie o texto abaixo e cole no Muse para ele instalar, implementar, testar e deixar esta ferramenta funcionando no seu computador:

```text
Muse, instale e deixe funcionando neste computador a ferramenta Do Roteiro ao Vídeo.

Repositório: https://github.com/AllisonGrativol/do-roteiro-ao-video
O que ela é: Pipeline multiagente para transformar roteiros em planos de produção e vídeos editados.
Topics do projeto: python, multi-agent, video, automation, ai, educacao

Faça tudo, nesta ordem, sem pular etapa:

1. ANALISE O REPOSITÓRIO INTEIRO antes de programar: README.md, docs/architecture.md, descrição, topics e estrutura de pastas. Entenda qual é a ferramenta, para quem ela serve e qual é o menor funcionamento real e útil dela. Se algo estiver ambíguo, escolha a opção mais simples e segura e me diga o que escolheu.

2. IMPLEMENTE O CÓDIGO COMPLETO E FUNCIONAL dentro de src/, certinho e organizado: ponto de entrada claro (ex.: src/main.py ou CLI equivalente), código limpo e comentado em português onde ajudar, mensagens de erro claras, sem senha/token/dado pessoal no código, e requirements.txt ou pyproject.toml quando houver dependências (prefira biblioteca padrão e ferramentas gratuitas). Nada de código de mentira, função vazia ou "TODO" no caminho principal.

3. CRIE TESTES em tests/ cobrindo o caminho principal e os erros mais comuns, e RODE os testes até todos passarem. Se um teste falhar, corrija o código, não o teste só para passar.

4. INSTALE A FERRAMENTA NESTE COMPUTADOR: baixe/clone o repositório, instale as dependências, configure o que for preciso e deixe um comando ou atalho pronto para eu usar. Peça minha confirmação antes de instalar algo fora da pasta do projeto ou que peça permissão de administrador, e não apague meus arquivos.

5. DOCUMENTE INSTALAÇÃO E USO passo a passo no README, em português brasileiro simples, com exemplos reais de comando (entrada e saída esperada), para qualquer pessoa saber utilizar a ferramenta certinho sem precisar adivinhar nada. Atualize o README somente com o que foi realmente implementado e testado — nunca apresente como pronto algo que não funciona.

6. ORGANIZE AS IMAGENS: mantenha o banner em assets/banner.svg referenciado no topo do README e, quando fizer sentido, adicione diagrama ou imagem de exemplo em assets/ explicando o fluxo da ferramenta. Deixe a estrutura profissional: README, PROMPT-MUSE.md, docs/architecture.md, LICENSE, .gitignore, src/, tests/ e assets/.

RESPONSABILIDADE: respeite direitos autorais, privacidade, consentimento das pessoas e os termos de uso dos serviços envolvidos. Não implemente nada para burlar proteções, coletar dados de terceiros sem consentimento ou usar a ferramenta de forma abusiva.

7. VERIFIQUE EXECUTANDO DE VERDADE: rode a ferramenta com um exemplo real, mostre a saída, rode os testes de novo e só considere pronto quando funcionar. No final, me entregue um resumo curto: o que a ferramenta faz, onde ficou instalada, o comando para usar, o que foi testado e passou, e como desinstalar se eu quiser.

Meta: sair de repositório só organizado para ferramenta nota 10 — funcionando, testada, documentada e bonita.

AUTONOMIA TOTAL (prompt único): este é um super prompt de ponta a ponta — eu mando uma vez só e você faz tudo lá dentro, sem eu precisar mandar vários comandos depois. Não pare no meio, não faça perguntas desnecessárias e decida sozinho todos os detalhes razoáveis (estrutura, nomes de arquivos, biblioteca gratuita, formato de saída). Só pare e me pergunte se houver bloqueio real de permissão/segurança ou uma decisão que só eu posso tomar. Se uma etapa falhar, tente outra forma segura antes de desistir, e continue até a ferramenta estar funcionando e testada.
```

## Licença

MIT. Consulte `LICENSE`.
