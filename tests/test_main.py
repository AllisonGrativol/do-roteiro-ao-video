"""Testes do do-roteiro-ao-video (unittest, sem rede, sem exigir ffmpeg)."""
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("main", RAIZ / "src" / "main.py")
main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main)

ROTEIRO = """Cena 1: Abertura
[tela: Olá, pessoal!]
Hoje eu vou mostrar meu código em Python rodando no terminal do computador.

Cena 2: Passeio
Depois a gente vai pedalar de bicicleta até a praia para relaxar um pouco.
"""


class TestAnaliseRoteiro(unittest.TestCase):
    def test_cenas_com_cabecalho_e_marcadores(self):
        cenas = main.analisar_roteiro(ROTEIRO)
        self.assertEqual(len(cenas), 2)
        self.assertEqual(cenas[0]["titulo"], "Abertura")
        self.assertEqual(cenas[0]["tela_manual"], "Olá, pessoal!")
        self.assertIn("Python", cenas[0]["narracao"])

    def test_cenas_separadas_por_linha_em_branco(self):
        cenas = main.analisar_roteiro("Primeira parte do vídeo.\n\nSegunda parte aqui.")
        self.assertEqual(len(cenas), 2)
        self.assertIsNone(cenas[0]["titulo"])

    def test_roteiro_vazio(self):
        self.assertEqual(main.analisar_roteiro("   \n\n  "), [])


class TestHeuristicas(unittest.TestCase):
    def test_estimar_duracao(self):
        # 150 palavras a 150 ppm = 60s + 0,5s de pausa.
        narracao = " ".join(["palavra"] * 150)
        self.assertAlmostEqual(main.estimar_duracao(narracao), 60.5)
        # Cena curtinha respeita o mínimo.
        self.assertEqual(main.estimar_duracao("Oi!"), 2.5)

    def test_sugerir_visual_por_palavra_chave(self):
        self.assertIn("código", main.sugerir_visual("Meu código em Python"))
        self.assertIn("bicicleta", main.sugerir_visual("Passeio de bicicleta"))
        self.assertEqual(main.sugerir_visual("Assunto qualquer sem regra"),
                         main.SUGESTAO_PADRAO)

    def test_texto_na_tela_corta_frase_longa(self):
        texto = main.texto_na_tela("Uma frase bem longa " * 10 + "fim.")
        self.assertLessEqual(len(texto), 61)
        self.assertTrue(texto.endswith("…"))


class TestStoryboardELegendas(unittest.TestCase):
    def setUp(self):
        self.storyboard = main.gerar_storyboard(main.analisar_roteiro(ROTEIRO))

    def test_storyboard_tempos_acumulados(self):
        cenas = self.storyboard["cenas"]
        self.assertEqual(cenas[0]["inicio_segundos"], 0.0)
        self.assertAlmostEqual(cenas[1]["inicio_segundos"],
                               cenas[0]["fim_segundos"])
        self.assertAlmostEqual(self.storyboard["duracao_total_segundos"],
                               cenas[-1]["fim_segundos"])
        json.dumps(self.storyboard)  # serializável

    def test_storyboard_markdown(self):
        md = main.storyboard_para_markdown(self.storyboard)
        self.assertIn("Storyboard", md)
        self.assertIn("Abertura", md)

    def test_srt_tempos_calculados(self):
        srt = main.gerar_srt(self.storyboard)
        self.assertIn("00:00:00,000 -->", srt)
        self.assertIn("Hoje eu vou mostrar", srt)
        # Última fala termina no fim da última cena.
        fim = main.formatar_tempo_srt(self.storyboard["duracao_total_segundos"])
        self.assertIn(f"--> {fim}", srt)

    def test_formatar_tempo_srt(self):
        self.assertEqual(main.formatar_tempo_srt(61.25), "00:01:01,250")


class TestComandoE_CLI(unittest.TestCase):
    def test_comando_ffmpeg_slides(self):
        storyboard = main.gerar_storyboard(main.analisar_roteiro(ROTEIRO))
        with tempfile.TemporaryDirectory() as tmp:
            arquivos = main.preparar_textos_slides(storyboard, Path(tmp), 1280)
            self.assertEqual(len(arquivos), 2)
            comando = main.construir_comando_ffmpeg(
                storyboard, arquivos, "saida.mp4")
            texto = " ".join(comando)
            self.assertIn("color=c=0x", texto)
            self.assertIn("drawtext=", texto)
            self.assertIn("concat=n=2:v=1:a=0", texto)
            self.assertEqual(comando[-1], "saida.mp4")

    def test_cli_exemplo_gera_arquivos(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main.main(["--exemplo", "--saida-dir", tmp]), 0)
            for nome in ("storyboard.json", "storyboard.md", "legendas.srt",
                         "comando-ffmpeg.txt"):
                self.assertTrue((Path(tmp) / nome).is_file(), nome)
            dados = json.loads((Path(tmp) / "storyboard.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(dados["quantidade_cenas"], 3)

    def test_cli_erro_sem_roteiro(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main.main(["--saida-dir", tmp]), 2)
            self.assertEqual(
                main.main(["nao-existe.txt", "--saida-dir", tmp]), 2)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg não instalado")
    def test_executar_gera_mp4_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo = main.main(["--exemplo", "--saida-dir", tmp,
                                "--largura", "640", "--altura", "360",
                                "--executar"])
            self.assertEqual(codigo, 0)
            video = Path(tmp) / "video-rascunho.mp4"
            self.assertTrue(video.is_file())
            self.assertGreater(video.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
