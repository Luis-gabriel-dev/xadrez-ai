import chess
import pytest

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.config import carregar_config
from xadrez3d.core.partida import Partida
from xadrez3d.engine.niveis import parametros_do_nivel
from xadrez3d.memory.banco import Memoria
from xadrez3d.ui_terminal.sessao import Sessao

from ..analysis.avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci


def mate_do_louco() -> Partida:
    p = Partida()
    for u in ("f2f3", "e7e5", "g2g4", "d8h4"):
        p.fazer_lance(M(u))
    return p


def avaliador() -> AvaliadorFalso:
    av = AvaliadorFalso()
    b = chess.Board()
    b.push_uci("f2f3")
    b.push_uci("e7e5")
    av.definir(b, -50, "e2e4")
    b.push_uci("g2g4")
    av.definir(b, -(MATE_CP - 1), "d8h4")
    return av


@pytest.fixture
def sessao():
    with Memoria(":memory:") as mem:
        yield Sessao(carregar_config(), mem, criar_avaliador=avaliador)


def test_forca_fixa_e_aprende(sessao):
    fixa = sessao.forca(3)
    assert (fixa.modo, fixa.nivel, fixa.parametros) == ("fixo", 3, parametros_do_nivel(3))
    aprende = sessao.forca(None)
    assert (aprende.modo, aprende.nivel) == ("aprende", 1)
    assert "aprende" in aprende.descricao


def test_ao_terminar_analisa_e_resume(sessao):
    linhas = sessao.ao_terminar(mate_do_louco(), sessao.forca(1), chess.WHITE)
    assert "1 erros graves" in linhas[0]
    assert any("g4 perdeu" in linha and "mate permitido" in linha for linha in linhas)
    assert any("guardou 1 erro" in linha for linha in linhas)
    assert sessao.memoria.total_partidas() == 1


def test_ao_terminar_sem_lance_da_ia_nao_grava(sessao):
    p = Partida()
    p.fazer_lance(M("e2e4"))  # só o jogador (brancas) jogou
    assert sessao.ao_terminar(p, sessao.forca(1), chess.BLACK) == []
    assert sessao.memoria.total_partidas() == 0


def test_sem_stockfish_avisa_e_nao_quebra():
    def sem_stockfish():
        raise FileNotFoundError("Stockfish não encontrado em x")

    with Memoria(":memory:") as mem:
        s = Sessao(carregar_config(), mem, criar_avaliador=sem_stockfish)
        linhas = s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert linhas == ["Partida não analisada: Stockfish não encontrado em x"]


def test_modo_aprende_atualiza_progressao(sessao):
    forca = sessao.forca(None)
    for _ in range(3):
        linhas = sessao.ao_terminar(mate_do_louco(), forca, chess.WHITE)
    # 1 erro grave em 2 lances (50 por 100): não sobe por taxa. Mas o mesmo tipo de erro
    # (mate permitido) nas 3 partidas atinge o limiar de padrão e o ruído cai pela metade.
    assert any(linha.startswith("Progresso da IA") and "ruído" in linha for linha in linhas)
    forca = sessao.forca(None)
    assert forca.nivel == 1
    assert forca.parametros.ruido_cp == parametros_do_nivel(1).ruido_cp / 2


def test_estatisticas(sessao):
    assert sessao.linhas_estatisticas() == ["Nenhuma partida analisada ainda."]
    for _ in range(4):
        sessao.ao_terminar(mate_do_louco(), sessao.forca(2), chess.WHITE)
    linhas = sessao.linhas_estatisticas()
    assert "(últimas 4 de 4)" in linhas[0]
    assert any("por 100 lances da IA" in linha for linha in linhas)
    assert any("IA que aprende: nível 1" in linha for linha in linhas)
