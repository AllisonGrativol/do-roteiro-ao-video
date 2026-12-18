#!/usr/bin/env python3
"""Do Roteiro ao Vídeo — MVP honesto em Python (só biblioteca padrão).

Recebe um roteiro em texto puro e gera, de verdade:
  1. Um storyboard estruturado (JSON + Markdown): cenas, duração estimada
     pela quantidade de palavras, narração, texto na tela e sugestão
     visual escolhida por regras de palavras-chave.
  2. Um arquivo de legendas ``.srt`` com tempos calculados cena a cena.
  3. O comando ffmpeg que monta um vídeo simples de slides (cor + texto
     por cena) e, com ``--executar``, o MP4 de verdade.

Limites honestos: não há modelo de IA, geração de imagem nem voz sintética
aqui dentro. A "sugestão visual" é uma regra de palavras-chave, a duração
é uma estimativa por ritmo de leitura e o vídeo gerado é um rascunho de
slides silenciosos para revisar ritmo e texto — não um vídeo final. O
storyboard foi desenhado para que, depois, cada cena possa ganhar imagem
e narração de verdade sem mudar o formato dos arquivos.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

# Paleta de fundo dos slides (ciclo por cena), em hexadecimal sem '#'.
PALETA = ["1f3a5f", "14532d", "7c2d12", "4a1d6b", "0f4c5c", "713f12"]

# Regras de sugestão visual: (palavras-chave, sugestão). A primeira regra
# que casar com a narração vence — é heurística simples, assumida.
REGRAS_VISUAIS: list[tuple[tuple[str, ...], str]] = [
    (("código", "codigo", "python", "programa", "computador", "terminal",
      "software", "app", "site"),
     "Gravação de tela mostrando o código/terminal em ação"),
    (("praia", "mar", "rio", "natureza", "montanha", "árvore", "arvore"),
     "Foto ou vídeo de natureza/paisagem relacionado ao tema"),
    (("dinheiro", "preço", "preco", "custo", "barato", "caro", "economia"),
     "Gráfico simples ou foto do produto com o preço em destaque"),
    (("escola", "aula", "professor", "estudo", "prova", "curso"),
     "Foto da escola/sala de aula ou do material de estudo"),
    (("jogo", "game", "jogar", "partida"),
     "Captura de gameplay do jogo citado"),
    (("comida", "receita", "cozinha", "bolo", "lanche"),
     "Foto do prato pronto ou da preparação passo a passo"),
    (("bike", "bicicleta", "pedal"),
     "Foto/vídeo da bicicleta em movimento"),
    (("celular", "iphone", "android", "telefone"),
     "Foto do celular na mão mostrando a tela citada"),
]
SUGESTAO_PADRAO = "Slide com fundo colorido e o texto principal da cena"

_CABECALHO_CENA = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:cena\s*\d*\s*[:\-.]?\s*)(.*)$", re.IGNORECASE
)
_MARCADOR = re.compile(r"^\s*\[(visual|tela|narra[cç][aã]o)\s*:\s*(.*?)\]\s*$",
                       re.IGNORECASE)


def analisar_roteiro(texto: str) -> list[dict]:
    """Divide o roteiro em cenas.

    Formato aceito (simples de propósito):
    - Cenas separadas por linha em branco, OU por cabeçalhos como
      ``Cena 1: Título`` / ``## Cena 2``.
    - Dentro da cena, linhas opcionais ``[visual: ...]`` e
      ``[tela: ...]`` definem a sugestão visual e o texto na tela.
    - O restante do texto é a narração da cena.
    """
    blocos: list[dict] = []
    atual: dict = {"titulo": None, "linhas": []}

    def fechar() -> None:
        if atual["titulo"] or any(l.strip() for l in atual["linhas"]):
            blocos.append({"titulo": atual["titulo"],
                           "linhas": list(atual["linhas"])})

    for linha in texto.splitlines():
        cabecalho = _CABECALHO_CENA.match(linha)
        # Só trata como cabeçalho se a linha começa com "cena" (com ou sem #).
        if cabecalho and re.match(r"\s*(#{1,6}\s*)?cena\b", linha, re.IGNORECASE):
            fechar()
            atual = {"titulo": cabecalho.group(1).strip() or None, "linhas": []}
        elif not linha.strip():
            # Linha em branco separa cenas apenas quando não há cabeçalhos
            # em uso na cena atual com título já definido e sem conteúdo.
            if any(l.strip() for l in atual["linhas"]):
                fechar()
                atual = {"titulo": None, "linhas": []}
        else:
            atual["linhas"].append(linha.strip())
    fechar()

    cenas = []
    for bloco in blocos:
        visual = tela = None
        narracao_linhas = []
        for linha in bloco["linhas"]:
            marcador = _MARCADOR.match(linha)
            if marcador:
                tipo, valor = marcador.group(1).lower(), marcador.group(2).strip()
                if tipo == "visual":
                    visual = valor
                elif tipo == "tela":
                    tela = valor
                else:
                    narracao_linhas.append(valor)
            else:
                narracao_linhas.append(linha)
        narracao = " ".join(narracao_linhas).strip()
        if not narracao and not bloco["titulo"]:
            continue
        cenas.append({
            "titulo": bloco["titulo"],
            "narracao": narracao,
            "visual_manual": visual,
            "tela_manual": tela,
        })
    return cenas


def estimar_duracao(narracao: str, palavras_por_minuto: int = 150,
                    minimo: float = 2.5, pausa: float = 0.5) -> float:
    """Duração estimada da cena pelo ritmo de leitura da narração.

    Heurística: 150 palavras/minuto é um ritmo confortável de narração em
    português. Soma uma pausa curta entre cenas e impõe um mínimo para a
    cena não piscar na tela.
    """
    palavras = len(narracao.split())
    segundos = palavras / (palavras_por_minuto / 60) + pausa
    return round(max(minimo, segundos), 2)


def sugerir_visual(narracao: str) -> str:
    """Sugestão visual por palavras-chave (primeira regra que casar)."""
    texto = narracao.lower()
    for palavras_chave, sugestao in REGRAS_VISUAIS:
        if any(p in texto for p in palavras_chave):
            return sugestao
    return SUGESTAO_PADRAO


def texto_na_tela(narracao: str, limite: int = 60) -> str:
    """Texto curto para o slide: primeira frase, cortada no limite."""
    primeira = re.split(r"(?<=[.!?])\s+", narracao.strip())[0] if narracao else ""
    if len(primeira) <= limite:
        return primeira
    cortado = primeira[:limite].rsplit(" ", 1)[0]
    return cortado + "…"


def gerar_storyboard(cenas_brutas: list[dict],
                     palavras_por_minuto: int = 150) -> dict:
    """Monta o storyboard estruturado com tempos acumulados."""
    cenas = []
    cursor = 0.0
    for i, bruta in enumerate(cenas_brutas, start=1):
        duracao = estimar_duracao(bruta["narracao"], palavras_por_minuto)
        cenas.append({
            "numero": i,
            "titulo": bruta["titulo"] or f"Cena {i}",
            "inicio_segundos": round(cursor, 2),
            "fim_segundos": round(cursor + duracao, 2),
            "duracao_segundos": duracao,
            "narracao": bruta["narracao"],
            "palavras": len(bruta["narracao"].split()),
            "texto_na_tela": bruta["tela_manual"] or texto_na_tela(bruta["narracao"]),
            "sugestao_visual": bruta["visual_manual"] or sugerir_visual(bruta["narracao"]),
            "cor_fundo": "#" + PALETA[(i - 1) % len(PALETA)],
        })
        cursor += duracao
    return {
        "ferramenta": "do-roteiro-ao-video",
        "versao_storyboard": 1,
        "palavras_por_minuto": palavras_por_minuto,
        "quantidade_cenas": len(cenas),
        "duracao_total_segundos": round(cursor, 2),
        "cenas": cenas,
        "observacao": (
            "Durações estimadas por ritmo de leitura e sugestões visuais "
            "por regras de palavras-chave; sem modelo de IA, imagem "
            "gerada ou voz sintética neste MVP."
        ),
    }


def storyboard_para_markdown(storyboard: dict) -> str:
    linhas = [
        "# Storyboard",
        "",
        f"- Cenas: {storyboard['quantidade_cenas']}",
        f"- Duração total estimada: {storyboard['duracao_total_segundos']}s "
        f"(ritmo de {storyboard['palavras_por_minuto']} palavras/minuto)",
        "",
        "| # | Tempo (s) | Duração | Texto na tela | Sugestão visual |",
        "|---|-----------|---------|---------------|-----------------|",
    ]
    for cena in storyboard["cenas"]:
        linhas.append(
            f"| {cena['numero']} | {cena['inicio_segundos']}–{cena['fim_segundos']} "
            f"| {cena['duracao_segundos']}s | {cena['texto_na_tela']} "
            f"| {cena['sugestao_visual']} |"
        )
    linhas += ["", "## Narração por cena", ""]
    for cena in storyboard["cenas"]:
        linhas += [f"### {cena['numero']}. {cena['titulo']}", "",
                   cena["narracao"] or "(sem narração)", ""]
    linhas += [f"> {storyboard['observacao']}", ""]
    return "\n".join(linhas)


def formatar_tempo_srt(segundos: float) -> str:
    segundos = max(0.0, segundos)
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int(round((segundos - int(segundos)) * 1000))
    if milis == 1000:
        return formatar_tempo_srt(int(segundos) + 1)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"


def gerar_srt(storyboard: dict, palavras_por_fala: int = 10) -> str:
    """Legendas .srt: cada cena é dividida em falas proporcionais ao tempo."""
    linhas: list[str] = []
    numero = 1
    for cena in storyboard["cenas"]:
        palavras = cena["narracao"].split()
        if not palavras:
            continue
        falas = [" ".join(palavras[i:i + palavras_por_fala])
                 for i in range(0, len(palavras), palavras_por_fala)]
        inicio_cena, duracao = cena["inicio_segundos"], cena["duracao_segundos"]
        cursor = inicio_cena
        for j, fala in enumerate(falas):
            fatia = duracao * (len(fala.split()) / len(palavras))
            fim = inicio_cena + duracao if j == len(falas) - 1 else cursor + fatia
            linhas += [str(numero),
                       f"{formatar_tempo_srt(cursor)} --> {formatar_tempo_srt(fim)}",
                       fala, ""]
            cursor = fim
            numero += 1
    return "\n".join(linhas)


# --------------------------------------------------------------------------
# Vídeo de slides com ffmpeg
# --------------------------------------------------------------------------

_FONTES_COMUNS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]


def encontrar_fonte() -> str | None:
    for caminho in _FONTES_COMUNS:
        if Path(caminho).is_file():
            return caminho
    return None


def _escapar_filtro(caminho: str) -> str:
    return caminho.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def preparar_textos_slides(storyboard: dict, pasta: Path,
                           largura: int) -> list[Path]:
    """Escreve um .txt por cena (título + texto na tela) para o drawtext.

    Usar ``textfile=`` evita os problemas de escapar acentos e pontuação
    dentro do filtro do ffmpeg.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    caracteres = max(18, largura // 34)
    arquivos = []
    for cena in storyboard["cenas"]:
        conteudo = "\n".join([
            cena["titulo"],
            "",
            *textwrap.wrap(cena["texto_na_tela"], width=caracteres),
        ]) + "\n"
        arquivo = pasta / f"cena-{cena['numero']:02d}.txt"
        arquivo.write_text(conteudo, encoding="utf-8")
        arquivos.append(arquivo)
    return arquivos


def construir_comando_ffmpeg(storyboard: dict, arquivos_texto: list[Path],
                             saida: str, largura: int = 1280,
                             altura: int = 720, fonte: str | None = None) -> list[str]:
    """Comando ffmpeg: um slide colorido com texto por cena + silêncio."""
    comando = ["ffmpeg", "-y"]
    for cena in storyboard["cenas"]:
        cor = cena["cor_fundo"].lstrip("#")
        comando += ["-f", "lavfi", "-i",
                    f"color=c=0x{cor}:s={largura}x{altura}:r=30:"
                    f"d={cena['duracao_segundos']}"]
    # Faixa de silêncio para o MP4 ter áudio (facilita abrir em qualquer player).
    comando += ["-f", "lavfi", "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100"]

    tamanho_fonte = max(24, largura // 28)
    filtros, rotulos = [], []
    for i, arquivo in enumerate(arquivos_texto):
        opcoes = f"textfile='{_escapar_filtro(str(arquivo))}'"
        if fonte:
            opcoes += f":fontfile='{_escapar_filtro(fonte)}'"
        opcoes += (f":fontsize={tamanho_fonte}:fontcolor=white"
                   f":x=(w-text_w)/2:y=(h-text_h)/2:line_spacing=10")
        filtros.append(f"[{i}:v]drawtext={opcoes},format=yuv420p[v{i}]")
        rotulos.append(f"[v{i}]")
    n = len(arquivos_texto)
    filtros.append(f"{''.join(rotulos)}concat=n={n}:v=1:a=0[vout]")

    indice_audio = n
    comando += [
        "-filter_complex", ";".join(filtros),
        "-map", "[vout]", "-map", f"{indice_audio}:a",
        "-t", str(storyboard["duracao_total_segundos"]),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", saida,
    ]
    return comando


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

ROTEIRO_EXEMPLO = """Cena 1: Abertura
[tela: Meu primeiro vídeo]
Hoje eu vou mostrar como transformei um roteiro em vídeo usando só Python e ffmpeg no meu computador.

Cena 2: O código
[visual: Gravação da tela do terminal]
O programa lê o roteiro, divide em cenas e calcula quanto tempo cada narração leva para ser lida.

Cena 3: Fechamento
No final ele gera as legendas e monta um rascunho do vídeo para eu revisar o ritmo antes de gravar de verdade.
"""


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="do-roteiro-ao-video",
        description=(
            "Transforma um roteiro em texto em storyboard (JSON/Markdown), "
            "legendas .srt com tempos calculados e um vídeo-rascunho de "
            "slides via ffmpeg. Sem IA de verdade neste MVP: regras e "
            "estimativas documentadas."
        ),
    )
    parser.add_argument("roteiro", nargs="?",
                        help="arquivo .txt com o roteiro (cenas separadas "
                             "por linha em branco ou 'Cena N:')")
    parser.add_argument("--exemplo", action="store_true",
                        help="usa um roteiro de exemplo embutido, sem "
                             "precisar de arquivo")
    parser.add_argument("--palavras-por-minuto", type=int, default=150,
                        help="ritmo de narração para estimar durações "
                             "(padrão: 150)")
    parser.add_argument("--largura", type=int, default=1280,
                        help="largura do vídeo-rascunho (padrão: 1280)")
    parser.add_argument("--altura", type=int, default=720,
                        help="altura do vídeo-rascunho (padrão: 720)")
    parser.add_argument("--saida-dir", default="output",
                        help="pasta dos arquivos gerados (padrão: output)")
    parser.add_argument("--video-saida",
                        help="nome/caminho do MP4 (padrão: "
                             "<saida-dir>/video-rascunho.mp4)")
    parser.add_argument("--executar", action="store_true",
                        help="roda o ffmpeg de verdade e gera o MP4")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    if args.palavras_por_minuto <= 0:
        print("Erro: --palavras-por-minuto precisa ser maior que zero.",
              file=sys.stderr)
        return 2
    if args.exemplo:
        texto = ROTEIRO_EXEMPLO
    elif args.roteiro:
        caminho = Path(args.roteiro)
        if not caminho.is_file():
            print(f"Erro: roteiro não encontrado: {caminho}", file=sys.stderr)
            return 2
        texto = caminho.read_text(encoding="utf-8", errors="replace")
    else:
        print("Erro: informe um arquivo de roteiro ou use --exemplo.",
              file=sys.stderr)
        return 2

    cenas_brutas = analisar_roteiro(texto)
    if not cenas_brutas:
        print("Erro: nenhuma cena encontrada no roteiro.", file=sys.stderr)
        return 2

    storyboard = gerar_storyboard(cenas_brutas, args.palavras_por_minuto)
    saida_dir = Path(args.saida_dir)
    saida_dir.mkdir(parents=True, exist_ok=True)

    caminho_json = saida_dir / "storyboard.json"
    caminho_md = saida_dir / "storyboard.md"
    caminho_srt = saida_dir / "legendas.srt"
    caminho_json.write_text(json.dumps(storyboard, ensure_ascii=False, indent=2),
                            encoding="utf-8")
    caminho_md.write_text(storyboard_para_markdown(storyboard), encoding="utf-8")
    caminho_srt.write_text(gerar_srt(storyboard), encoding="utf-8")

    arquivos_texto = preparar_textos_slides(
        storyboard, saida_dir / "slides", args.largura
    )
    video_saida = args.video_saida or str(saida_dir / "video-rascunho.mp4")
    comando = construir_comando_ffmpeg(
        storyboard, arquivos_texto, video_saida,
        largura=args.largura, altura=args.altura, fonte=encontrar_fonte(),
    )
    caminho_comando = saida_dir / "comando-ffmpeg.txt"
    caminho_comando.write_text(shlex.join(comando) + "\n", encoding="utf-8")

    print(f"Cenas: {storyboard['quantidade_cenas']} | "
          f"duração total estimada: {storyboard['duracao_total_segundos']}s")
    for cena in storyboard["cenas"]:
        print(f"  {cena['numero']}. {cena['titulo']} — "
              f"{cena['inicio_segundos']}s a {cena['fim_segundos']}s — "
              f"\"{cena['texto_na_tela']}\"")
    print(f"Storyboard: {caminho_json} e {caminho_md}")
    print(f"Legendas: {caminho_srt}")
    print(f"Comando ffmpeg: {caminho_comando}")

    if args.executar:
        if not shutil.which("ffmpeg"):
            print("Erro: ffmpeg não encontrado no PATH; não dá para gerar "
                  "o MP4. O storyboard e as legendas já foram gerados.",
                  file=sys.stderr)
            return 1
        print("Executando ffmpeg...")
        resultado = subprocess.run(comando, capture_output=True, text=True)
        if resultado.returncode != 0:
            print("Erro: o ffmpeg falhou. Últimas linhas da saída:",
                  file=sys.stderr)
            print("\n".join(resultado.stderr.splitlines()[-15:]), file=sys.stderr)
            return 1
        print(f"Vídeo-rascunho gerado: {video_saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
