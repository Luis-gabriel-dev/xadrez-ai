"""Níveis de força: só parâmetros, o mesmo código de busca para todos."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParametrosForca:
    profundidade: int
    """Profundidade máxima da busca principal, em meios-lances."""

    ruido_cp: float = 0.0
    """Desvio-padrão (centipeões) do ruído somado à nota de cada lance na raiz."""

    chance_aleatorio: float = 0.0
    """Probabilidade (0 a 1) de jogar um lance legal qualquer em vez de buscar."""

    limite_tempo_s: float | None = None
    """Tempo máximo de busca. Com limite, a busca aprofunda até onde der (iterativa)."""

    profundidade_quiescencia: int = 6
    """Quantos meios-lances de capturas a quiescência continua depois da busca principal."""

    lances_livro: int = 0
    """Até quantos meios-lances da partida o motor pode jogar um lance do livro de
    aberturas (0 = não usa o livro)."""


NIVEIS: dict[int, ParametrosForca] = {
    1: ParametrosForca(
        profundidade=1,
        ruido_cp=150,
        chance_aleatorio=0.30,
        profundidade_quiescencia=2,
        lances_livro=4,
    ),
    2: ParametrosForca(
        profundidade=2,
        ruido_cp=60,
        chance_aleatorio=0.15,
        profundidade_quiescencia=4,
        lances_livro=6,
    ),
    3: ParametrosForca(profundidade=3, ruido_cp=20, chance_aleatorio=0.05, lances_livro=10),
    4: ParametrosForca(profundidade=4, lances_livro=14),
    5: ParametrosForca(
        profundidade=8, limite_tempo_s=5.0, profundidade_quiescencia=8, lances_livro=20
    ),
}

NOMES_NIVEIS = {1: "Iniciante", 2: "Casual", 3: "Clube", 4: "Forte", 5: "Máximo"}


def parametros_do_nivel(nivel: int) -> ParametrosForca:
    if nivel not in NIVEIS:
        raise ValueError(f"nível deve ser de 1 a 5, não {nivel}")
    return NIVEIS[nivel]
