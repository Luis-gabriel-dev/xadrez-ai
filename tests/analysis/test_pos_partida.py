import chess

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.analysis.pos_partida import registrar_e_analisar
from xadrez3d.memory.banco import Memoria
from xadrez3d.memory.chave import chave_posicao

from .avaliador_falso import AvaliadorFalso


def partida(*sans: str) -> chess.Board:
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    return b


def avaliador_do_mate_do_louco() -> AvaliadorFalso:
    av = AvaliadorFalso()
    av.definir(partida("f3", "e5"), -50, "e2e4")
    av.definir(partida("f3", "e5", "g4"), -(MATE_CP - 1), "d8h4")
    return av


def analisar(mem: Memoria, b: chess.Board, av) -> object:
    return registrar_e_analisar(
        mem,
        b,
        pgn="",
        resultado="0-1",
        nivel=1,
        modo="aprende",
        cor_ia=chess.WHITE,
        avaliador=av,
    )


def test_grava_partida_erros_e_estatisticas():
    b = partida("f3", "e5", "g4", "Qh4#")
    with Memoria(":memory:") as mem:
        resumo = analisar(mem, b, avaliador_do_mate_do_louco())
        assert resumo.lances_ia == 2
        assert [e.lance.uci() for e in resumo.graves] == ["g2g4"]
        assert resumo.graves[0].tipo == "mate_permitido"
        assert resumo.novos == 1 and resumo.graves_repetidos == 0
        [s] = mem.estatisticas()
        assert s.erros_graves == 1 and s.resultado == "0-1"
        [e] = mem.erros_na_posicao(chave_posicao(partida("f3", "e5")))
        assert e.lance.uci() == "g2g4" and e.melhor_lance.uci() == "e2e4"


def test_mesmo_erro_na_segunda_partida_conta_como_repetido():
    b = partida("f3", "e5", "g4", "Qh4#")
    with Memoria(":memory:") as mem:
        analisar(mem, b, avaliador_do_mate_do_louco())
        resumo = analisar(mem, b, avaliador_do_mate_do_louco())
        assert resumo.novos == 0 and resumo.graves_repetidos == 1
        [e] = mem.erros_na_posicao(chave_posicao(partida("f3", "e5")))
        assert e.vezes_visto == 2
        assert [s.erros_graves_repetidos for s in mem.estatisticas()] == [0, 1]


def test_partida_sem_lances_da_ia():
    with Memoria(":memory:") as mem:
        resumo = analisar(mem, chess.Board(), AvaliadorFalso())
        assert resumo.lances_ia == 0 and resumo.perda_media_cp == 0


def test_guarda_erros_das_duas_cores_para_o_resumo():
    # As brancas (jogador) perdem o mate em 1; as pretas (IA) erram antes.
    b = partida("e4", "f6", "d4", "g5", "Nf3")
    av = AvaliadorFalso()
    av.definir(partida("e4", "f6", "d4"), 150, "e7e6")
    av.definir(partida("e4", "f6", "d4", "g5"), MATE_CP - 1, "d1h5")
    with Memoria(":memory:") as mem:
        resumo = registrar_e_analisar(
            mem,
            b,
            pgn="",
            resultado="*",
            nivel=1,
            modo="fixo",
            cor_ia=chess.BLACK,
            avaliador=av,
        )
        assert [e.lance.uci() for e in resumo.erros] == ["g7g5"]
        assert [e.lance.uci() for e in resumo.erros_jogador] == ["g1f3"]
        guardados = mem.lances_da_partida(resumo.partida_id)
        assert [(x.lance.uci(), x.da_ia) for x in guardados] == [
            ("g7g5", True),
            ("g1f3", False),
        ]
        assert guardados[0].resposta.uci() == "d1h5"
        # A memória do motor só tem o erro da IA, com a resposta do adversário.
        [e] = mem.erros_na_posicao(chave_posicao(partida("e4", "f6", "d4")))
        assert e.resposta.uci() == "d1h5"
        assert mem.total_erros() == 1
