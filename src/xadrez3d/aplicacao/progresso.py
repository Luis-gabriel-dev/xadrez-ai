"""Progresso da IA: os dados (erros graves por partida, mudanças de nível, lições) e um
relatório em texto com gráfico de barras.

Os dados ficam numa estrutura própria (`Progresso`) para a interface da Godot desenhar o
gráfico de verdade depois; o terminal usa `linhas_progresso`.
"""

from __future__ import annotations

from dataclasses import dataclass

from xadrez3d.aplicacao.sessao import NOMES_TIPOS
from xadrez3d.engine import aprendizado
from xadrez3d.engine.niveis import NOMES_NIVEIS
from xadrez3d.memory.banco import Licao, Memoria

LARGURA_GRAFICO = 30
MINIMO_PARA_TENDENCIA = 4


@dataclass(frozen=True)
class PontoProgresso:
    """Uma partida analisada."""

    partida_id: int
    data: str
    modo: str
    nivel: int
    resultado: str
    lances_ia: int
    erros_graves: int
    erros_graves_repetidos: int

    @property
    def por_100(self) -> float:
        """Erros graves da IA por 100 lances dela."""
        return 100 * self.erros_graves / self.lances_ia if self.lances_ia else 0.0


@dataclass(frozen=True)
class MudancaNivel:
    data: str
    nivel: int
    motivo: str
    partida_id: int | None


@dataclass(frozen=True)
class Progresso:
    pontos: list[PontoProgresso]
    mudancas: list[MudancaNivel]
    licoes: list[Licao]
    nivel_atual: int
    erros_guardados: int

    def tendencia(self) -> tuple[float, float] | None:
        """Erros graves por 100 lances na primeira e na segunda metade das partidas.
        None se há menos de `MINIMO_PARA_TENDENCIA` partidas."""
        if len(self.pontos) < MINIMO_PARA_TENDENCIA:
            return None
        metade = len(self.pontos) // 2
        return _por_100(self.pontos[:metade]), _por_100(self.pontos[metade:])


def _por_100(pontos: list[PontoProgresso]) -> float:
    lances = sum(p.lances_ia for p in pontos)
    return 100 * sum(p.erros_graves for p in pontos) / lances if lances else 0.0


def dados_do_progresso(memoria: Memoria) -> Progresso:
    pontos = [
        PontoProgresso(
            partida_id=s.partida_id,
            data=s.data,
            modo=s.modo,
            nivel=s.nivel,
            resultado=s.resultado,
            lances_ia=s.lances_ia,
            erros_graves=s.erros_graves,
            erros_graves_repetidos=s.erros_graves_repetidos,
        )
        for s in memoria.estatisticas()
    ]
    mudancas = [
        MudancaNivel(e.criada_em, e.nivel, e.motivo, e.partida_id)
        for e in memoria.historico_progressao()
    ]
    return Progresso(
        pontos=pontos,
        mudancas=mudancas,
        licoes=memoria.licoes(),
        nivel_atual=aprendizado.estado_atual(memoria).nivel,
        erros_guardados=memoria.total_erros(),
    )


def frase_da_tendencia(antes: float, depois: float) -> str:
    """O que a tendência quer dizer, em palavras."""
    if depois < antes:
        return "a IA está errando menos"
    if depois > antes:
        return "a IA está errando mais (talvez os níveis jogados tenham mudado)"
    return "sem mudança"


def _numero(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def grafico_barras(
    pontos: list[PontoProgresso], *, largura: int = LARGURA_GRAFICO, ascii: bool = False
) -> list[str]:
    """Uma barra por partida, do tamanho dos erros graves por 100 lances da IA.

    A escala vai até a maior taxa das partidas mostradas. "A" marca o modo IA que aprende."""
    if not pontos:
        return []
    cheio = "#" if ascii else "█"
    maior = max(p.por_100 for p in pontos)
    linhas = []
    for p in pontos:
        tamanho = round(largura * p.por_100 / maior) if maior else 0
        if p.erros_graves and tamanho == 0:
            tamanho = 1  # um erro grave nunca some do gráfico
        modo = "A" if p.modo == aprendizado.MODO else " "
        linhas.append(
            f"  {p.partida_id:>4} {p.data[:10]} {modo}{p.nivel} "
            f"{cheio * tamanho:<{largura}} {_numero(p.por_100):>5}"
        )
    return linhas


def linhas_progresso(memoria: Memoria, *, ultimas: int = 30, ascii: bool = False) -> list[str]:
    """O relatório do progresso da IA, para o terminal."""
    prog = dados_do_progresso(memoria)
    if not prog.pontos:
        return ["Nenhuma partida analisada ainda: jogue uma partida para ver o progresso da IA."]

    mostrados = prog.pontos[-ultimas:]
    linhas = [
        f"Erros graves da IA por 100 lances dela (últimas {len(mostrados)} de "
        f"{len(prog.pontos)} partidas):",
        f"  {'nº':>4} {'data':<10} {'nv'} {'':<{LARGURA_GRAFICO}} {'/100':>5}",
        *grafico_barras(mostrados, ascii=ascii),
        "  (nv = nível da IA; A = IA que aprende, sem A = nível fixo)",
    ]

    tendencia = prog.tendencia()
    if tendencia is not None:
        antes, depois = tendencia
        linhas.append(
            f"Tendência: {_numero(antes)} na primeira metade das partidas, "
            f"{_numero(depois)} na segunda; {frase_da_tendencia(antes, depois)}."
        )

    linhas.append("")
    nome = NOMES_NIVEIS[prog.nivel_atual]
    linhas.append(f"IA que aprende: hoje no nível {prog.nivel_atual} ({nome}).")
    if prog.mudancas:
        linhas.append("Mudanças:")
        for m in prog.mudancas:
            linhas.append(f"  {m.data[:10]} nível {m.nivel}: {m.motivo}")
    else:
        linhas.append("Ainda sem mudanças de nível ou de ajuste.")
    linhas.append(f"Erros guardados na memória: {prog.erros_guardados}.")

    linhas.append("")
    if prog.licoes:
        linhas.append(f"Lições aprendidas ({len(prog.licoes)}):")
        for licao in prog.licoes:
            tipo = NOMES_TIPOS.get(licao.tipo, licao.tipo)
            linhas.append(f'  {licao.criada_em[:10]} ({tipo}): "{licao.texto}"')
    else:
        linhas.append("Ainda sem lições: elas aparecem quando a IA repete um tipo de erro.")
    return linhas
