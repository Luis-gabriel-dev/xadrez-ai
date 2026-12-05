"""Liga a interface de texto à memória e à análise: o que fazer quando a partida acaba
e como mostrar as estatísticas. As regras em si moram em `analysis/` e `engine/`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import chess

from xadrez3d.analysis.analisador import Limiares
from xadrez3d.analysis.avaliador import Avaliador, AvaliadorStockfish
from xadrez3d.analysis.pos_partida import registrar_e_analisar
from xadrez3d.config import Config
from xadrez3d.core.partida import Partida
from xadrez3d.engine import aprendizado
from xadrez3d.engine.niveis import NOMES_NIVEIS, ParametrosForca, parametros_do_nivel
from xadrez3d.memory.banco import EstatisticaPartida, Memoria

NOMES_TIPOS = {
    "mate_nao_visto": "mate não visto",
    "mate_permitido": "mate permitido",
    "peca_pendurada": "peça pendurada",
    "troca_ruim": "troca ruim",
    "garfo_sofrido": "garfo sofrido",
    "posicional": "posicional",
}

CriarAvaliador = Callable[[], Avaliador]


@dataclass
class Forca:
    """Como a IA vai jogar nesta partida."""

    modo: str  # "fixo" ou "aprende"
    nivel: int
    parametros: ParametrosForca

    @property
    def descricao(self) -> str:
        base = f"nível {self.nivel} ({NOMES_NIVEIS[self.nivel]})"
        return f"IA que aprende, hoje no {base}" if self.modo == "aprende" else f"IA {base}"


class Sessao:
    def __init__(
        self,
        config: Config,
        memoria: Memoria,
        criar_avaliador: CriarAvaliador | None = None,
    ) -> None:
        self.config = config
        self.memoria = memoria
        self._criar_avaliador = criar_avaliador or self._stockfish

    def _stockfish(self) -> Avaliador:
        return AvaliadorStockfish(self.config.stockfish.caminho, self.config.stockfish.profundidade)

    @property
    def memoria_para_motor(self) -> Memoria | None:
        return self.memoria if self.config.aprendizado.usar_memoria else None

    def forca(self, nivel: int | None) -> Forca:
        """`nivel=None` = modo "IA que aprende", com nível e parâmetros vindos do banco."""
        if nivel is None:
            n, params = aprendizado.parametros_atuais(self.memoria)
            return Forca("aprende", n, params)
        return Forca("fixo", nivel, parametros_do_nivel(nivel))

    # ------------------------------------------------------------------ fim de partida

    def ao_terminar(self, partida: Partida, forca: Forca, cor_ia: chess.Color) -> list[str]:
        """Grava e analisa a partida. Devolve as linhas do resumo para mostrar ao jogador."""
        tabuleiro = partida.tabuleiro
        cor_ia_jogou = any(
            (i % 2 == 0) == (tabuleiro.root().turn == cor_ia) for i in range(len(partida.lances))
        )
        if not cor_ia_jogou:
            return []

        try:
            avaliador = self._criar_avaliador()
        except (FileNotFoundError, OSError) as e:
            return [f"Partida não analisada: {e}"]

        an = self.config.analise
        try:
            resumo = registrar_e_analisar(
                self.memoria,
                tabuleiro,
                pgn=partida.pgn(),
                resultado=(partida.fim().resultado if partida.fim() else "*"),
                nivel=forca.nivel,
                modo=forca.modo,
                cor_ia=cor_ia,
                avaliador=avaliador,
                limiares=Limiares(an.imprecisao, an.erro, an.erro_grave),
            )
        finally:
            fechar = getattr(avaliador, "fechar", None)
            if fechar:
                fechar()

        c = resumo.contagem()
        linhas = [
            f"Análise da IA: {resumo.lances_ia} lances, {c['erro_grave']} erros graves, "
            f"{c['erro']} erros, {c['imprecisao']} imprecisões "
            f"(perda média {resumo.perda_media_cp:.0f} cp)."
        ]
        for e in resumo.graves:
            numero = e.meio_lance // 2 + 1
            b = chess.Board(e.fen)
            melhor = f", melhor era {b.san(e.melhor_lance)}" if e.melhor_lance else ""
            linhas.append(
                f"  Lance {numero}: {b.san(e.lance)} perdeu {e.perda_cp} cp "
                f"({NOMES_TIPOS.get(e.tipo, e.tipo)}{melhor})."
            )
        if resumo.novos:
            linhas.append(f"A IA guardou {resumo.novos} erro(s) novo(s) na memória.")

        if forca.modo == "aprende":
            ap = self.config.aprendizado
            motivo = aprendizado.atualizar_progressao(
                self.memoria,
                partidas_para_subir=ap.partidas_para_subir,
                max_graves_por_100=ap.max_graves_por_100,
                subir_ao_esgotar=ap.subir_ao_esgotar,
                limiar_padrao=ap.limiar_padrao,
            )
            if motivo:
                linhas.append(f"Progresso da IA: {motivo}")
        return linhas

    # ------------------------------------------------------------------ estatísticas

    def linhas_estatisticas(self, ultimas: int = 20) -> list[str]:
        stats = self.memoria.estatisticas()
        if not stats:
            return ["Nenhuma partida analisada ainda."]
        mostradas = stats[-ultimas:]
        linhas = [
            f"Erros graves da IA por partida (últimas {len(mostradas)} de {len(stats)}):",
            "  nº   data        modo     nível  result.  lances  graves  /100  repet.  perda média",
        ]
        for s in mostradas:
            linhas.append(
                f"  {s.partida_id:<4} {s.data[:10]}  {s.modo:<7}  {s.nivel:^5}  {s.resultado:^7}  "
                f"{s.lances_ia:>6}  {s.erros_graves:>6}  {_por_100([s]):>4.1f}  "
                f"{s.erros_graves_repetidos:>6}  {s.perda_media_cp:>8.0f} cp  "
                + "#"
                * s.erros_graves
            )
        metade = len(stats) // 2
        if metade >= 2:
            a, b = stats[:metade], stats[metade:]
            linhas.append(
                f"Erros graves por 100 lances da IA: primeira metade {_por_100(a):.1f}, "
                f"segunda metade {_por_100(b):.1f} "
                f"(por partida: {_por_partida(a):.1f} e {_por_partida(b):.1f})."
            )
        estado = aprendizado.estado_atual(self.memoria)
        linhas.append(
            f"IA que aprende: nível {estado.nivel} ({NOMES_NIVEIS[estado.nivel]})"
            + (f". Última mudança: {estado.motivo}" if estado.motivo else ".")
        )
        linhas.append(f"Erros guardados na memória: {self.memoria.total_erros()}.")
        return linhas


def _por_100(stats: list[EstatisticaPartida]) -> float:
    lances = sum(s.lances_ia for s in stats)
    return 100 * sum(s.erros_graves for s in stats) / lances if lances else 0.0


def _por_partida(stats: list[EstatisticaPartida]) -> float:
    return sum(s.erros_graves for s in stats) / len(stats) if stats else 0.0
