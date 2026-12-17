import io
import wave

import chess
import pytest

from xadrez3d.aplicacao import sons

M = chess.Move.from_uci


def tabuleiro(*sans: str, fen: str | None = None) -> chess.Board:
    b = chess.Board(fen) if fen else chess.Board()
    for san in sans:
        b.push_san(san)
    return b


def test_som_do_lance_normal_e_captura():
    assert sons.som_do_lance(chess.Board(), M("e2e4")) == sons.LANCE
    b = tabuleiro("e4", "d5")
    assert sons.som_do_lance(b, M("e4d5")) == sons.CAPTURA


def test_en_passant_e_captura():
    b = tabuleiro("e4", "a6", "e5", "d5")
    assert sons.som_do_lance(b, M("e5d6")) == sons.CAPTURA


def test_roque_e_xeque():
    b = tabuleiro(fen="r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert sons.som_do_lance(b, M("e1g1")) == sons.ROQUE
    assert sons.som_do_lance(b, M("a1a8")) == sons.XEQUE  # captura com xeque: ganha o xeque
    # roque que dá xeque (a torre chega em f1, na coluna do rei preto em f8)
    b = tabuleiro(fen="5k2/8/8/8/8/8/8/4K2R w K - 0 1")
    assert sons.som_do_lance(b, M("e1g1")) == sons.XEQUE


@pytest.mark.parametrize("nome", sons.NOMES)
def test_cada_som_e_curto_sem_estalo_e_sem_estourar(nome):
    amostras = sons.sintetizar(nome)
    duracao = len(amostras) / sons.TAXA
    assert 0.1 <= duracao <= 1.5
    assert amostras[0] == 0 and amostras[-1] == 0
    pico = max(abs(v) for v in amostras)
    assert pico == round(sons.PICO * 32767)


def test_sintese_sempre_igual():
    assert sons.sintetizar(sons.CAPTURA) == sons.sintetizar(sons.CAPTURA)
    assert sons.sintetizar(sons.LANCE) != sons.sintetizar(sons.CAPTURA)


def test_som_desconhecido():
    with pytest.raises(ValueError, match="som desconhecido"):
        sons.sintetizar("trombeta")


def test_wav_valido():
    amostras = sons.sintetizar(sons.AVISO)
    with wave.open(io.BytesIO(sons.wav(amostras)), "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        assert w.getframerate() == sons.TAXA and w.getnframes() == len(amostras)


def test_gerar_sons_e_so_os_que_faltam(tmp_path):
    arquivos = sons.gerar_sons(tmp_path)
    assert set(arquivos) == set(sons.NOMES)
    assert all(caminho.exists() for caminho in arquivos.values())
    arquivos[sons.LANCE].write_bytes(b"velho")
    arquivos[sons.FIM].unlink()
    sons.gerar_sons(tmp_path, so_os_que_faltam=True)
    assert arquivos[sons.LANCE].read_bytes() == b"velho"  # existia: ficou
    assert arquivos[sons.FIM].exists()
    sons.gerar_sons(tmp_path)
    assert arquivos[sons.LANCE].read_bytes() == sons.wav(sons.sintetizar(sons.LANCE))


def test_arquivos_do_projeto_batem_com_a_sintese():
    """Os `.wav` de assets/sons vão para o git (a Godot usa os mesmos). Se este teste falhar,
    a síntese mudou: rode `python -m xadrez3d.aplicacao.sons` para gravá-los de novo."""
    for nome in sons.NOMES:
        caminho = sons.PASTA_SONS / f"{nome}.wav"
        assert caminho.exists(), caminho
        assert caminho.read_bytes() == sons.wav(sons.sintetizar(nome)), caminho
