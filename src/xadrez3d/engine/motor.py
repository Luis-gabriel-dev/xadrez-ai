"""Ponto de entrada do motor: `escolher_lance`.

É a única função que decide os lances da IA. A força vem só dos parâmetros
(`ParametrosForca`). O ruído e a aleatoriedade usam um `random.Random` injetável,
para os testes serem reproduzíveis.
"""

from __future__ import annotations

import logging
import random

import chess

from xadrez3d.engine.busca import buscar
from xadrez3d.engine.niveis import ParametrosForca, parametros_do_nivel

log = logging.getLogger(__name__)


def _mate_em_1(b: chess.Board, lances: list[chess.Move]) -> chess.Move | None:
    for m in lances:
        b.push(m)
        mate = b.is_checkmate()
        b.pop()
        if mate:
            return m
    return None


def escolher_lance(
    tabuleiro: chess.Board,
    nivel: int | ParametrosForca,
    rng: random.Random | None = None,
) -> chess.Move:
    """Escolhe o lance da IA para quem tem a vez em `tabuleiro`. Não altera o tabuleiro.

    `nivel` é um número de 1 a 5 ou um `ParametrosForca` personalizado.
    """
    params = nivel if isinstance(nivel, ParametrosForca) else parametros_do_nivel(nivel)
    rng = rng or random.Random()
    b = tabuleiro.copy()

    lances = list(b.legal_moves)
    if not lances:
        raise ValueError("não há lances legais nesta posição")
    if len(lances) == 1:
        return lances[0]

    # Em qualquer nível, a IA nunca deixa passar um mate em 1.
    mate = _mate_em_1(b, lances)
    if mate is not None:
        log.debug("mate em 1: %s", mate.uci())
        return mate

    if params.chance_aleatorio > 0 and rng.random() < params.chance_aleatorio:
        lance = rng.choice(lances)
        log.debug("lance aleatório: %s", lance.uci())
        return lance

    resultado = buscar(
        b,
        params.profundidade,
        profundidade_quiescencia=params.profundidade_quiescencia,
        limite_tempo_s=params.limite_tempo_s,
        # Com ruído, os lances a até 3 desvios do melhor precisam de nota exata.
        margem_cp=int(3 * params.ruido_cp),
    )
    log.debug(
        "busca: melhor=%s nota=%d prof=%d nós=%d tempo=%.2fs",
        resultado.melhor.uci(),
        resultado.nota,
        resultado.profundidade,
        resultado.nos,
        resultado.tempo_s,
    )

    if params.ruido_cp <= 0:
        return resultado.melhor

    com_ruido = {m: n + rng.gauss(0, params.ruido_cp) for m, n in resultado.notas.items()}
    lance = max(com_ruido, key=com_ruido.__getitem__)
    log.debug("com ruído: %s (sem ruído seria %s)", lance.uci(), resultado.melhor.uci())
    return lance
