"""Avaliação estática: material + tabelas de posição das peças (piece-square tables).

Convenção de sinal: a nota é sempre do ponto de vista de QUEM JOGA (negamax).
Positivo = bom para o lado que tem a vez. Unidade: centipeões.

Tabelas baseadas na "Simplified Evaluation Function" (Tomasz Michniewski).
Elas estão escritas como se vê o tabuleiro do lado das brancas: a primeira linha é a 8ª fileira.
"""

from __future__ import annotations

import chess

VALOR_PECA = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

# fmt: off
_PEAO = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]
_CAVALO = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
]
_BISPO = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
]
_TORRE = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
]
_DAMA = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
]
_REI_MEIO = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20,
]
_REI_FINAL = [
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-30,  0,  0,  0,  0,-30,-30,
    -50,-30,-30,-30,-30,-30,-30,-50,
]
# fmt: on

_TABELAS = {
    chess.PAWN: _PEAO,
    chess.KNIGHT: _CAVALO,
    chess.BISHOP: _BISPO,
    chess.ROOK: _TORRE,
    chess.QUEEN: _DAMA,
}

# Fase do jogo: 24 = todas as peças menores e maiores no tabuleiro, 0 = só reis e peões.
_PESO_FASE = {chess.KNIGHT: 1, chess.BISHOP: 1, chess.ROOK: 2, chess.QUEEN: 4}
FASE_MAXIMA = 24


def _indice(casa: chess.Square, cor: chess.Color) -> int:
    """Posição da casa na tabela. Para as brancas a tabela é espelhada (a1 fica na última linha)."""
    return casa ^ 56 if cor == chess.WHITE else casa


def fase(tabuleiro: chess.Board) -> int:
    """De 0 (final) a 24 (meio-jogo cheio)."""
    total = 0
    for tipo, peso in _PESO_FASE.items():
        total += peso * chess.popcount(tabuleiro.pieces_mask(tipo, chess.WHITE))
        total += peso * chess.popcount(tabuleiro.pieces_mask(tipo, chess.BLACK))
    return min(total, FASE_MAXIMA)


# Termo de "mop-up": num final com grande vantagem, empurrar o rei adversário para a borda
# e aproximar o próprio rei. Sem isso, o motor não sabe dar mate com dama ou torre contra rei
# sozinho e empata pela regra dos 50 lances.
_MOPUP_VANTAGEM_MINIMA = 400
_MOPUP_FASE_MAXIMA = 8


def _distancia_do_centro(casa: chess.Square) -> int:
    coluna, fileira = chess.square_file(casa), chess.square_rank(casa)
    return max(3 - coluna, coluna - 4) + max(3 - fileira, fileira - 4)  # 0 (centro) a 6 (canto)


def _mopup(tabuleiro: chess.Board, vencedor: chess.Color) -> int:
    rei_vencedor = tabuleiro.king(vencedor)
    rei_perdedor = tabuleiro.king(not vencedor)
    if rei_vencedor is None or rei_perdedor is None:
        return 0
    distancia_reis = chess.square_manhattan_distance(rei_vencedor, rei_perdedor)
    return 20 * _distancia_do_centro(rei_perdedor) + 8 * (14 - distancia_reis)


def avaliar_brancas(tabuleiro: chess.Board) -> int:
    """Nota do ponto de vista das brancas (positivo = brancas melhor)."""
    nota = 0
    material = 0
    for cor, sinal in ((chess.WHITE, 1), (chess.BLACK, -1)):
        for tipo, tabela in _TABELAS.items():
            valor = VALOR_PECA[tipo]
            for casa in chess.scan_forward(tabuleiro.pieces_mask(tipo, cor)):
                nota += sinal * (valor + tabela[_indice(casa, cor)])
                material += sinal * valor

    f = fase(tabuleiro)
    for cor, sinal in ((chess.WHITE, 1), (chess.BLACK, -1)):
        rei = tabuleiro.king(cor)
        if rei is None:
            continue
        i = _indice(rei, cor)
        nota += sinal * (_REI_MEIO[i] * f + _REI_FINAL[i] * (FASE_MAXIMA - f)) // FASE_MAXIMA

    if f <= _MOPUP_FASE_MAXIMA and abs(material) >= _MOPUP_VANTAGEM_MINIMA:
        vencedor = chess.WHITE if material > 0 else chess.BLACK
        nota += _mopup(tabuleiro, vencedor) * (1 if vencedor == chess.WHITE else -1)
    return nota


def avaliar(tabuleiro: chess.Board) -> int:
    """Nota do ponto de vista de quem tem a vez (convenção negamax)."""
    nota = avaliar_brancas(tabuleiro)
    return nota if tabuleiro.turn == chess.WHITE else -nota
