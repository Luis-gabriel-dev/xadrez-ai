"""Casas do tabuleiro <-> posições na cena 3D, e o que se move em cada lance.

A casa a1 fica em (0, 0, 0) e a h8 em (7, 0, 7): a coluna vai no eixo x e a fileira no
eixo z. Jogar de pretas só gira a câmera; as coordenadas nunca mudam.
"""

from __future__ import annotations

import chess

CENTRO = (3.5, 0.0, 3.5)
"""O meio do tabuleiro, para onde a câmera olha."""


def casa_para_pos(casa: chess.Square) -> tuple[float, float, float]:
    return (float(chess.square_file(casa)), 0.0, float(chess.square_rank(casa)))


def pos_para_casa(x: float, z: float) -> chess.Square | None:
    """A casa que contém o ponto (x, z), ou None fora do tabuleiro."""
    coluna, fileira = round(x), round(z)
    if 0 <= coluna <= 7 and 0 <= fileira <= 7:
        return chess.square(coluna, fileira)
    return None


def movimentos_do_lance(
    antes: chess.Board, lance: chess.Move
) -> tuple[list[tuple[chess.Square, chess.Square]], chess.Square | None]:
    """As peças que andam (de, para) e a casa da peça capturada, para animar o lance.

    O roque move o rei e a torre; no en passant, a peça capturada não está no destino."""
    andam = [(lance.from_square, lance.to_square)]
    if antes.is_castling(lance):
        fileira = chess.square_rank(lance.from_square)
        pequeno = chess.square_file(lance.to_square) > chess.square_file(lance.from_square)
        torre_de = chess.square(7 if pequeno else 0, fileira)
        torre_para = chess.square(5 if pequeno else 3, fileira)
        rei_para = chess.square(6 if pequeno else 2, fileira)
        andam = [(lance.from_square, rei_para), (torre_de, torre_para)]
        return andam, None
    if antes.is_en_passant(lance):
        capturada = chess.square(
            chess.square_file(lance.to_square), chess.square_rank(lance.from_square)
        )
        return andam, capturada
    return andam, lance.to_square if antes.piece_at(lance.to_square) else None
