"""O que acontece quando uma partida contra a IA termina: gravar, analisar e memorizar."""

from __future__ import annotations

from dataclasses import dataclass, field

import chess

from xadrez3d.analysis.analisador import LanceAnalisado, Limiares, analisar_partida
from xadrez3d.analysis.avaliador import Avaliador
from xadrez3d.memory.banco import LanceDaPartida, Memoria, RegistroErro


@dataclass
class ResumoAnalise:
    partida_id: int
    lances_ia: int = 0
    erros: list[LanceAnalisado] = field(default_factory=list)
    """Erros da IA."""
    erros_jogador: list[LanceAnalisado] = field(default_factory=list)
    """Erros do adversário da IA (entram no resumo, não na memória do motor)."""
    novos: int = 0
    """Erros que a IA ainda não conhecia (posição + lance inéditos)."""
    graves_repetidos: int = 0
    perda_media_cp: float = 0.0

    @property
    def graves(self) -> list[LanceAnalisado]:
        return [e for e in self.erros if e.categoria == "erro_grave"]

    def contagem(self) -> dict[str, int]:
        c = {"imprecisao": 0, "erro": 0, "erro_grave": 0}
        for e in self.erros:
            c[e.categoria] += 1
        return c


def registrar_e_analisar(
    memoria: Memoria,
    partida: chess.Board,
    *,
    pgn: str,
    resultado: str,
    nivel: int,
    modo: str,
    cor_ia: chess.Color,
    avaliador: Avaliador,
    limiares: Limiares | None = None,
) -> ResumoAnalise:
    """Grava a partida, analisa os lances das duas cores e guarda erros e estatísticas.

    Só os erros da IA vão para a memória do motor. Os erros das duas cores ficam em
    `lances_partida`, para o resumo pós-partida.
    """
    partida_id = memoria.registrar_partida(
        pgn=pgn, resultado=resultado, nivel=nivel, modo=modo, cor_ia=cor_ia
    )
    todos = analisar_partida(partida, avaliador, limiares)
    analisados = [a for a in todos if a.cor == cor_ia]
    resumo = ResumoAnalise(partida_id=partida_id, lances_ia=len(analisados))
    resumo.erros_jogador = [a for a in todos if a.cor != cor_ia and a.categoria]
    memoria.registrar_lances_partida(
        partida_id,
        [
            LanceDaPartida(
                meio_lance=a.meio_lance,
                cor=a.cor,
                da_ia=a.cor == cor_ia,
                fen=a.fen,
                lance=a.lance,
                melhor_lance=a.melhor_lance,
                resposta=a.resposta,
                nota_antes=a.nota_antes,
                nota_depois=a.nota_depois,
                perda_cp=a.perda_cp,
                categoria=a.categoria,
                tipo=a.tipo or "posicional",
            )
            for a in todos
            if a.categoria
        ],
    )

    for lance in analisados:
        if lance.categoria is None:
            continue
        resumo.erros.append(lance)
        novo = memoria.registrar_erro(
            partida_id,
            RegistroErro(
                chave_posicao=lance.chave_posicao,
                fen=lance.fen,
                lance_jogado=lance.lance,
                melhor_lance=lance.melhor_lance,
                perda_cp=lance.perda_cp,
                categoria=lance.categoria,
                tipo=lance.tipo or "posicional",
                resposta=lance.resposta,
            ),
        )
        resumo.novos += novo
        if not novo and lance.categoria == "erro_grave":
            resumo.graves_repetidos += 1

    if analisados:
        resumo.perda_media_cp = sum(a.perda_cp for a in analisados) / len(analisados)
    memoria.registrar_estatisticas(
        partida_id,
        lances_ia=resumo.lances_ia,
        erros_graves=len(resumo.graves),
        erros_graves_repetidos=resumo.graves_repetidos,
        perda_media_cp=resumo.perda_media_cp,
    )
    return resumo
