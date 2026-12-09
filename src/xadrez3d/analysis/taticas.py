"""Acha as táticas básicas que um lance cria, só por regras do `python-chess`.

Táticas (sempre de quem jogou o lance contra o adversário):
- **garfo:** a peça que se moveu ataca duas ou mais peças de valor ao mesmo tempo;
- **cravada:** a peça que se moveu ataca, numa linha, uma peça que não pode sair dali
  sem deixar exposta outra mais valiosa (ou o rei) logo atrás;
- **espeto:** o contrário da cravada: a peça da frente é a mais valiosa e, quando sair,
  a de trás fica para ser capturada;
- **ataque descoberto:** a peça que se moveu estava na frente de uma torre, bispo ou dama
  da mesma cor, que agora ataca uma peça de valor (ou dá xeque).

"Peça de valor" é o rei, ou uma peça de cavalo para cima que esteja sem defesa ou valha
mais que a atacante. Peões ficam de fora, para o jogo não apontar táticas sem importância.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from xadrez3d.analysis.analisador import VALOR

DESLIZANTES = (chess.BISHOP, chess.ROOK, chess.QUEEN)
_DIAGONAIS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
_RETAS = ((1, 0), (-1, 0), (0, 1), (0, -1))


@dataclass(frozen=True)
class Tatica:
    tipo: str
    """"garfo", "cravada", "espeto" ou "ataque_descoberto"."""
    cor: chess.Color
    """Quem fez a tática (quem jogou o lance)."""
    atacante: chess.Square
    alvos: tuple[chess.Square, ...]
    """Garfo e ataque descoberto: as peças atacadas. Cravada e espeto: (frente, atrás)."""
    lance: chess.Move


def _de_valor(b: chess.Board, alvo: chess.Square, atacante: chess.Square) -> bool:
    tipo = b.piece_type_at(alvo)
    if tipo is None or tipo == chess.PAWN:
        return False
    if tipo == chess.KING:
        return True
    cor_alvo = b.color_at(alvo)
    sem_defesa = not b.is_attacked_by(cor_alvo, alvo)
    return sem_defesa or VALOR[tipo] > VALOR[b.piece_type_at(atacante)]


def _alvos(b: chess.Board, atacante: chess.Square, cor: chess.Color) -> list[chess.Square]:
    return sorted(
        casa
        for casa in b.attacks(atacante)
        if b.color_at(casa) == (not cor) and _de_valor(b, casa, atacante)
    )


def _pode_ser_tomada_de_graca(b: chess.Board, casa: chess.Square, cor: chess.Color) -> bool:
    """A peça de `cor` em `casa` pode ser capturada sem troca (atacada e sem defesa)."""
    return b.is_attacked_by(not cor, casa) and not b.is_attacked_by(cor, casa)


def _direcoes(tipo: chess.PieceType) -> tuple[tuple[int, int], ...]:
    if tipo == chess.BISHOP:
        return _DIAGONAIS
    if tipo == chess.ROOK:
        return _RETAS
    return _DIAGONAIS + _RETAS


def _duas_primeiras(
    b: chess.Board, origem: chess.Square, direcao: tuple[int, int]
) -> list[chess.Square]:
    """As duas primeiras casas ocupadas a partir de `origem` numa direção."""
    achadas: list[chess.Square] = []
    coluna, fileira = chess.square_file(origem), chess.square_rank(origem)
    while len(achadas) < 2:
        coluna, fileira = coluna + direcao[0], fileira + direcao[1]
        if not (0 <= coluna < 8 and 0 <= fileira < 8):
            break
        casa = chess.square(coluna, fileira)
        if b.piece_at(casa) is not None:
            achadas.append(casa)
    return achadas


def _linhas(b: chess.Board, atacante: chess.Square, cor: chess.Color, lance: chess.Move):
    """Cravadas e espetos da peça deslizante em `atacante`."""
    for direcao in _direcoes(b.piece_type_at(atacante)):
        casas = _duas_primeiras(b, atacante, direcao)
        if len(casas) < 2 or any(b.color_at(c) == cor for c in casas):
            continue
        frente, atras = casas
        if chess.Move(frente, atacante) in b.legal_moves:
            continue  # a peça da frente captura a atacante: não há cravada nem espeto
        valor_frente = VALOR[b.piece_type_at(frente)]
        valor_atras = VALOR[b.piece_type_at(atras)]
        tipo_frente = b.piece_type_at(frente)
        if tipo_frente != chess.KING and valor_frente >= 3 and valor_atras > valor_frente:
            yield Tatica("cravada", cor, atacante, (frente, atras), lance)
        elif valor_frente > valor_atras >= 3:
            yield Tatica("espeto", cor, atacante, (frente, atras), lance)


def taticas_do_lance(tabuleiro_antes: chess.Board, lance: chess.Move) -> list[Tatica]:
    """As táticas que `lance` cria para quem o jogou. Vazio se for mate (o mate já basta)."""
    cor = tabuleiro_antes.turn
    b = tabuleiro_antes.copy(stack=False)
    b.push(lance)
    if b.is_checkmate():
        return []
    taticas: list[Tatica] = []
    destino = lance.to_square
    tipo_movida = b.piece_type_at(destino)

    if not _pode_ser_tomada_de_graca(b, destino, cor):
        alvos = _alvos(b, destino, cor)
        if len(alvos) >= 2:
            taticas.append(Tatica("garfo", cor, destino, tuple(alvos), lance))
        if tipo_movida in DESLIZANTES:
            taticas.extend(_linhas(b, destino, cor, lance))

    for tipo in DESLIZANTES:
        for casa in b.pieces(tipo, cor):
            if casa == destino:
                continue
            antes = tabuleiro_antes.attacks(casa)
            novos = [
                alvo
                for alvo in _alvos(b, casa, cor)
                if alvo not in antes and lance.from_square in chess.SquareSet.between(casa, alvo)
            ]
            if novos:
                taticas.append(Tatica("ataque_descoberto", cor, casa, tuple(novos), lance))
    return taticas
