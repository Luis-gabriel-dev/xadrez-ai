"""Diz se um lance do jogador é perigoso, antes de ele confirmar (modo iniciante).

Dois jeitos de olhar, que se completam:
- **Regras** do `python-chess`, instantâneas e sem motor: o adversário ganha mate em 1,
  ou uma peça (cavalo ou mais) fica atacada sem defesa ou atacada por uma peça de menor
  valor, descontando o que o próprio lance capturou.
- **Avaliador** (Stockfish ou o motor): se o lance perde pelo menos `limiar_cp`, é perigo,
  classificado com `tipo_do_erro`. Ele também desfaz os falsos alarmes das regras: um
  sacrifício que funciona não perde nada na avaliação, então não gera aviso.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from xadrez3d.analysis.analisador import VALOR, calcular_perda, tipo_do_erro
from xadrez3d.analysis.avaliador import Avaliador

PECAS_DE_VALOR = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)


@dataclass(frozen=True)
class Perigo:
    tipo: str
    """"mate_permitido", "peca_pendurada", "troca_ruim", "garfo_sofrido" ou "posicional"."""
    resposta: chess.Move | None
    """O lance do adversário que pune (None se não se sabe)."""
    casa: chess.Square | None = None
    """Onde está a peça em risco, quando o perigo é perder uma peça."""
    peca: chess.PieceType | None = None
    perda_cp: int | None = None
    """Quanto o lance perde, quando um avaliador mediu."""


def _mate_em_1(b: chess.Board) -> chess.Move | None:
    for m in b.legal_moves:
        b.push(m)
        mate = b.is_checkmate()
        b.pop()
        if mate:
            return m
    return None


def _valor_capturado(tabuleiro: chess.Board, lance: chess.Move) -> int:
    if tabuleiro.is_en_passant(lance):
        return VALOR[chess.PAWN]
    capturada = tabuleiro.piece_type_at(lance.to_square)
    return VALOR[capturada] if capturada else 0


def _peca_em_risco(depois: chess.Board, cor: chess.Color, ganho: int) -> Perigo | None:
    """A peça de `cor` que mais arrisca em `depois` (vez do adversário), se o risco for maior
    que o `ganho` do lance que levou até aqui."""
    melhor: tuple[int, Perigo] | None = None
    for tipo in PECAS_DE_VALOR:
        for casa in depois.pieces(tipo, cor):
            capturas = [m for m in depois.legal_moves if m.to_square == casa]
            if not capturas:
                continue
            captura = min(capturas, key=lambda m: VALOR[depois.piece_type_at(m.from_square)])
            atacante = VALOR[depois.piece_type_at(captura.from_square)]
            defendida = depois.is_attacked_by(cor, casa)
            risco = VALOR[tipo] - atacante if defendida else VALOR[tipo]
            if risco <= ganho or risco <= 0:
                continue
            nome = "troca_ruim" if defendida else "peca_pendurada"
            if melhor is None or risco > melhor[0]:
                melhor = (risco, Perigo(nome, captura, casa, tipo))
    return melhor[1] if melhor else None


def perigo_por_regras(tabuleiro: chess.Board, lance: chess.Move) -> Perigo | None:
    """Perigo achado só pelas regras: mate em 1 do adversário ou peça entregue."""
    cor = tabuleiro.turn
    depois = tabuleiro.copy(stack=False)
    depois.push(lance)
    if depois.is_game_over():
        return None  # o lance já decide a partida (mate, afogamento...)
    mate = _mate_em_1(depois)
    if mate is not None:
        return Perigo("mate_permitido", mate)
    return _peca_em_risco(depois, cor, _valor_capturado(tabuleiro, lance))


def perigo_do_lance(
    tabuleiro: chess.Board,
    lance: chess.Move,
    avaliador: Avaliador | None = None,
    limiar_cp: int = 200,
) -> Perigo | None:
    """O perigo do `lance` para quem tem a vez em `tabuleiro`, ou None se ele é seguro.

    Sem avaliador, valem só as regras. Com avaliador, vale a avaliação: perigo é perder
    pelo menos `limiar_cp`; as regras só ajudam a dizer qual peça está em risco."""
    regra = perigo_por_regras(tabuleiro, lance)
    if avaliador is None:
        return regra

    cor = tabuleiro.turn
    depois = tabuleiro.copy()
    depois.push(lance)
    antes_av, depois_av = avaliador.avaliar(tabuleiro), avaliador.avaliar(depois)
    perda = calcular_perda(lance, antes_av, depois_av, cor)
    if perda < limiar_cp:
        return None

    tipo = tipo_do_erro(tabuleiro, lance, antes_av, depois_av)
    resposta = depois_av.melhor_lance
    if tipo == "mate_nao_visto":
        # Deixar passar um mate seu não é perigo; avisar seria dar a dica sem pedirem.
        return regra
    if tipo == "mate_permitido":
        return Perigo(tipo, resposta, perda_cp=perda)
    if regra is not None and regra.tipo != "mate_permitido":
        # As regras sabem dizer qual peça fica em risco; o avaliador confirma o tamanho.
        return Perigo(regra.tipo, regra.resposta, regra.casa, regra.peca, perda)
    casa = peca = None
    if resposta is not None and depois.is_capture(resposta):
        casa = resposta.to_square
        peca = depois.piece_type_at(casa)
    return Perigo(tipo, resposta, casa, peca, perda)
