"""Confere se o Stockfish configurado existe e responde. Pulado se o binário não estiver lá."""

import chess
import chess.engine
import pytest

from xadrez3d.config import carregar_config

CAMINHO = carregar_config().stockfish.caminho

pytestmark = [
    pytest.mark.stockfish,
    pytest.mark.skipif(not CAMINHO.exists(), reason=f"Stockfish não encontrado em {CAMINHO}"),
]


def test_stockfish_acha_mate_em_1():
    # Mate do pastor: a dama em h5 captura em f7.
    tabuleiro = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4")
    with chess.engine.SimpleEngine.popen_uci(str(CAMINHO)) as motor:
        resultado = motor.play(tabuleiro, chess.engine.Limit(depth=10))
    assert resultado.move == chess.Move.from_uci("h5f7")
