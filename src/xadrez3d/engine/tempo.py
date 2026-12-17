"""Quanto a IA pode pensar quando há relógio."""

from __future__ import annotations

from dataclasses import replace

from xadrez3d.engine.niveis import ParametrosForca

LANCES_ESPERADOS = 30
"""Divide o tempo restante como se ainda faltassem tantos lances."""
MINIMO_S = 0.05


def limite_pelo_relogio(restante_s: float, incremento_s: float = 0.0) -> float:
    """Tempo de busca para este lance: uma fatia do que sobra, mais quase todo o incremento,
    sem nunca passar da metade do que sobra."""
    fatia = restante_s / LANCES_ESPERADOS + 0.8 * incremento_s
    return max(MINIMO_S, min(fatia, restante_s / 2))


def com_relogio(
    params: ParametrosForca, restante_s: float, incremento_s: float = 0.0
) -> ParametrosForca:
    """Os parâmetros do nível, com a busca limitada pelo relógio (se o nível já tem um
    limite menor, ele vale)."""
    limite = limite_pelo_relogio(restante_s, incremento_s)
    if params.limite_tempo_s is not None:
        limite = min(limite, params.limite_tempo_s)
    return replace(params, limite_tempo_s=limite)
