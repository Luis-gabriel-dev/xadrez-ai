"""Testes da Fase 0: o ambiente instala e as peças básicas funcionam."""

import chess

import xadrez3d


def test_python_chess_funciona():
    tabuleiro = chess.Board()
    assert tabuleiro.legal_moves.count() == 20


def test_pacote_importa():
    assert xadrez3d.__version__
