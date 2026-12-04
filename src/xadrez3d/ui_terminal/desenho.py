"""Desenha o tabuleiro em texto."""

from __future__ import annotations

import chess

_VAZIA = "·"


def simbolo(peca: chess.Piece | None, ascii: bool = False) -> str:
    if peca is None:
        return "." if ascii else _VAZIA
    return peca.symbol() if ascii else peca.unicode_symbol()


def desenhar_tabuleiro(
    tabuleiro: chess.Board,
    perspectiva: chess.Color = chess.WHITE,
    *,
    ascii: bool = False,
) -> str:
    """Tabuleiro com coordenadas, visto do lado de `perspectiva`.

    Unicode: ♔♕♖♗♘♙ são as brancas, ♚♛♜♝♞♟ as pretas.
    ASCII: maiúsculas são as brancas, minúsculas as pretas.
    """
    fileiras = range(7, -1, -1) if perspectiva == chess.WHITE else range(8)
    colunas = list(range(8)) if perspectiva == chess.WHITE else list(range(7, -1, -1))
    letras = "   " + " ".join(chess.FILE_NAMES[c] for c in colunas)

    linhas = [letras]
    for f in fileiras:
        casas = " ".join(simbolo(tabuleiro.piece_at(chess.square(c, f)), ascii) for c in colunas)
        linhas.append(f" {f + 1} {casas} {f + 1}")
    linhas.append(letras)
    return "\n".join(linhas)
