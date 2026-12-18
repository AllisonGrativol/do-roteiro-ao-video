# Arquitetura — Do Roteiro ao Vídeo

## Visão geral

CLI em Python (só biblioteca padrão, `src/main.py`) que transforma um
roteiro em texto em storyboard estruturado, legendas `.srt` com tempos
calculados e um vídeo-rascunho de slides montado com ffmpeg.

```text
roteiro.txt ─► parser de cenas ─► storyboard (JSON/Markdown)
                    │                    │
                    │                    ├─► legendas.srt (tempos por cena)
                    │                    └─► slides .txt por cena
                    ▼                             │
        duração por palavras/minuto               ▼
        sugestão visual por palavras-chave   comando ffmpeg ──--executar──► MP4
```

## Componentes

- **Parser do roteiro** (`analisar_roteiro`): cenas separadas por linha em
  branco ou cabeçalhos `Cena N: Título`; marcadores opcionais
  `[tela: ...]` (texto do slide) e `[visual: ...]` (sugestão visual).
- **Duração estimada** (`estimar_duracao`): palavras da narração ÷ ritmo
  de leitura (`--palavras-por-minuto`, padrão 150) + pausa de 0,5s, com
  mínimo de 2,5s por cena.
- **Sugestão visual** (`sugerir_visual`): regras de palavras-chave
  (`REGRAS_VISUAIS`); a primeira regra que casar vence. É heurística
  assumida, não entendimento de conteúdo.
- **Storyboard** (`gerar_storyboard` / `storyboard_para_markdown`):
  tempos acumulados, narração, texto na tela (primeira frase cortada em
  ~60 caracteres, ou o `[tela: ...]`), sugestão visual e cor do slide.
- **Legendas** (`gerar_srt`): cada cena é dividida em falas de até 10
  palavras, com tempo proporcional dentro da cena.
- **Vídeo-rascunho** (`preparar_textos_slides` /
  `construir_comando_ffmpeg`): um slide `color` + `drawtext` (via
  `textfile=`, para não escapar acentos no filtro) por cena, `concat` e
  faixa de silêncio em AAC. Sem `--executar`, só o comando é gerado.

## Onde entra a "IA" (e onde ela ainda não está)

Hoje **não há modelo de IA, geração de imagem nem voz sintética**. O
ponto de extensão é o storyboard em JSON: cada cena já tem narração,
texto na tela, sugestão visual e tempos — uma etapa futura pode anexar
imagem e áudio reais por cena (gravados ou gerados) e trocar os slides
coloridos por esse material, sem mudar o formato do storyboard nem das
legendas.

## Limites conhecidos

- Vídeo gerado é rascunho silencioso de slides, não vídeo final.
- Durações são estimativas; sugestões visuais podem errar o contexto.
- Sem transições ou animações entre cenas.

## Princípios

- Menor fluxo completo primeiro; tudo local, sem rede e sem enviar dados.
- Falhar com mensagem clara (roteiro ausente/vazio, ffmpeg ausente).
- Testes em `tests/` sem rede; o teste que gera MP4 é pulado quando o
  ffmpeg não está instalado.
