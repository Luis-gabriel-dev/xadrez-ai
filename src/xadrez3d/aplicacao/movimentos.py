"""O que se move em cada lance, para as telas 3D animarem (Ursina e Godot).

Usa as regras do python-chess (roque, en passant); as telas só recebem as casas.
"""

from __future__ import annotations

import chess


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
